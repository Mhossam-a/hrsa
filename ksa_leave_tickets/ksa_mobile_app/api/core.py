"""Bootstrap, home dashboard, notifications and profile."""


import frappe
from frappe.utils import add_days, cint, getdate, nowdate, strip_html_tags

from ksa_leave_tickets import __version__
from ksa_leave_tickets.ksa_mobile_app.api import approvals, attendance, custody, leave, payroll
from ksa_leave_tickets.ksa_mobile_app.utils import (
	branding,
	can,
	doctype_exists,
	get_employee,
	get_settings,
	get_visible_modules,
	installed,
	is_hr_admin,
	safe,
)


def _system_time_zone() -> str | None:
	try:
		from frappe.utils import get_system_timezone

		return get_system_timezone()
	except Exception:
		return None


def _first_day_of_week() -> str:
	try:
		return frappe.db.get_single_value("System Settings", "first_day_of_the_week") or "Monday"
	except Exception:
		return "Monday"


def _currency(emp) -> str | None:
	company = emp.get("company") if emp else None
	cur = frappe.db.get_value("Company", company, "default_currency") if company else None
	return cur or frappe.db.get_default("currency")


# ------------------------------------------------------------------- bootstrap
@frappe.whitelist(allow_guest=True)
def public_boot():
	"""What the login screen needs. Safe for guests."""
	return {
		"branding": branding(),
		"logged_in": frappe.session.user != "Guest",
		"version": __version__,
	}


@frappe.whitelist()
def bootstrap():
	user = frappe.session.user
	emp = get_employee()
	user_row = frappe.db.get_value("User", user, ["full_name", "user_image", "language"], as_dict=True) or {}

	csrf = frappe.sessions.get_csrf_token()
	frappe.db.commit()  # persist the token if it was created by this request

	return {
		"user": {
			"name": user,
			"full_name": user_row.get("full_name") or user,
			"image": user_row.get("user_image") or (emp or {}).get("image"),
			"language": user_row.get("language"),
		},
		"employee": emp,
		"csrf_token": csrf,
		"branding": branding(),
		"is_admin": is_hr_admin(),
		"modules": get_visible_modules(),
		"features": {"hrms": installed("hrms"), "erpnext": installed("erpnext")},
		"home": _home_flags(),
		"currency": _currency(emp),
		"first_day_of_week": _first_day_of_week(),
		# server datetimes are wall-clock times in this zone (needed for "5 minutes ago")
		"time_zone": _system_time_zone(),
		"unread": unread_count(),
		"version": __version__,
	}


def _home_flags() -> dict:
	"""Which blocks of the Home screen the administrator wants to show."""
	s = get_settings()
	return {key: bool(cint(s.get(f"home_show_{key}"))) for key in ("checkin", "stats", "quick_access", "events", "recent")}


# ------------------------------------------------------------------- dashboard
def _upcoming_events(emp, settings, days=14) -> list[dict]:
	"""Birthdays and work anniversaries in the next ``days`` days."""
	today = getdate(nowdate())
	window = [add_days(today, i) for i in range(days + 1)]
	md_days = tuple(d.strftime("%m-%d") for d in window)
	by_md = {d.strftime("%m-%d"): d for d in window}
	if not doctype_exists("Employee"):
		return []

	rows = frappe.db.sql(
		"""
		select name, employee_name, image, designation, date_of_birth, date_of_joining
		from `tabEmployee`
		where status = 'Active'
		and (date_format(date_of_birth, '%%m-%%d') in %(md)s
			or date_format(date_of_joining, '%%m-%%d') in %(md)s)
		""",
		{"md": md_days},
		as_dict=True,
	)
	if not rows:
		return []

	# without the privacy switch the events obey normal Employee read permissions
	if not cint(settings.show_colleague_events):
		permitted = set(
			frappe.get_list("Employee", filters={"name": ["in", [r.name for r in rows]]}, pluck="name")
		)
		rows = [r for r in rows if r.name in permitted]

	events = []
	for r in rows:
		for kind, field in (("birthday", "date_of_birth"), ("anniversary", "date_of_joining")):
			value = r.get(field)
			if not value:
				continue
			md = value.strftime("%m-%d")
			if md not in by_md:
				continue
			years = by_md[md].year - value.year
			if kind == "anniversary" and years < 1:
				continue
			events.append(
				{
					"type": kind,
					"employee": r.name,
					"employee_name": r.employee_name,
					"image": r.image,
					"designation": r.designation,
					"date": str(by_md[md]),
					"years": years if kind == "anniversary" else None,
					"is_me": bool(emp) and r.name == emp.name,
				}
			)
	events.sort(key=lambda e: (e["date"], e["type"]))
	return events[:12]


def _next_holidays(emp, limit=3) -> list[dict]:
	hl = attendance.holiday_list_for(emp)
	if not hl:
		return []
	rows = frappe.get_all(
		"Holiday",
		filters={"parent": hl, "holiday_date": [">=", nowdate()], "weekly_off": 0},
		fields=["holiday_date", "description"],
		order_by="holiday_date asc",
		limit_page_length=limit,
	)
	return [{"date": str(r.holiday_date), "description": r.description} for r in rows]


def _recent_requests(settings, limit=6) -> list[dict]:
	"""Latest documents created by the user in the published request modules."""
	user = frappe.session.user
	# a deterministic order (never a set): Leave first, then pinned modules and request-like groups, then the rest
	rows = [r for r in settings.modules if cint(r.enabled) and r.module_type == "DocType" and r.reference_doctype]
	rows.sort(key=lambda r: (not cint(r.show_on_home), r.group_name not in ("Requests", "Finance", "Main"), r.idx))
	targets = ["Leave Application"] if can("Leave Application") else []
	targets += [r.reference_doctype for r in rows if r.reference_doctype not in targets]

	items = []
	for dt in targets[:12]:
		if not can(dt):
			continue
		meta = frappe.get_meta(dt)
		status_field = next((f for f in ("workflow_state", "status", "approval_status") if meta.has_field(f)), None)
		fields = ["name", "modified", "docstatus"] + ([status_field] if status_field else [])
		try:
			rows = frappe.get_list(
				dt, filters={"owner": user}, fields=fields, order_by="modified desc", limit_page_length=3
			)
		except Exception:
			continue
		for r in rows:
			items.append(
				{
					"doctype": dt,
					"name": r.name,
					"modified": str(r.modified),
					"docstatus": r.docstatus,
					"status": r.get(status_field) if status_field else None,
				}
			)
	items.sort(key=lambda i: i["modified"], reverse=True)
	return items[:limit]


@frappe.whitelist()
def dashboard(lang=None):
	settings = get_settings()
	emp = get_employee()
	errors: list = []
	out: dict = {"employee": emp, "errors": errors}

	if emp:
		out["checkin"] = safe(errors, "checkin", lambda: attendance.checkin_state(emp))
		out["leave_balances"] = safe(errors, "leave", lambda: leave.balances(emp, lang=lang), [])
		out["latest_payslip"] = safe(errors, "payslip", lambda: payroll.latest(emp))
		out["custody"] = safe(errors, "custody", lambda: custody.summary(emp))
		out["holidays"] = safe(errors, "holidays", lambda: _next_holidays(emp), [])
		out["events"] = safe(errors, "events", lambda: _upcoming_events(emp, settings), [])

	out["approvals"] = safe(errors, "approvals", approvals.count, 0)
	out["recent"] = safe(errors, "recent", lambda: _recent_requests(settings), [])
	out["unread"] = unread_count()
	return out


# --------------------------------------------------------------- notifications
def unread_count() -> int:
	try:
		return cint(frappe.db.count("Notification Log", {"for_user": frappe.session.user, "read": 0}))
	except Exception:
		return 0


@frappe.whitelist()
def notifications(limit=40):
	rows = frappe.get_list(
		"Notification Log",
		filters={"for_user": frappe.session.user},
		fields=["name", "subject", "type", "document_type", "document_name", "read", "creation", "from_user"],
		order_by="creation desc",
		limit_page_length=min(cint(limit) or 40, 100),
	)
	for r in rows:
		r["subject"] = strip_html_tags(r.get("subject") or "").strip()
		r["from_name"] = (
			frappe.db.get_value("User", r.get("from_user"), "full_name", cache=True) if r.get("from_user") else None
		)
	return {"items": rows, "unread": unread_count()}


@frappe.whitelist(methods=["POST"])
def mark_notification_read(name=None):
	user = frappe.session.user
	filters = {"for_user": user, "read": 0}
	if name:
		filters["name"] = name
	for n in frappe.get_all("Notification Log", filters=filters, pluck="name", limit_page_length=500):
		frappe.db.set_value("Notification Log", n, "read", 1, update_modified=False)
	return unread_count()


# --------------------------------------------------------------------- profile
@frappe.whitelist()
def profile():
	emp = get_employee()
	if not emp:
		return {"employee": None}
	extra = {}
	if emp.get("reports_to"):
		extra["reports_to_name"] = frappe.db.get_value("Employee", emp.reports_to, "employee_name")
	return {"employee": {**emp, **extra}}
