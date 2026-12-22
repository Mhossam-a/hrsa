"""Every salary paid in advance, with its payroll state and a double-payment check."""

import frappe
from frappe import _

from ksa_leave_tickets.reporting import BLUE, card, chart, currency_of, good_or_bad, group, total


def execute(filters=None):
	filters = frappe._dict(filters or {})
	columns = [
		{"fieldname": "name", "label": _("Advance"), "fieldtype": "Link", "options": "KSA Leave Salary Advance", "width": 150},
		{"fieldname": "employee", "label": _("Employee"), "fieldtype": "Link", "options": "Employee", "width": 140},
		{"fieldname": "employee_name", "label": _("Employee Name"), "fieldtype": "Data", "width": 160},
		{"fieldname": "month", "label": _("Salary Month"), "fieldtype": "Data", "width": 100},
		{"fieldname": "advance_type", "label": _("What to Pay Early"), "fieldtype": "Select", "width": 130},
		{"fieldname": "leave_application", "label": _("Leave"), "fieldtype": "Link", "options": "Leave Application", "width": 140},
		{"fieldname": "leave_from", "label": _("Leave From"), "fieldtype": "Date", "width": 115},
		{"fieldname": "leave_to", "label": _("Leave To"), "fieldtype": "Date", "width": 115},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Select", "width": 150},
		{"fieldname": "payroll_entry", "label": _("Payroll Entry"), "fieldtype": "Link", "options": "Payroll Entry", "width": 150},
		{"fieldname": "salary_slip", "label": _("Salary Slip"), "fieldtype": "Link", "options": "Salary Slip", "width": 170},
		{"fieldname": "net_pay", "label": _("Net Pay"), "fieldtype": "Currency", "options": "currency", "width": 110},
		{"fieldname": "amount", "label": _("Amount Paid Early"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "slips_for_month", "label": _("Slips for Month"), "fieldtype": "Int", "width": 110, "disable_total": 1},
		{"fieldname": "check", "label": _("Check"), "fieldtype": "Data", "width": 260},
		{"fieldname": "currency", "label": _("Currency"), "fieldtype": "Link", "options": "Currency", "hidden": 1},
	]
	conditions = {"docstatus": 1}
	for key in ("company", "employee", "status"):
		if filters.get(key):
			conditions[key] = filters[key]
	if filters.from_date and filters.to_date:
		conditions["start_date"] = ("between", [filters.from_date, filters.to_date])
	rows = frappe.get_list(
		"KSA Leave Salary Advance",
		filters=conditions,
		fields=[
			"name", "employee", "employee_name", "start_date", "end_date", "leave_application", "leave_from", "leave_to",
			"status", "advance_type", "payroll_entry", "salary_slip", "net_pay", "amount", "currency",
		],
		order_by="start_date desc",
		limit_page_length=0,
	)
	for r in rows:
		r.month = r.start_date.strftime("%Y-%m")
		r.leave_days_only = r.advance_type == "Leave Days Only"
		r.advance_type = _(r.advance_type or "Whole Month")
		r.slips_for_month = frappe.db.count(
			"Salary Slip",
			{"employee": r.employee, "docstatus": ("!=", 2), "start_date": ("<=", r.end_date), "end_date": (">=", r.start_date)},
		)
		if r.slips_for_month > 1:
			r.check = _("More than one salary slip for this month")
		elif r.status == "Payroll Cancelled":
			r.check = _("Payroll cancelled: cancel this advance or make a new one")
		else:
			r.check = ""
	return columns, rows, None, get_chart(rows), get_summary(rows, filters)


def get_summary(rows, filters):
	issues = sum(1 for r in rows if r.check)
	paid = [r for r in rows if r.status == "Salary Slip Submitted"]
	return [
		card(_("Advances"), len(rows), "Int"),
		card(_("Paid in Advance"), total(paid, "net_pay", 2), "Currency", "Green", currency_of(rows, filters.company)),
		card(
			_("Leave Days Paid Early"),
			total([r for r in rows if r.leave_days_only], "amount", 2),
			"Currency",
			"Blue",
			currency_of(rows, filters.company),
		),
		card(_("Waiting for Payroll"), sum(1 for r in rows if r.status in ("Payroll Entry Created", "Salary Slip Created")), "Int", "Orange"),
		card(_("Need Checking"), issues, "Int", good_or_bad(issues)),
	]


def get_chart(rows):
	by_month = group(rows, "month", "net_pay")
	return chart(by_month.keys(), [(_("Net Pay"), by_month.values())], fieldtype="Currency", colors=[BLUE])
