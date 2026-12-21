"""Employees who reach the higher annual-leave rate (5 years by default) soon, or recently."""

import frappe
from frappe import _
from frappe.utils import cint, getdate, today

from ksa_leave_tickets.accrual import calc
from ksa_leave_tickets.accrual.engine import get_settings
from ksa_leave_tickets.reporting import PURPLE, card, chart, group


def execute(filters=None):
	filters = frappe._dict(filters or {})
	settings = get_settings()
	years = cint(settings.threshold_years) if settings.threshold_years is not None else 5
	on = getdate(filters.as_on or today())
	ahead = cint(filters.months_ahead) if filters.months_ahead is not None else 3
	back = cint(filters.months_back) if filters.months_back is not None else 1
	window_from = calc.add_months(on, -back)
	window_to = calc.month_end(calc.add_months(on, ahead))

	columns = [
		{"fieldname": "employee", "label": _("Employee"), "fieldtype": "Link", "options": "Employee", "width": 120},
		{"fieldname": "employee_name", "label": _("Employee Name"), "fieldtype": "Data", "width": 170},
		{"fieldname": "department", "label": _("Department"), "fieldtype": "Link", "options": "Department", "width": 140},
		{"fieldname": "service_start", "label": _("Service Start"), "fieldtype": "Date", "width": 105},
		{"fieldname": "milestone", "label": _("Higher Rate From"), "fieldtype": "Date", "width": 120},
		{"fieldname": "days_to_go", "label": _("Days To Go"), "fieldtype": "Int", "width": 95},
		{"fieldname": "current_days", "label": _("Days / Year Now"), "fieldtype": "Float", "width": 115},
		{"fieldname": "new_days", "label": _("Days / Year After"), "fieldtype": "Float", "width": 120},
	]
	conditions = {"status": "Active"}
	if filters.company:
		conditions["company"] = filters.company
	out = []
	for emp in frappe.get_all(
		"Employee",
		filters=conditions,
		fields=["name", "employee_name", "department", "date_of_joining", "ksa_service_start_date", "ksa_exclude_from_accrual"],
	):
		if emp.ksa_exclude_from_accrual:
			continue
		start = getdate(emp.ksa_service_start_date or emp.date_of_joining)
		milestone = calc.add_years(start, years)
		if not window_from <= milestone <= window_to:
			continue
		out.append(
			{
				"employee": emp.name,
				"employee_name": emp.employee_name,
				"department": emp.department,
				"service_start": start,
				"milestone": milestone,
				"days_to_go": (milestone - on).days,
				"current_days": settings.days_after_threshold if milestone <= on else settings.days_before_threshold,
				"new_days": settings.days_after_threshold,
			}
		)
	out.sort(key=lambda r: r["milestone"])
	return columns, out, None, get_chart(out), get_summary(out)


def get_summary(rows):
	coming = [r for r in rows if r["days_to_go"] > 0]
	return [
		card(_("Reached"), len(rows) - len(coming), "Int", "Green"),
		card(_("Coming Up"), len(coming), "Int", "Orange" if coming else "Green"),
		card(
			_("Extra Days per Year"),
			sum((r["new_days"] or 0) - (r["current_days"] or 0) for r in coming),
			"Float",
			"Blue",
		),
	]


def get_chart(rows):
	for r in rows:
		r["_month"] = r["milestone"].strftime("%Y-%m")
	counts = group(rows, "_month")
	for r in rows:
		del r["_month"]
	return chart(counts.keys(), [(_("Employees"), counts.values())], fieldtype="Int", colors=[PURPLE])
