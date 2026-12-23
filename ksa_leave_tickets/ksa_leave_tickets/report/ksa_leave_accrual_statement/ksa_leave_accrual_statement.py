"""Month by month: what the accrual calculated, what was posted, and what still differs."""

import frappe
from frappe import _
from frappe.utils import flt, getdate

from ksa_leave_tickets.accrual import calc
from ksa_leave_tickets.reporting import GREEN, ORANGE, card, chart, good_or_bad, group, total

LOG = "KSA Leave Accrual Log"


def execute(filters=None):
	filters = frappe._dict(filters or {})
	data = get_data(filters)
	return get_columns(any(":" in r.period for r in data)), data, None, get_chart(data), get_summary(data)


def get_columns(service_months=False):
	return [
		{"fieldname": "employee", "label": _("Employee"), "fieldtype": "Link", "options": "Employee", "width": 140},
		{"fieldname": "employee_name", "label": _("Employee Name"), "fieldtype": "Data", "width": 170},
		{"fieldname": "period", "label": _("Month"), "fieldtype": "Data", "width": 170 if service_months else 85},
		{"fieldname": "service_years", "label": _("Years"), "fieldtype": "Int", "width": 65, "disable_total": 1},
		{"fieldname": "monthly_rate", "label": _("Rate / Month"), "fieldtype": "Float", "precision": 4, "width": 95, "disable_total": 1},
		{"fieldname": "employed_days", "label": _("Employed Days"), "fieldtype": "Float", "precision": 1, "width": 100},
		{"fieldname": "unpaid_days", "label": _("Unpaid Days"), "fieldtype": "Float", "precision": 2, "width": 95},
		{"fieldname": "gross_days", "label": _("Before Unpaid"), "fieldtype": "Float", "precision": 3, "width": 100},
		{"fieldname": "deduction_days", "label": _("Unpaid Deduction"), "fieldtype": "Float", "precision": 3, "width": 115},
		{"fieldname": "month_total", "label": _("Entitlement"), "fieldtype": "Float", "precision": 3, "width": 95},
		{"fieldname": "posted", "label": _("Posted"), "fieldtype": "Float", "precision": 3, "width": 85},
		{"fieldname": "corrections", "label": _("Of Which Corrections"), "fieldtype": "Float", "precision": 3, "width": 130},
		{"fieldname": "difference", "label": _("Not Posted"), "fieldtype": "Float", "precision": 3, "width": 95},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 100},
		{"fieldname": "breakdown", "label": _("Breakdown"), "fieldtype": "Data", "width": 300},
		{"fieldname": "remarks", "label": _("Remarks"), "fieldtype": "Data", "width": 300},
	]


def get_data(filters):
	conditions = {}
	if filters.company:
		conditions["company"] = filters.company
	if filters.employee:
		conditions["employee"] = filters.employee
	if filters.from_month:
		conditions["period_start"] = (">=", calc.month_start(getdate(filters.from_month)))
	if filters.to_month:
		conditions.setdefault("period_end", ("<=", calc.month_end(getdate(filters.to_month))))
	statuses = ["Posted", "Skipped"] if (filters.show or "Posted") == "Posted" else ["Posted", "Skipped", "Preview"]
	conditions["status"] = ("in", statuses)

	# frappe.get_list applies role permissions and the employee-only row filter
	rows = frappe.get_list(
		LOG,
		filters=conditions,
		fields=[
			"employee", "employee_name", "period_start", "period_end", "entry_type", "status", "accrued_days", "month_total",
			"gross_days", "deduction_days", "employed_days", "unpaid_days", "service_years", "monthly_rate",
			"breakdown", "remarks", "creation",
		],
		order_by="employee asc, period_start asc, creation asc",
		limit_page_length=0,
	)

	out, index = [], {}
	for r in rows:
		key = (r.employee, r.period_start)
		line = index.get(key)
		if not line:
			line = index[key] = frappe._dict(
				employee=r.employee, employee_name=r.employee_name,
				period=calc.period_label(getdate(r.period_start), getdate(r.period_end)),
				month=getdate(r.period_end).strftime("%Y-%m"),  # for the chart
				posted=0.0, corrections=0.0, statuses=set(), remarks=[],
			)
			out.append(line)
		# the newest calculation describes the month
		for field in ("service_years", "monthly_rate", "employed_days", "unpaid_days", "gross_days",
				"deduction_days", "month_total", "breakdown"):
			line[field] = r[field]
		line.statuses.add(r.status)
		if r.status == "Posted":
			line.posted += flt(r.accrued_days)
			if r.entry_type == "Correction":
				line.corrections += flt(r.accrued_days)
		if r.remarks and r.status != "Posted":
			line.remarks.append(r.remarks)

	for line in out:
		line.difference = flt(flt(line.month_total) - line.posted, 3)
		if "Skipped" in line.statuses:
			line.status = _("Skipped")
		elif "Preview" in line.statuses:
			line.status = _("Preview")
		else:
			line.status = _("Posted")
		line.remarks = " | ".join(dict.fromkeys(line.remarks))
		del line["statuses"]
	return out


def get_summary(data):
	not_posted = total(data, "difference")
	unpaid = total(data, "unpaid_days", 2)
	return [
		card(_("Employees"), len({r.employee for r in data}), "Int"),
		card(_("Entitlement (Days)"), total(data, "month_total")),
		card(_("Posted (Days)"), total(data, "posted"), indicator="Green"),
		card(_("Not Posted (Days)"), not_posted, indicator=good_or_bad(abs(not_posted) >= 0.001)),
		card(_("Unpaid Days"), unpaid, indicator="Orange" if unpaid else "Green"),
	]


def get_chart(data):
	posted = group(data, "month", "posted")
	lost = group(data, "month", "deduction_days")
	return chart(
		posted.keys(),
		[(_("Posted"), posted.values()), (_("Unpaid Deduction"), [lost.get(m, 0) for m in posted])],
		colors=[GREEN, ORANGE],
		barOptions={"stacked": 1},
	)
