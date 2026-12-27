"""Payslips (submitted Salary Slips of the logged-in employee)."""

import frappe
from frappe import _
from frappe.utils import cint, flt

from ksa_leave_tickets.ksa_mobile_app.api.leave import existing_fields
from ksa_leave_tickets.ksa_mobile_app.utils import can, get_settings, is_hr_admin, require_employee

SLIP = "Salary Slip"
LIST_FIELDS = [
	"name",
	"start_date",
	"end_date",
	"posting_date",
	"status",
	"gross_pay",
	"total_deduction",
	"net_pay",
	"rounded_total",
	"currency",
	"payroll_frequency",
	"company",
]


def latest(emp) -> dict | None:
	if not can(SLIP, "read"):
		return None
	rows = frappe.get_list(
		SLIP,
		filters={"employee": emp.name, "docstatus": 1},
		fields=existing_fields(SLIP, ["name", "start_date", "end_date", "net_pay", "currency"]),
		order_by="end_date desc",
		limit_page_length=1,
	)
	return rows[0] if rows else None


@frappe.whitelist()
def slips(year=None):
	emp = require_employee()
	if not can(SLIP, "read"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)

	rows = frappe.get_list(
		SLIP,
		filters={"employee": emp.name, "docstatus": 1},
		fields=existing_fields(SLIP, LIST_FIELDS),
		order_by="end_date desc",
		limit_page_length=0,
	)
	years = sorted({r.end_date.year for r in rows if r.get("end_date")}, reverse=True)
	selected = int(year) if year else (years[0] if years else None)
	if selected:
		rows = [r for r in rows if r.get("end_date") and r.end_date.year == selected]

	return {
		"years": years,
		"year": selected,
		"slips": rows,
		"mask": bool(get_settings().mask_amounts_by_default),
		"ytd_net": sum(flt(r.get("net_pay")) for r in rows),
	}


@frappe.whitelist()
def slip(name):
	emp = require_employee()
	doc = frappe.get_doc(SLIP, name)
	doc.check_permission("read")
	# a payslip is personal: only HR may open somebody else's through the app
	if doc.employee != emp.name and not is_hr_admin():
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if doc.docstatus != 1 and not is_hr_admin():
		frappe.throw(_("This payslip is not published yet."), frappe.PermissionError)

	def rows(table):
		return [
			{
				"component": r.salary_component,
				"abbr": r.get("abbr"),
				"amount": flt(r.amount),
				"outside": cint(r.do_not_include_in_total),  # shown on the slip, and not in its total
			}
			for r in doc.get(table) or []
			if flt(r.amount)
		]

	meta = frappe.get_meta(SLIP)
	info = {
		f: doc.get(f)
		for f in (
			"name",
			"employee",
			"employee_name",
			"designation",
			"department",
			"start_date",
			"end_date",
			"posting_date",
			"status",
			"currency",
			"company",
			"gross_pay",
			"total_deduction",
			"net_pay",
			"rounded_total",
			"total_working_days",
			"payment_days",
			"leave_without_pay",
			"absent_days",
			"bank_name",
			"bank_account_no",
			"salary_structure",
		)
		if meta.has_field(f) or f == "name"
	}
	return {**info, "earnings": rows("earnings"), "deductions": rows("deductions")}
