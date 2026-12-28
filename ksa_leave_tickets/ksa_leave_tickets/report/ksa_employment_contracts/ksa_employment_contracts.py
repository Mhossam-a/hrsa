"""Contracts that end soon, that ended and nobody renewed, all the running ones, or the employees
without a contract in the system."""

import frappe
from frappe import _
from frappe.utils import cint, date_diff, getdate, today

from ksa_leave_tickets.contracts import CONTRACT, FIXED, last_day_to_refuse
from ksa_leave_tickets.contracts.plan import open_ended_state
from ksa_leave_tickets.reporting import ORANGE, card, chart

ENDING, EXPIRED, RUNNING, MISSING = "Ending Soon", "Ended, Not Renewed", "All Running", "Employees Without a Contract"
FIELDS = [
	"name", "employee", "employee_name", "company", "department", "contract_type", "start_date", "end_date", "status",
	"renewal_no", "renews", "renewal_notice_days", "first_contract_start", "probation_days", "probation_end",
]


def execute(filters=None):
	filters = frappe._dict(filters or {})
	show = filters.show or ENDING
	staff = employees(filters)
	contracts = [c for c in latest_contracts(filters) if c.employee in staff]
	for c in contracts:
		c.days_left = date_diff(c.end_date, today()) if c.contract_type == FIXED and c.end_date else None
		c.probation_end = c.probation_end if cint(c.probation_days) and getdate(c.probation_end) >= getdate(today()) else None
		c.law = law_text(c)
		c.decide_in = c.days_left
		if c.days_left is not None and c.renews:
			c.refuse_by = last_day_to_refuse(c.end_date, c.renewal_notice_days)
			c.decide_in = date_diff(c.refuse_by, today())
	expired = [c for c in contracts if c.days_left is not None and c.days_left < 0 and not c.renews]
	running = [c for c in contracts if c not in expired]
	within = cint(filters.days) or 90
	ending = [c for c in running if c.decide_in is not None and c.decide_in <= within]
	covered = {c.employee for c in contracts}
	missing = [e for name, e in staff.items() if name not in covered]

	rows = {ENDING: ending, EXPIRED: expired, RUNNING: running, MISSING: missing}[show]
	rows.sort(key=lambda r: (str(r.get("end_date") or "9999"), r.employee_name or ""))
	for r in rows:
		r.contract_type, r.status = _(r.contract_type or ""), _(r.get("status") or "")
	return columns(show), rows, None, get_chart(running), summary(running, ending, expired, missing, within)


def columns(show):
	employee = [
		{"fieldname": "employee", "label": _("Employee"), "fieldtype": "Link", "options": "Employee", "width": 140},
		{"fieldname": "employee_name", "label": _("Employee Name"), "fieldtype": "Data", "width": 170},
		{"fieldname": "department", "label": _("Department"), "fieldtype": "Link", "options": "Department", "width": 140},
	]
	if show == MISSING:
		return [
			*employee,
			{"fieldname": "date_of_joining", "label": _("Date of Joining"), "fieldtype": "Date", "width": 120},
			{"fieldname": "contract_end_date", "label": _("Contract End Date"), "fieldtype": "Date", "width": 130},
			{"fieldname": "company", "label": _("Company"), "fieldtype": "Link", "options": "Company", "width": 170},
		]
	return [
		{"fieldname": "name", "label": _("Contract"), "fieldtype": "Link", "options": CONTRACT, "width": 150},
		*employee,
		{"fieldname": "contract_type", "label": _("Contract Type"), "fieldtype": "Data", "width": 110},
		{"fieldname": "start_date", "label": _("From"), "fieldtype": "Date", "width": 115},
		{"fieldname": "end_date", "label": _("To"), "fieldtype": "Date", "width": 115},
		{"fieldname": "days_left", "label": _("Days Left"), "fieldtype": "Int", "width": 115},
		{"fieldname": "refuse_by", "label": _("Last Day to Refuse the Renewal"), "fieldtype": "Date", "width": 175},
		{"fieldname": "renewal_no", "label": _("Times Renewed"), "fieldtype": "Int", "width": 100},
		{"fieldname": "probation_end", "label": _("Probation Ends On"), "fieldtype": "Date", "width": 120},
		{"fieldname": "law", "label": _("Article 55"), "fieldtype": "Data", "width": 230},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 100},
	]


def employees(filters):
	conditions = {"status": ("not in", ["Left", "Inactive"])}
	for key in ("company", "department"):
		if filters.get(key):
			conditions[key] = filters[key]
	if filters.employee:
		conditions["name"] = filters.employee
	rows = frappe.get_list(
		"Employee",
		filters=conditions,
		fields=["name as employee", "employee_name", "department", "company", "date_of_joining", "contract_end_date"],
		limit_page_length=0,
	)
	return {r.employee: r for r in rows}


def latest_contracts(filters):
	"""The last submitted contract of each employee (no other contract renews or changes it)."""
	conditions = {"docstatus": 1}
	if filters.company:
		conditions["company"] = filters.company
	if filters.employee:
		conditions["employee"] = filters.employee
	rows = frappe.get_list(
		CONTRACT, filters=conditions, fields=[*FIELDS, "previous_contract", "effective_from"], limit_page_length=0,
		order_by="start_date desc, effective_from desc",
	)
	replaced = {r.previous_contract for r in rows if r.previous_contract}
	out = {}
	for r in rows:
		if r.name not in replaced:
			out.setdefault(r.employee, r)
	return list(out.values())


def law_text(c):
	if c.contract_type != FIXED or not c.end_date:
		return ""
	state = open_ended_state(c)
	if state == "now" or (state == "after" and c.days_left < 0):
		return _("Counts as open-ended by now")
	if state == "after":
		return _("Open-ended if the work goes on after it")
	if c.days_left < 0:
		return _("Renewed by itself: press Renew") if c.renews else _("Work went on without a renewal: open-ended")
	return ""


def summary(running, ending, expired, missing, within):
	probation = sum(1 for c in running if c.probation_end)
	return [
		card(_("Running Contracts"), len(running), "Int", "Blue"),
		card(_("Ending in {0} Days").format(within), len(ending), "Int", "Orange" if ending else "Green"),
		card(_("Ended, Not Renewed"), len(expired), "Int", "Red" if expired else "Green"),
		card(_("In Probation"), probation, "Int", "Blue"),
		card(_("Employees Without a Contract"), len(missing), "Int", "Orange" if missing else "Green"),
	]


def get_chart(running):
	"""How many running contracts end in each of the next 12 months."""
	first = getdate(today()).replace(day=1)
	months = []
	for i in range(12):
		year, month = first.year + (first.month - 1 + i) // 12, (first.month - 1 + i) % 12 + 1
		months.append((year, month))
	ends = [(getdate(c.end_date).year, getdate(c.end_date).month) for c in running if c.days_left is not None]
	counts = [ends.count(m) for m in months]
	if not any(counts):
		return None
	return chart([f"{m:02d}/{y}" for y, m in months], [(_("Contracts Ending"), counts)], fieldtype="Int", colors=[ORANGE])
