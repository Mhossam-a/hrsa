"""One month of social insurance: the wage, the share of the employee and of the company, and whether the
salary slips deducted the same amount."""

import frappe
from frappe import _
from frappe.utils import add_months, flt, get_first_day, getdate, today

from ksa_leave_tickets.insurance.calc import get_settings
from ksa_leave_tickets.insurance.monthly import due_date, month_rows
from ksa_leave_tickets.reporting import BLUE, ORANGE, card, chart, currency_of, total


def month_of(filters):
	"""``month`` is a number and ``year`` a year; empty: the last month that ended."""
	if filters.month and filters.year:
		return getdate(f"{int(filters.year)}-{int(filters.month):02d}-01")
	return getdate(get_first_day(add_months(today(), -1)))


def execute(filters=None):
	filters = frappe._dict(filters or {})
	month = month_of(filters)
	everybody = month_rows(month, filters.company, filters.department, filters.employee)
	currency = currency_of([], filters.company)
	rows = [
		r
		for r in everybody
		if (not filters.group or r.group == filters.group) and (not filters.only_attention or r.problem)
	]
	for r in rows:
		r.group_label, r.currency = _(r.group or ""), currency
	return columns(), rows, None, get_chart(rows), summary(rows, month, currency)


def columns():
	money = lambda field, label, width=120: {"fieldname": field, "label": label, "fieldtype": "Currency", "options": "currency", "width": width}  # noqa: E731
	compare = bool(get_settings().gosi_component)
	return [
		{"fieldname": "employee", "label": _("Employee"), "fieldtype": "Link", "options": "Employee", "width": 140},
		{"fieldname": "employee_name", "label": _("Employee Name"), "fieldtype": "Data", "width": 170},
		{"fieldname": "department", "label": _("Department"), "fieldtype": "Link", "options": "Department", "width": 140},
		{"fieldname": "group_label", "label": _("Nationality Group"), "fieldtype": "Data", "width": 150},
		{"fieldname": "gosi_number", "label": _("GOSI Number"), "fieldtype": "Data", "width": 110},
		money("wage", _("Insured Wage")),
		{"fieldname": "employee_rate", "label": _("Employee %"), "fieldtype": "Percent", "precision": 2, "width": 90, "disable_total": 1},
		money("employee_share", _("Employee Share")),
		{"fieldname": "employer_rate", "label": _("Employer %"), "fieldtype": "Percent", "precision": 2, "width": 90, "disable_total": 1},
		money("employer_share", _("Employer Share")),
		money("total", _("Total")),
		*([money("deducted", _("In the Salary Slip")), money("difference", _("Difference"), 105)] if compare else []),
		{"fieldname": "problem", "label": _("Needs Attention"), "fieldtype": "Data", "width": 300},
		{"fieldname": "wage_source", "label": _("Wage Read From"), "fieldtype": "Data", "width": 170},
		{"fieldname": "currency", "label": _("Currency"), "fieldtype": "Link", "options": "Currency", "hidden": 1},
	]


def summary(rows, month, currency):
	problems = sum(1 for r in rows if r.problem)
	return [
		card(_("To Pay by {0}").format(frappe.format(due_date(month), "Date")), total(rows, "total", 2), "Currency", "Blue", currency),
		card(_("Employee Share"), total(rows, "employee_share", 2), "Currency", "Grey", currency),
		card(_("Employer Share"), total(rows, "employer_share", 2), "Currency", "Orange", currency),
		card(_("Insured Employees"), sum(1 for r in rows if r.total), "Int", "Green"),
		card(_("Needs Attention"), problems, "Int", "Red" if problems else "Green"),
	]


def get_chart(rows):
	by_department = {}
	for r in rows:
		d = by_department.setdefault(r.department or _("No Department"), [0, 0])
		d[0] += flt(r.employee_share)
		d[1] += flt(r.employer_share)
	top = sorted(by_department.items(), key=lambda x: -sum(x[1]))[:15]
	if not any(sum(v) for _k, v in top):
		return None
	return chart(
		[k for k, _v in top],
		[(_("Employee Share"), [v[0] for _k, v in top]), (_("Employer Share"), [v[1] for _k, v in top])],
		fieldtype="Currency",
		colors=[BLUE, ORANGE],
		barOptions={"stacked": 1},
	)
