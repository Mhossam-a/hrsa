"""Check-in / check-out and the monthly attendance calendar."""

import math
from datetime import date, timedelta

import frappe
from frappe import _
from frappe.utils import (
	cint,
	flt,
	get_datetime,
	get_last_day,
	getdate,
	now_datetime,
	nowdate,
)

from ksa_leave_tickets.ksa_mobile_app.utils import can, doctype_exists, get_settings, require_employee

CHECKIN = "Employee Checkin"


# --------------------------------------------------------------------- helpers
def haversine_m(lat1, lon1, lat2, lon2) -> float:
	r = 6371000.0
	p1, p2 = math.radians(lat1), math.radians(lat2)
	dp, dl = p2 - p1, math.radians(lon2 - lon1)
	a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
	return 2 * r * math.asin(math.sqrt(a))


def _hhmm(value) -> str | None:
	"""timedelta / time / datetime -> 'HH:MM'"""
	if value is None:
		return None
	if isinstance(value, timedelta):
		total = int(value.total_seconds())
		return f"{(total // 3600) % 24:02d}:{(total % 3600) // 60:02d}"
	try:
		return value.strftime("%H:%M")
	except Exception:
		return str(value)[:5]


def holiday_list_for(emp) -> str | None:
	try:
		from erpnext.setup.doctype.employee.employee import get_holiday_list_for_employee

		return get_holiday_list_for_employee(emp.name, raise_exception=False)
	except Exception:
		pass
	return emp.get("holiday_list") or frappe.db.get_value("Company", emp.get("company"), "default_holiday_list")


def get_shift(emp, on_date=None) -> dict | None:
	"""Shift of the employee on a date (Shift Assignment first, then the default shift)."""
	on_date = str(on_date or nowdate())
	shift_type = None

	if doctype_exists("Shift Assignment"):
		rows = frappe.get_all(
			"Shift Assignment",
			filters={
				"employee": emp.name,
				"docstatus": 1,
				"status": "Active",
				"start_date": ["<=", on_date],
			},
			or_filters=[["end_date", ">=", on_date], ["end_date", "is", "not set"]],
			fields=["shift_type"],
			order_by="start_date desc",
			limit_page_length=1,
		)
		if rows:
			shift_type = rows[0].shift_type

	shift_type = shift_type or emp.get("default_shift")
	if not shift_type or not doctype_exists("Shift Type"):
		return None

	row = frappe.db.get_value("Shift Type", shift_type, ["name", "start_time", "end_time"], as_dict=True)
	if not row:
		return None
	return {"name": row.name, "start": _hhmm(row.start_time), "end": _hhmm(row.end_time)}


def _geofence(settings) -> dict:
	return {
		"enabled": bool(cint(settings.enable_geofence)),
		"lat": flt(settings.office_latitude),
		"lon": flt(settings.office_longitude),
		"radius": cint(settings.geofence_radius) or 200,
		"allow_outside": bool(cint(settings.allow_outside_geofence)),
	}


# ----------------------------------------------------------------------- state
def checkin_state(emp) -> dict:
	settings = get_settings()
	now = now_datetime()
	today = nowdate()

	state = {
		"enabled": bool(cint(settings.enable_checkin)) and can(CHECKIN, "create"),
		"require_location": bool(cint(settings.require_location)) or bool(cint(settings.enable_geofence)),
		"geofence": _geofence(settings),
		"server_time": str(now),
		"next_type": "IN",
		"open_since": None,
		"worked_seconds": 0,
		"logs": [],
		"last": None,
		"shift": get_shift(emp),
	}
	if not can(CHECKIN, "read"):
		return state

	fields = ["name", "log_type", "time", "latitude", "longitude"]
	logs = frappe.get_list(
		CHECKIN,
		filters={"employee": emp.name, "time": ["between", [f"{today} 00:00:00", f"{today} 23:59:59"]]},
		fields=fields,
		order_by="time asc, creation asc",
		limit_page_length=100,
	)
	last = frappe.get_list(
		CHECKIN, filters={"employee": emp.name}, fields=fields, order_by="time desc, creation desc", limit_page_length=1
	)
	last = last[0] if last else None

	stale_hours = cint(settings.stale_in_hours) or 16
	open_since = None
	if last and last.log_type == "IN":
		age_hours = (now - get_datetime(last.time)).total_seconds() / 3600
		if age_hours <= stale_hours:
			open_since = get_datetime(last.time)

	# worked time today = sum of IN -> OUT pairs, plus the running one
	worked = 0.0
	current_in = open_since if open_since and open_since.date() < getdate(today) else None
	for log in logs:
		t = get_datetime(log.time)
		if log.log_type == "IN":
			current_in = current_in or t
		elif current_in:
			worked += (t - current_in).total_seconds()
			current_in = None
	if current_in and open_since:
		worked += (now - current_in).total_seconds()

	state.update(
		{
			"next_type": "OUT" if open_since else "IN",
			"open_since": str(open_since) if open_since else None,
			"worked_seconds": int(worked),
			"logs": [{"name": l.name, "log_type": l.log_type, "time": str(l.time)} for l in logs],
			"last": {"log_type": last.log_type, "time": str(last.time)} if last else None,
		}
	)
	return state


@frappe.whitelist()
def state():
	return checkin_state(require_employee())


@frappe.whitelist(methods=["POST"])
def checkin(latitude=None, longitude=None, accuracy=None, log_type=None):
	"""Create an Employee Checkin for the logged-in employee.

	The server decides IN / OUT (opposite of the last open log) so a stale client can
	never double check-in, validates the geofence and uses normal Frappe permissions.
	"""
	settings = get_settings()
	if not cint(settings.enable_checkin):
		frappe.throw(_("Check-in from the app is disabled by your administrator."))

	emp = require_employee()
	current = checkin_state(emp)
	log_type = log_type if log_type in ("IN", "OUT") else current["next_type"]

	last = current["last"]
	min_gap = cint(settings.min_gap_seconds)
	if last and min_gap and (now_datetime() - get_datetime(last["time"])).total_seconds() < min_gap:
		frappe.throw(_("You just checked in. Please wait a few seconds."))

	lat = flt(latitude) if latitude not in (None, "") else None
	lon = flt(longitude) if longitude not in (None, "") else None
	geo = current["geofence"]
	device = "ESS Hub"
	distance = None

	if current["require_location"] and (lat is None or lon is None):
		frappe.throw(_("Location is required to check in. Please allow location access."))

	if geo["enabled"] and lat is not None and lon is not None:
		distance = haversine_m(lat, lon, geo["lat"], geo["lon"])
		# GPS accuracy can be poor indoors: don't punish the employee for it
		tolerance = min(flt(accuracy), 100) if accuracy not in (None, "") else 0
		if distance - tolerance > geo["radius"]:
			if not geo["allow_outside"]:
				frappe.throw(
					_("You are about {0} m away from the workplace. Check-in is allowed within {1} m.").format(
						int(distance), geo["radius"]
					)
				)
			device = "ESS Hub (outside geofence)"

	doc = frappe.new_doc(CHECKIN)
	doc.employee = emp.name
	doc.log_type = log_type
	doc.time = now_datetime()
	doc.device_id = device
	if lat is not None and lon is not None:
		doc.latitude = lat
		doc.longitude = lon
	doc.insert()

	return {
		"name": doc.name,
		"log_type": log_type,
		"time": str(doc.time),
		"distance": int(distance) if distance is not None else None,
		"outside": device != "ESS Hub",
		"state": checkin_state(emp),
	}


# -------------------------------------------------------------------- calendar
@frappe.whitelist()
def month(year=None, month=None):
	emp = require_employee()
	today = getdate(nowdate())
	y = cint(year) or today.year
	m = cint(month) or today.month
	first = date(y, m, 1)
	last = getdate(get_last_day(first))

	attendance = {}
	if can("Attendance", "read"):
		for a in frappe.get_list(
			"Attendance",
			filters={
				"employee": emp.name,
				"docstatus": 1,
				"attendance_date": ["between", [first, last]],
			},
			fields=[
				"name",
				"attendance_date",
				"status",
				"working_hours",
				"late_entry",
				"early_exit",
				"in_time",
				"out_time",
				"leave_type",
				"shift",
			],
			limit_page_length=0,
		):
			attendance[str(a.attendance_date)] = a

	logs_by_day: dict[str, list] = {}
	if can(CHECKIN, "read"):
		for l in frappe.get_list(
			CHECKIN,
			filters={
				"employee": emp.name,
				"time": ["between", [f"{first} 00:00:00", f"{last} 23:59:59"]],
			},
			fields=["name", "log_type", "time"],
			order_by="time asc, creation asc",
			limit_page_length=0,
		):
			logs_by_day.setdefault(str(get_datetime(l.time).date()), []).append(l)

	holidays = {}
	hl = holiday_list_for(emp)
	if hl:
		for h in frappe.get_all(
			"Holiday",
			filters={"parent": hl, "holiday_date": ["between", [first, last]]},
			fields=["holiday_date", "description", "weekly_off"],
		):
			holidays[str(h.holiday_date)] = h

	days = []
	summary = {"present": 0, "absent": 0, "leave": 0, "half_day": 0, "holiday": 0, "late": 0, "hours": 0.0}
	d = first
	while d <= last:
		key = str(d)
		att = attendance.get(key)
		logs = logs_by_day.get(key, [])
		hol = holidays.get(key)

		first_in = next((l.time for l in logs if l.log_type == "IN"), None)
		last_out = next((l.time for l in reversed(logs) if l.log_type == "OUT"), None)
		hours = flt(att.working_hours) if att else None
		provisional = False

		if att:
			status = att.status
		elif logs:
			status, provisional = "Present", True
		elif hol:
			status = "Holiday"
		elif d > today:
			status = ""
		else:
			status = "No Record"

		if hours is None and first_in and last_out:
			hours = round((get_datetime(last_out) - get_datetime(first_in)).total_seconds() / 3600, 2)

		days.append(
			{
				"date": key,
				"weekday": d.weekday(),  # Monday = 0
				"status": status,
				"provisional": provisional,
				"holiday": hol.description if hol else None,
				"weekly_off": bool(hol and cint(hol.weekly_off)),
				"hours": hours,
				"late": bool(att and cint(att.late_entry)),
				"early_exit": bool(att and cint(att.early_exit)),
				"leave_type": att.leave_type if att else None,
				"in": _hhmm(first_in) or (_hhmm(att.in_time) if att and att.in_time else None),
				"out": _hhmm(last_out) or (_hhmm(att.out_time) if att and att.out_time else None),
				"logs": [{"log_type": l.log_type, "time": _hhmm(l.time)} for l in logs],
			}
		)

		if status in ("Present", "Work From Home"):
			summary["present"] += 1
		elif status == "Half Day":
			summary["half_day"] += 1
		elif status == "On Leave":
			summary["leave"] += 1
		elif status == "Absent":
			summary["absent"] += 1
		elif status == "Holiday":
			summary["holiday"] += 1
		if days[-1]["late"]:
			summary["late"] += 1
		summary["hours"] += hours or 0
		d += timedelta(days=1)

	summary["hours"] = round(summary["hours"], 1)
	return {"year": y, "month": m, "today": str(today), "days": days, "summary": summary}


@frappe.whitelist()
def holidays(year=None):
	"""Holiday list of the employee for a year (weekly offs flagged)."""
	emp = require_employee()
	y = cint(year) or getdate(nowdate()).year
	hl = holiday_list_for(emp)
	if not hl:
		return {"holiday_list": None, "year": y, "holidays": []}
	rows = frappe.get_all(
		"Holiday",
		filters={"parent": hl, "holiday_date": ["between", [f"{y}-01-01", f"{y}-12-31"]]},
		fields=["holiday_date", "description", "weekly_off"],
		order_by="holiday_date asc",
		limit_page_length=0,
	)
	return {
		"holiday_list": hl,
		"year": y,
		"today": nowdate(),
		"holidays": [
			{"date": str(r.holiday_date), "description": r.description, "weekly_off": cint(r.weekly_off)}
			for r in rows
		],
	}
