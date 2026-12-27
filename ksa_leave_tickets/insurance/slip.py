"""The employee share on the salary slip, when KSA HR Settings adds it automatically."""

import frappe
from frappe.utils import flt, get_first_day, get_last_day

from ksa_leave_tickets.insurance import AUTOMATIC
from ksa_leave_tickets.insurance.calc import FIELDS, components, contribution, get_settings

SLIP = "Salary Slip"


def full_month_wage(rows, wanted) -> float:
	"""Basic and housing before unpaid days are taken off. ``rows``: earnings of a salary slip."""
	return sum(
		flt(r.get("default_amount")) or flt(r.get("amount"))
		for r in rows
		if r.get("salary_component") in wanted and not r.get("additional_salary")
	)


def in_structure(structure, component) -> bool:
	return bool(
		structure
		and frappe.db.exists(
			"Salary Detail", {"parent": structure, "parenttype": "Salary Structure", "salary_component": component}
		)
	)


def deducted(component, month, employees=None, exclude=None) -> dict:
	"""{employee: amount} of the share in the salary slips of the month, drafts included. A row outside
	the total is only shown on the slip, so nothing was taken for it."""
	conditions = {
		"docstatus": ("<", 2),
		"end_date": ("between", [get_first_day(month), get_last_day(month)]),
		"name": ("!=", exclude or ""),
	}
	if employees is not None:
		conditions["employee"] = ("in", list(employees) or [""])
	slips = dict(frappe.get_all(SLIP, filters=conditions, fields=["name", "employee"], as_list=True))
	out = {}
	if not slips or not component:
		return out
	for row in frappe.get_all(
		"Salary Detail",
		filters={
			"parenttype": SLIP, "parentfield": "deductions", "parent": ("in", list(slips)),
			"salary_component": component, "do_not_include_in_total": 0,
		},
		fields=["parent", "amount"],
	):
		employee = slips[row.parent]
		out[employee] = out.get(employee, 0) + flt(row.amount)
	return out


def on_validate(doc, method=None):
	settings = get_settings()
	component = settings.gosi_component
	if settings.gosi_deduct != AUTOMATIC or not component or doc.docstatus != 0:
		return
	if in_structure(doc.salary_structure, component):
		return  # the structure calculates it: adding ours would fight with it or deduct it twice
	emp = frappe.db.get_value("Employee", doc.employee, FIELDS, as_dict=True)
	due = contribution(emp, full_month_wage(doc.earnings, components(settings)), doc.end_date, settings).employee_share
	due -= flt(deducted(component, doc.end_date, [doc.employee], exclude=doc.name).get(doc.employee))
	mine = [r for r in doc.deductions if r.salary_component == component and not r.additional_salary]
	others = flt(doc.total_deduction) - sum(flt(r.amount) for r in mine) + flt(doc.get("total_loan_repayment"))
	# never below zero pay: what is left shows as a difference in the KSA Social Insurance report
	due = flt(min(max(due, 0), max(flt(doc.gross_pay) - others, 0)), 2)
	if flt(sum(flt(r.amount) for r in mine), 2) == due and len(mine) < 2:
		return
	doc.set("deductions", [r for r in doc.deductions if r not in mine])
	if due:
		add_row(doc, component, due)
	for i, row in enumerate(doc.deductions, 1):
		row.idx = i
	doc.calculate_net_pay()
	doc.compute_year_to_date()
	doc.compute_month_to_date()
	doc.compute_component_wise_year_to_date()


def add_row(doc, component, amount):
	fields = [
		"salary_component_abbr", "do_not_include_in_total", "do_not_include_in_accounts", "is_tax_applicable",
		"variable_based_on_taxable_salary", "exempted_from_income_tax",
	]
	about = frappe.get_cached_value("Salary Component", component, fields, as_dict=True)
	about["abbr"] = about.pop("salary_component_abbr")
	# the month is already counted by the GOSI rule, so payment days never touch it
	doc.append("deductions", {**about, "salary_component": component, "depends_on_payment_days": 0, "amount": amount, "default_amount": amount})
