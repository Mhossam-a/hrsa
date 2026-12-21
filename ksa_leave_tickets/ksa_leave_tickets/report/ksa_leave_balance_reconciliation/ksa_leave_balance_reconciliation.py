"""Checks each annual-leave allocation against its ledger and the accrual log.

A healthy allocation: its fields equal its ledger, and on accrual allocations the ledger's new
leaves equal what the accrual posted plus any manual change HR made on purpose."""

import frappe
from frappe import _
from frappe.utils import flt, getdate, today

from ksa_leave_tickets.accrual.engine import LOG, MANAGED_FIELD, get_settings
from ksa_leave_tickets.reporting import GREEN, RED, card, chart, good_or_bad, group, total

TOLERANCE = 0.001


def execute(filters=None):
	filters = frappe._dict(filters or {})
	settings = get_settings()
	leave_type = filters.leave_type or settings.annual_leave_type
	if not leave_type:
		frappe.throw(_("Set the Annual Leave Type in KSA Leave Settings or choose a Leave Type"))
	data = get_data(filters, leave_type)
	return get_columns(), data, None, get_chart(data), get_summary(data)


def get_columns():
	return [
		{"fieldname": "employee", "label": _("Employee"), "fieldtype": "Link", "options": "Employee", "width": 120},
		{"fieldname": "employee_name", "label": _("Employee Name"), "fieldtype": "Data", "width": 160},
		{"fieldname": "allocation", "label": _("Leave Allocation"), "fieldtype": "Link", "options": "Leave Allocation", "width": 150},
		{"fieldname": "kind", "label": _("Kind"), "fieldtype": "Data", "width": 110},
		{"fieldname": "from_date", "label": _("From"), "fieldtype": "Date", "width": 95},
		{"fieldname": "to_date", "label": _("To"), "fieldtype": "Date", "width": 95},
		{"fieldname": "carried", "label": _("Carried Forward"), "fieldtype": "Float", "precision": 3, "width": 110},
		{"fieldname": "accrued", "label": _("Accrual Posted"), "fieldtype": "Float", "precision": 3, "width": 110},
		{"fieldname": "manual", "label": _("Manual / Opening"), "fieldtype": "Float", "precision": 3, "width": 120},
		{"fieldname": "allocated", "label": _("Allocation Total"), "fieldtype": "Float", "precision": 3, "width": 110},
		{"fieldname": "ledger", "label": _("Ledger Total"), "fieldtype": "Float", "precision": 3, "width": 100},
		{"fieldname": "balance", "label": _("Balance On Date"), "fieldtype": "Float", "precision": 3, "width": 115},
		{"fieldname": "skipped", "label": _("Skipped Months"), "fieldtype": "Int", "width": 110},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 80},
		{"fieldname": "issues", "label": _("Issues"), "fieldtype": "Data", "width": 420},
	]


def get_data(filters, leave_type):
	from hrms.hr.doctype.leave_application.leave_application import get_leave_balance_on

	on = getdate(filters.as_on or today())
	conditions = {"leave_type": leave_type, "docstatus": 1, "from_date": ("<=", on), "to_date": (">=", on)}
	if filters.company:
		conditions["company"] = filters.company
	if filters.employee:
		conditions["employee"] = filters.employee
	allocations = frappe.get_all(
		"Leave Allocation",
		filters=conditions,
		fields=[
			"name", "employee", "employee_name", "from_date", "to_date", "total_leaves_allocated",
			"new_leaves_allocated", "unused_leaves", "leave_policy_assignment", MANAGED_FIELD, "expired",
		],
		order_by="employee",
	)
	if not allocations:
		return []
	names = [a.name for a in allocations]

	ledger = {}
	for r in frappe.db.sql(
		"""select transaction_name, is_carry_forward, sum(leaves) leaves
		from `tabLeave Ledger Entry`
		where transaction_type = 'Leave Allocation' and transaction_name in %s and docstatus = 1 and is_expired = 0
		group by transaction_name, is_carry_forward""",
		[names],
		as_dict=True,
	):
		ledger.setdefault(r.transaction_name, {})[r.is_carry_forward] = flt(r.leaves)

	posted = dict(
		frappe.db.sql(
			f"""select leave_allocation, sum(accrued_days) from `tab{LOG}`
			where status = 'Posted' and leave_allocation in %s group by leave_allocation""",
			[names],
		)
	)
	skipped = {}
	for a in allocations:
		skipped[a.name] = frappe.db.count(
			LOG,
			{
				"employee": a.employee,
				"status": "Skipped",
				"period_start": ("between", [a.from_date, a.to_date]),
			},
		)

	out = []
	for a in allocations:
		new = ledger.get(a.name, {}).get(0, 0.0)
		carried = ledger.get(a.name, {}).get(1, 0.0)
		accrued = flt(posted.get(a.name))
		issues = []
		if abs(flt(a.new_leaves_allocated) - new) > TOLERANCE:
			issues.append(_("New Leaves Allocated ({0}) differs from its ledger ({1})").format(a.new_leaves_allocated, flt(new, 3)))
		if abs(flt(a.total_leaves_allocated) - (new + carried)) > TOLERANCE:
			issues.append(_("Total ({0}) differs from its ledger ({1})").format(a.total_leaves_allocated, flt(new + carried, 3)))
		if a.leave_policy_assignment and accrual_posted(accrued):
			issues.append(_("Accrual posted on top of a Leave Policy allocation"))
		if skipped[a.name]:
			issues.append(_("{0} month(s) skipped: see the Accrual Log").format(skipped[a.name]))
		kind = (
			_("Leave Policy") if a.leave_policy_assignment else (_("KSA Accrual") if a.get(MANAGED_FIELD) else _("Manual"))
		)
		row = frappe._dict(
			employee=a.employee,
			employee_name=a.employee_name,
			allocation=a.name,
			kind=kind,
			from_date=a.from_date,
			to_date=a.to_date,
			carried=carried,
			accrued=accrued,
			manual=flt(new - accrued, 3),
			allocated=flt(a.total_leaves_allocated),
			ledger=flt(new + carried, 3),
			balance=flt(get_leave_balance_on(a.employee, leave_type, on), 3),
			skipped=skipped[a.name],
			status=_("Check") if issues else _("OK"),
			issues="; ".join(issues),
		)
		if not filters.only_issues or issues:
			out.append(row)
	return out


def accrual_posted(value):
	return abs(flt(value)) > TOLERANCE


def get_summary(data):
	issues = sum(1 for r in data if r.issues)
	return [
		card(_("Allocations"), len(data), "Int"),
		card(_("Need Checking"), issues, "Int", good_or_bad(issues)),
		card(_("Accrual Posted (Days)"), total(data, "accrued"), indicator="Green"),
		card(_("Balance On Date (Days)"), total(data, "balance")),
	]


def get_chart(data):
	counts = group(data, "status")
	colors = [RED if k == _("Check") else GREEN for k in counts]
	return chart(counts.keys(), [(_("Allocations"), counts.values())], kind="donut", fieldtype="Int", colors=colors)
