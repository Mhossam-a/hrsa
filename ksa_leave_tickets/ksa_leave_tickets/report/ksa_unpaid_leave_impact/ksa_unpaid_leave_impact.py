"""Months where unpaid leave (or absence, if enabled) reduced the annual-leave accrual."""

import frappe
from frappe import _
from frappe.utils import flt, getdate

from ksa_leave_tickets.accrual import calc
from ksa_leave_tickets.accrual.engine import LOG, get_settings, unpaid_leave_types
from ksa_leave_tickets.reporting import ORANGE, card, chart, group, total


def execute(filters=None):
	filters = frappe._dict(filters or {})
	columns = [
		{"fieldname": "employee", "label": _("Employee"), "fieldtype": "Link", "options": "Employee", "width": 140},
		{"fieldname": "employee_name", "label": _("Employee Name"), "fieldtype": "Data", "width": 170},
		{"fieldname": "period", "label": _("Month"), "fieldtype": "Data", "width": 110},
		{"fieldname": "unpaid_days", "label": _("Unpaid Days"), "fieldtype": "Float", "precision": 2, "width": 100},
		{"fieldname": "gross_days", "label": _("Would Have Accrued"), "fieldtype": "Float", "precision": 3, "width": 135},
		{"fieldname": "month_total", "label": _("Accrued"), "fieldtype": "Float", "precision": 3, "width": 90},
		{"fieldname": "days_lost", "label": _("Days Not Accrued"), "fieldtype": "Float", "precision": 3, "width": 125},
		{"fieldname": "applications", "label": _("Unpaid Leave Applications"), "fieldtype": "Data", "width": 320},
	]
	data = get_data(filters)
	return columns, data, None, get_chart(data), get_summary(data)


def get_data(filters):
	conditions = {"status": ("in", ["Posted", "Preview"]), "unpaid_days": (">", 0)}
	if filters.company:
		conditions["company"] = filters.company
	if filters.employee:
		conditions["employee"] = filters.employee
	if filters.from_month:
		conditions["period_start"] = (">=", calc.month_start(getdate(filters.from_month)))
	if filters.to_month:
		conditions["period_end"] = ("<=", calc.month_end(getdate(filters.to_month)))
	rows = frappe.get_list(
		LOG,
		filters=conditions,
		fields=["employee", "employee_name", "period_start", "period_end", "unpaid_days", "gross_days", "month_total", "creation"],
		order_by="employee asc, period_start asc, creation asc",
		limit_page_length=0,
	)
	latest = {}
	for r in rows:
		latest[(r.employee, r.period_start)] = r  # the newest calculation wins

	types = list(unpaid_leave_types(get_settings()))
	out = []
	for (employee, start), r in latest.items():
		apps = []
		if types:
			apps = frappe.get_all(
				"Leave Application",
				filters={
					"employee": employee,
					"leave_type": ("in", types),
					"docstatus": 1,
					"status": "Approved",
					"from_date": ("<=", r.period_end),
					"to_date": (">=", start),
				},
				pluck="name",
			)
		out.append(
			{
				"employee": employee,
				"employee_name": r.employee_name,
				"period": calc.period_label(getdate(start), getdate(r.period_end)),
				"month": getdate(r.period_end).strftime("%Y-%m"),  # for the chart
				"unpaid_days": r.unpaid_days,
				"gross_days": r.gross_days,
				"month_total": r.month_total,
				"days_lost": flt(flt(r.gross_days) - flt(r.month_total), 3),
				"applications": ", ".join(apps),
			}
		)
	return out


def get_summary(data):
	lost = total(data, "days_lost")
	return [
		card(_("Employees"), len({r["employee"] for r in data}), "Int"),
		card(_("Unpaid Days"), total(data, "unpaid_days", 2), indicator="Orange"),
		card(_("Days Not Accrued"), lost, indicator="Red" if lost else "Green"),
	]


def get_chart(data):
	lost = group(data, "month", "days_lost")
	return chart(lost.keys(), [(_("Days Not Accrued"), lost.values())], colors=[ORANGE])
