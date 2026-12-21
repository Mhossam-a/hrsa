"""Money value of the unused annual-leave balance on a date (for the accountant's provision).

Daily wage = monthly wage / divisor (30 by default). The monthly wage comes from the latest
Salary Structure Assignment base, or from the gross pay of the latest submitted Salary Slip."""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, today

from ksa_leave_tickets.accrual.engine import get_settings
from ksa_leave_tickets.reporting import BLUE, card, chart, currency_of, good_or_bad, total
from ksa_leave_tickets.wages import ASSIGNMENT, DAYS_IN_MONTH
from ksa_leave_tickets.wages import monthly_wage as wage


def execute(filters=None):
	filters = frappe._dict(filters or {})
	settings = get_settings()
	leave_type = filters.leave_type or settings.annual_leave_type
	if not leave_type:
		frappe.throw(_("Set the Annual Leave Type in KSA Leave Settings or choose a Leave Type"))
	columns = [
		{"fieldname": "employee", "label": _("Employee"), "fieldtype": "Link", "options": "Employee", "width": 120},
		{"fieldname": "employee_name", "label": _("Employee Name"), "fieldtype": "Data", "width": 170},
		{"fieldname": "department", "label": _("Department"), "fieldtype": "Link", "options": "Department", "width": 140},
		{"fieldname": "balance", "label": _("Leave Balance (Days)"), "fieldtype": "Float", "precision": 3, "width": 140},
		{"fieldname": "monthly_wage", "label": _("Monthly Wage"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "daily_wage", "label": _("Daily Wage"), "fieldtype": "Currency", "options": "currency", "width": 110, "disable_total": 1},
		{"fieldname": "liability", "label": _("Liability Amount"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "wage_source", "label": _("Wage Source"), "fieldtype": "Data", "width": 220},
		{"fieldname": "currency", "label": _("Currency"), "fieldtype": "Link", "options": "Currency", "hidden": 1},
	]
	data = get_data(filters, leave_type)
	return columns, data, None, get_chart(data), get_summary(data, filters)


def get_data(filters, leave_type):
	from hrms.hr.doctype.leave_application.leave_application import get_leave_balance_on

	on = getdate(filters.as_on or today())
	divisor = cint(filters.divisor) or DAYS_IN_MONTH
	basis = filters.wage_basis or ASSIGNMENT
	conditions = {"status": "Active", "date_of_joining": ("<=", on)}
	if filters.company:
		conditions["company"] = filters.company
	if filters.department:
		conditions["department"] = filters.department
	employees = frappe.get_all(
		"Employee", filters=conditions, fields=["name", "employee_name", "department", "company"], order_by="name"
	)
	# a submitted end-of-service settlement already turned the balance into an Additional Salary
	settled = set(frappe.get_all("KSA Leave Settlement", filters={"docstatus": 1}, pluck="employee"))
	out = []
	for emp in employees:
		if emp.name in settled:
			continue
		bal = flt(get_leave_balance_on(emp.name, leave_type, on), 3)
		if not bal and not filters.include_zero:
			continue
		monthly, currency, source = wage(emp.name, on, basis)
		daily = flt(monthly / divisor, 2) if monthly else 0
		out.append(
			{
				"employee": emp.name,
				"employee_name": emp.employee_name,
				"department": emp.department,
				"balance": bal,
				"monthly_wage": monthly,
				"daily_wage": daily,
				"liability": flt(bal * daily, 2),
				"wage_source": source,
				"currency": currency or frappe.get_cached_value("Company", emp.company, "default_currency"),
			}
		)
	return out


def get_summary(data, filters):
	currency = currency_of(data, filters.company)
	no_wage = sum(1 for r in data if not r["monthly_wage"])
	return [
		card(_("Employees"), len(data), "Int"),
		card(_("Leave Balance (Days)"), total(data, "balance")),
		card(_("Liability Amount"), total(data, "liability", 2), "Currency", "Blue", currency),
		card(_("Without a Wage"), no_wage, "Int", good_or_bad(no_wage)),
	]


def get_chart(data):
	by_dept = {}
	for r in data:
		key = r["department"] or _("No Department")
		by_dept[key] = by_dept.get(key, 0) + r["liability"]
	top = sorted(by_dept.items(), key=lambda kv: -kv[1])[:10]
	return chart([k for k, _v in top], [(_("Liability Amount"), [v for _k, v in top])], fieldtype="Currency", colors=[BLUE])
