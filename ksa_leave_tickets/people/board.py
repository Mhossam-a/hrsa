"""Everything the People Board shows, in one call: who is away, the documents to renew, the social
insurance of the month and the travel tickets."""

import frappe
from frappe import _
from frappe.utils import (
	add_days,
	add_months,
	cint,
	date_diff,
	flt,
	get_first_day,
	getdate,
	now_datetime,
	today,
)

from ksa_leave_tickets.insurance import DUE_DAY
from ksa_leave_tickets.people import LEAVE
from ksa_leave_tickets.people import presence as where
from ksa_leave_tickets.residency import DOCUMENTS, EXPIRED, RENEWAL, SOON
from ksa_leave_tickets.tickets.entitlements import ENTITLEMENT, REQUEST, TRAVELLER

ROLES = ("HR Manager", "HR User", "System Manager")
SOON_DAYS = 14
ROWS = 60


@frappe.whitelist()
def get(date: str | None = None, company: str | None = None, fresh: int | str = 0):
	frappe.only_for(ROLES)
	on = getdate(date or today())
	companies = frappe.get_list("Company", pluck="name", order_by="name")
	if company not in companies:
		company = frappe.defaults.get_user_default("Company")
	company = company if company in companies else (companies[0] if companies else None)
	out = {
		"date": str(on),
		"is_today": on == getdate(today()),
		"company": company,
		"companies": companies,
		"currency": company and frappe.get_cached_value("Company", company, "default_currency"),
		"at": now_datetime().strftime("%H:%M"),
	}
	for name, part in (
		("presence", lambda: presence(on, company)),
		("residency", lambda: residency(company)),
		("insurance", lambda: insurance(company, cint(fresh))),
		("tickets", lambda: tickets(company)),
	):
		frappe.db.savepoint("ksa_board")
		try:
			out[name] = part()
		except Exception:  # one part never hides the others; the reason is in the Error Log
			frappe.db.rollback(save_point="ksa_board")
			frappe.clear_last_message()
			frappe.log_error(title=f"KSA People Board: {name}")
			out[name] = None
	return out


# ------------------------------------------------------------------------------------ who is away


def presence(on, company):
	rows = where.on_day(on, company)
	names = [r.name for r in rows]
	about = {r.name: r for r in rows}
	departments = where.by_department(rows)
	for d in departments:
		d.label = _(d.label) if d.label else _("No Department")
	labels = {d.department: d.label for d in departments}
	person = lambda r: {  # noqa: E731
		"employee": r.name,
		"employee_name": r.employee_name,
		"image": r.image,
		"designation": r.designation and _(r.designation),
		"department": r.department or "",
		"department_label": labels.get(r.department or "", ""),
	}

	away = [r for r in rows if r.state == LEAVE]
	away.sort(key=lambda r: (str(r.get("back_on") or "9999"), r.employee_name or ""))
	total = {k: sum(d[k] for d in departments) for k in ("total", "at_work", "checked_in", "on_leave", "day_off", "absent")}
	coming = where.coming_days(names, on)
	leaving = []
	for leave in coming.pop("leaves"):
		start = getdate(leave.from_date)
		if leave.docstatus == 1 and on < start <= getdate(add_days(on, SOON_DAYS)) and about[leave.employee].get("back_on") != start:
			leaving.append(person(about[leave.employee]) | period(leave, on) | {"in_days": date_diff(start, on)})
	return {
		**total,
		"attendance": where.uses_attendance(names, on),
		"holiday": next((r.holiday for r in rows if r.get("holiday")), None) if total["day_off"] > total["total"] / 2 else None,
		"departments": departments,
		"away": [
			person(r)
			| (period(r, on) if r.get("from_date") else {"leave_type": _("On Leave")})
			| {"back_on": str(r.back_on) if r.get("back_on") else None, "in_days": r.get("days_left")}
			for r in away[:ROWS]
		],
		"leaving": leaving[:ROWS],
		"coming": coming,
	}


def period(leave, on):
	start, end = getdate(leave.from_date), getdate(leave.to_date)
	days = date_diff(end, start) + 1
	return {
		"leave": leave.get("leave") or leave.name,
		"leave_type": _(leave.leave_type),
		"from_date": str(start),
		"to_date": str(end),
		"days": days,
		"done": min(max(date_diff(on, start) + 1, 0), days),
	}


# ------------------------------------------------------------------------------------- documents


def residency(company):
	from ksa_leave_tickets.residency.documents import collect, counts, followed

	rows = collect(company)
	shown = [r for r in rows if r.state in (EXPIRED, SOON)]
	days = followed()
	return {
		"counts": counts(rows),
		"documents": [
			{"document": d, "label": _(d), "days": days[d], "counts": counts([r for r in rows if r.document == d])} for d in DOCUMENTS if d in days
		],
		"rows": [
			{
				"employee": r.employee,
				"employee_name": r.employee_name,
				"dependent": r.dependent,
				"document": r.document,
				"label": _(r.document),
				"expiry": str(r.expiry),
				"days_left": r.days_left,
				"urgent": r.urgent,
			}
			for r in shown[:ROWS]
		],
		"can_renew": frappe.has_permission(RENEWAL, "create"),
	}


# ------------------------------------------------------------------------------------- insurance


def insurance(company, fresh=0):
	"""The month to pay now: the last one until its due date, then the running one."""
	if not company:
		return None
	on = getdate(today())
	month = getdate(get_first_day(on if on.day > DUE_DAY else add_months(on, -1)))
	# it reads every salary, and one user may see fewer employees than another
	key = f"ksa_board_insurance:{company}:{month}:{frappe.session.user}:{frappe.local.lang}"
	out = None if fresh else frappe.cache.get_value(key)
	if out is None:
		out = insurance_month(company, month)
		frappe.cache.set_value(key, out, expires_in_sec=1800)
	return out


def insurance_month(company, month):
	from ksa_leave_tickets.insurance import AUTOMATIC
	from ksa_leave_tickets.insurance.calc import components, get_settings
	from ksa_leave_tickets.insurance.entry import entry_of
	from ksa_leave_tickets.insurance.monthly import due_date, month_rows, not_ready

	rows = month_rows(month, company)
	names = where.department_names()
	departments, groups = {}, {}
	for r in rows:
		d = departments.setdefault(r.department or "", {"label": _(names.get(r.department, "")) if r.department else _("No Department"), "employee": 0, "employer": 0})
		d["employee"] += r.employee_share
		d["employer"] += r.employer_share
		g = groups.setdefault(r.group or "", {"label": _(r.group) if r.group else _("Not Chosen"), "count": 0, "amount": 0})
		g["count"] += 1
		g["amount"] += r.total
	settings = get_settings()
	made = entry_of(company, month)
	return {
		"month": str(month),
		"due": str(due_date(month)),
		"employee": flt(sum(r.employee_share for r in rows), 2),
		"employer": flt(sum(r.employer_share for r in rows), 2),
		"insured": sum(1 for r in rows if r.total),
		"people": len(rows),
		"not_ready": len(not_ready(rows)),
		"no_group": sum(1 for r in rows if not r.group),
		"differences": sum(1 for r in rows if r.problem and not r.blocked),
		"departments": sorted(departments.values(), key=lambda d: -(d["employee"] + d["employer"]))[:10],
		"groups": sorted(groups.values(), key=lambda g: -g["count"]),
		"ready": bool(components(settings)),
		"automatic": settings.gosi_deduct == AUTOMATIC,
		"entry": made and made.name,
	}


# --------------------------------------------------------------------------------------- tickets


def tickets(company):
	on = getdate(today())
	conditions = {"company": company} if company else {}
	ready = frappe.get_list(
		ENTITLEMENT,
		filters={**conditions, "status": "Available"},
		fields=["name", "employee", "employee_name", "people", "partly_used", "travellers_summary", "estimated_amount", "expiry_date", "destination"],
		order_by="expiry_date",
		limit_page_length=0,
	)
	requests = frappe.get_list(
		REQUEST,
		filters={**conditions, "docstatus": ("<", 2), "status": ("in", ["Draft", "Pending Approval", "Approved", "Issued"])},
		fields=["name", "employee", "employee_name", "status", "docstatus", "settlement", "travelling", "travel_date", "return_date", "destination", "total_amount", "ticket_number"],
		order_by="travel_date, creation",
		limit_page_length=0,
	)
	trips = [r for r in requests if r.settlement == "Company Booking" and r.travel_date and getdate(r.travel_date) >= on]
	waiting = [r for r in requests if r.status == "Pending Approval"]
	to_issue = [r for r in requests if r.status == "Approved" and r.settlement == "Company Booking" and not r.ticket_number]
	shown = trips[:12]
	who = {}
	for row in frappe.get_all(
		TRAVELLER, filters={"parenttype": REQUEST, "parent": ("in", [r.name for r in shown] or [""])}, fields=["parent", "traveller_type"], order_by="idx"
	):
		who.setdefault(row.parent, []).append(row.traveller_type)
	family = [r for r in ready if cint(r.people) > 1]
	return {
		"ready": len(ready),
		"alone": len(ready) - len(family),
		"family": len(family),
		"people": sum(max(cint(r.people), 1) for r in ready),
		"value": flt(sum(flt(r.estimated_amount) for r in ready), 2),
		"expiring": sum(1 for r in ready if date_diff(r.expiry_date, on) <= 60),
		"waiting": len(waiting),
		"to_issue": len(to_issue),
		"rows": [
			{
				"name": r.name,
				"employee_name": r.employee_name,
				"people": max(cint(r.people), 1),
				"partly_used": cint(r.partly_used),
				"summary": r.travellers_summary,
				"destination": r.destination,
				"amount": flt(r.estimated_amount),
				"expiry": str(r.expiry_date),
				"days_left": date_diff(r.expiry_date, on),
			}
			for r in ready[:12]
		],
		"trips": [
			{
				"name": r.name,
				"employee_name": r.employee_name,
				"travelling": _(r.travelling or ""),
				"who": who.get(r.name, []),
				"destination": r.destination,
				"from_date": str(r.travel_date),
				"to_date": str(r.return_date) if r.return_date else None,
				"in_days": date_diff(r.travel_date, on),
				"status": _(r.status),
				"issued": r.status == "Issued",
			}
			for r in shown
		],
	}
