"""Everything My Page shows, in one call. An employee gets their own page; HR can open anybody's."""

import frappe
from frappe import _
from frappe.utils import add_days, cint, date_diff, flt, getdate, today

from ksa_leave_tickets.accrual import calc
from ksa_leave_tickets.accrual.engine import category_on, get_settings
from ksa_leave_tickets.contracts import CONTRACT, FIXED, term_on
from ksa_leave_tickets.contracts import current as now
from ksa_leave_tickets.contracts.plan import days_text
from ksa_leave_tickets.ksa_mobile_app.api import approvals, attendance, custody, leave, payroll
from ksa_leave_tickets.ksa_mobile_app.api.core import _currency, _next_holidays
from ksa_leave_tickets.ksa_mobile_app.utils import can, employee_row, get_employee, safe
from ksa_leave_tickets.ksa_my_page import requests
from ksa_leave_tickets.residency.documents import of_employee
from ksa_leave_tickets.tickets.entitlements import covered, summarize

HR_ROLES = ("HR Manager", "HR User", "System Manager")
ENTITLEMENT = "KSA Ticket Entitlement"
APPROVALS_SHOWN = 6


@frappe.whitelist()
def get(employee: str | None = None):
	emp, own = whose(employee)
	can_choose = bool(set(HR_ROLES) & set(frappe.get_roles()))
	if not emp:
		return {"employee": None, "own": own, "can_choose": can_choose}
	has_own = own or bool(get_employee())

	errors: list = []
	kinds = safe(errors, "types", requests.types, [])
	part = lambda name, fn, default=None: safe(errors, name, fn, default)  # noqa: E731
	out = {
		"employee": person(emp),
		"own": own,
		"can_choose": can_choose,
		"has_own": has_own,
		"currency": _currency(emp),
		"leave": part("leave", lambda: leave_card(emp)),
		"tickets": part("tickets", lambda: ticket_card(emp)),
		"contract": part("contract", lambda: contract_card(emp)),
		"documents": part("documents", lambda: documents_card(emp)),
		"salary": part("salary", lambda: salary_card(emp, own)),
		"shift": part("shift", lambda: attendance.get_shift(emp)),
		"holidays": part("holidays", lambda: _next_holidays(emp), []),
		"custody": part("custody", lambda: custody.summary(emp)),
		"actions": [
			{k: kind[k] for k in ("doctype", "label", "icon", "color", "group", "employee_field")} for kind in kinds if kind.can_create
		],
		"requests": part("requests", lambda: requests.collect(emp, kinds, errors), []),
		"approvals": part("approvals", waiting_for_me) if own else None,
	}
	for error in errors:  # a part that fails is left out of the page, and HR can see why
		frappe.log_error(title=f"My Page: {error['section']}", message=error["error"])
	return out


def whose(employee) -> tuple[dict | None, bool]:
	mine = get_employee()
	if not employee or (mine and employee == mine.name):
		return mine, True
	frappe.only_for(HR_ROLES)
	frappe.has_permission("Employee", "read", employee, throw=True)
	return employee_row(employee), False


def person(emp) -> dict:
	joined = getdate(emp.date_of_joining) if emp.date_of_joining else None
	months = 0
	if joined and joined <= getdate(today()):
		on = getdate(today())
		months = (on.year - joined.year) * 12 + on.month - joined.month - (on.day < joined.day)
	return {
		"name": emp.name,
		"employee_name": emp.employee_name,
		"first_name": emp.first_name or emp.employee_name,
		"image": emp.image,
		"designation": emp.designation and _(emp.designation),
		"department": emp.department and frappe.db.get_value("Department", emp.department, "department_name", cache=True),
		"company": emp.company,
		"manager": emp.reports_to and frappe.db.get_value("Employee", emp.reports_to, "employee_name"),
		"date_of_joining": joined and str(joined),
		"service_years": months // 12,
		"service_months": months % 12,
	}


# ------------------------------------------------------------------------------------- the cards


def leave_card(emp) -> dict:
	settings = get_settings()
	annual = settings.annual_leave_type
	balances = leave.balances(emp)  # the annual leave first
	for row in balances:
		leave_type = row["leave_type"]
		row["label"] = _(leave_type)
	rate = None
	if annual and settings.enabled and not frappe.db.get_value("Employee", emp.name, "ksa_exclude_from_accrual"):
		rate = days_text(category_on(emp.name, settings=settings))
	coming = None
	if can(requests.LEAVE):
		rows = frappe.get_list(
			requests.LEAVE,
			filters={"employee": emp.name, "docstatus": 1, "status": "Approved", "to_date": (">=", today())},
			fields=["name", "leave_type", "from_date", "to_date", "total_leave_days"],
			order_by="from_date",
			limit_page_length=1,
		)
		if rows:
			row = rows[0]
			coming = {
				"name": row.name,
				"text": requests.summary(frappe.get_meta(requests.LEAVE), row, []),
				"in_days": date_diff(row.from_date, today()),
			}
	return {"balances": balances, "annual": annual, "rate": rate, "coming": coming}


def ticket_card(emp) -> dict | None:
	row = frappe.db.get_value(
		"Employee", emp.name, ["ksa_ticket_policy", "ksa_ticket_destination", "date_of_joining"], as_dict=True
	)
	ready = []
	if can(ENTITLEMENT):
		ready = frappe.get_list(
			ENTITLEMENT,
			filters={"employee": emp.name, "status": "Available"},
			fields=["name", "due_date", "expiry_date", "travellers_summary", "destination"],
			order_by="expiry_date",
			limit_page_length=5,
		)
	if not row.ksa_ticket_policy:
		return {"ready": ready} if ready else None
	policy = frappe.get_cached_doc("KSA Ticket Policy", row.ksa_ticket_policy)
	on = getdate(today())
	people = covered(now.family_rows(frappe.get_doc("Employee", emp.name).get("ksa_dependents")), policy, on)
	return {
		"ready": ready,
		"destination": row.ksa_ticket_destination,
		"people": summarize([{"traveller_type": "Employee"}, *people]),
		"cycle_years": max(cint(policy.cycle_years), 1),
		"next_due": str(next_due(getdate(row.date_of_joining), policy, on)) if row.date_of_joining else None,
	}


def next_due(joined, policy, on):
	"""The first ticket after ``on``: a whole number of cycles since joining, from the policy's start."""
	cycle = max(cint(policy.cycle_years), 1)
	first = max(getdate(policy.generate_from), getdate(add_days(on, 1)))
	k = max(calc.completed_years(joined, first) // cycle, 1)
	while calc.add_years(joined, k * cycle) < first:
		k += 1
	return calc.add_years(joined, k * cycle)


def contract_card(emp) -> dict | None:
	"""Only the terms: the contract itself opens for HR. Without one, the end date on the Employee."""
	on = getdate(today())
	rows = frappe.get_all(
		CONTRACT,
		filters={"employee": emp.name, "docstatus": 1},
		fields=["name", "contract_type", "start_date", "end_date", "renews", "effective_from", "probation_end", "notice_days"],
		order_by="effective_from desc, creation desc",
	)
	row = next((r for r in rows if getdate(r.effective_from) <= on), rows[-1] if rows else None)
	if not row:
		end = frappe.db.get_value("Employee", emp.name, "contract_end_date")
		return {"end": str(end), "days_left": date_diff(end, on)} if end else None
	last = rows[0]
	out = {
		"fixed": row.contract_type == FIXED,
		"start": str(row.start_date),
		"notice_days": cint(row.notice_days),
		"probation_end": str(row.probation_end) if row.probation_end and getdate(row.probation_end) >= on else None,
	}
	if out["fixed"] and row.end_date:
		start, end = term_on(row.start_date, row.end_date, on) if cint(row.renews) else (row.start_date, row.end_date)
		out.update(start=str(start), end=str(end), days_left=date_diff(end, on), days=date_diff(end, start) + 1, renews=cint(row.renews))
		if last.name != row.name and (not last.end_date or getdate(last.end_date) > getdate(row.end_date)):
			out["renewed_until"] = str(last.end_date) if last.end_date else _("Open-Ended")
	return out


def documents_card(emp) -> list:
	"""Iqama, work permit, medical insurance and passport, the family's Iqamas too: the first to end first."""
	doc = frappe.get_doc("Employee", emp.name)
	rows = [r for r in of_employee(doc, family=doc.get("ksa_dependents")) if r.expiry]
	return [
		{"label": _(r.document), "dependent": r.dependent, "expiry": str(r.expiry), "days_left": r.days_left, "state": r.state, "urgent": r.urgent}
		for r in sorted(rows, key=lambda r: r.expiry)
	]


def salary_card(emp, own) -> dict | None:
	if own and not cint(get_settings().my_page_salary):
		return None
	out = {"mask": bool(cint(get_settings().mask_amounts_by_default)), "slip": payroll.latest(emp)}
	if own or can(now.ASSIGNMENT):
		row = now.assignment_on(emp.name, getdate(today()))
		if row:
			out.update(base=flt(row.base), variable=flt(row.variable), currency=row.currency, since=str(row.from_date))
	return out if out["slip"] or "base" in out else None


def waiting_for_me() -> dict:
	items = approvals.collect(frappe.local.lang)
	shown = [{k: i[k] for k in ("doctype", "name", "employee_name", "created")} for i in items[:APPROVALS_SHOWN]]
	for item in shown:
		doctype = item["doctype"]
		item["label"] = _(doctype)
	return {"count": len(items), "items": shown}
