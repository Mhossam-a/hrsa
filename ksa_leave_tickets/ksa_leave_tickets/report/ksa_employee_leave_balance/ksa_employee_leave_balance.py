"""One row per employee: the annual leave balance today, what the Saudi accrual added this year,
the unpaid days, and the residence expiry (expatriates) so HR can act before it runs out."""

import frappe
from frappe import _
from frappe.utils import flt, getdate, today

from ksa_leave_tickets.accrual import calc
from ksa_leave_tickets.reporting import card

LOG = "KSA Leave Accrual Log"
SAUDI_COUNTRY = "Saudi Arabia"
SOON_DAYS = 60


def execute(filters=None):
	filters = frappe._dict(filters or {})
	filters.as_on = getdate(filters.as_on or today())
	rows = get_data(filters)
	return get_columns(), rows, None, None, get_summary(rows)


def get_columns():
	return [
		{"fieldname": "employee", "label": _("Employee"), "fieldtype": "Link", "options": "Employee", "width": 120},
		{"fieldname": "employee_name", "label": _("Employee Name"), "fieldtype": "Data", "width": 170},
		{"fieldname": "nationality", "label": _("Nationality"), "fieldtype": "Link", "options": "Country", "width": 130, "disable_total": 1},
		{"fieldname": "date_of_joining", "label": _("Date of Joining"), "fieldtype": "Date", "width": 105, "disable_total": 1},
		{"fieldname": "service_years", "label": _("Years of Service"), "fieldtype": "Int", "width": 100, "disable_total": 1},
		{"fieldname": "balance", "label": _("Annual Leave Balance (Days)"), "fieldtype": "Float", "precision": 2, "width": 150},
		{"fieldname": "accrued_ytd", "label": _("Accrued This Year (Days)"), "fieldtype": "Float", "precision": 2, "width": 150},
		{"fieldname": "unpaid_ytd", "label": _("Unpaid Days This Year"), "fieldtype": "Float", "precision": 2, "width": 140},
		{"fieldname": "last_month", "label": _("Last Accrued Month"), "fieldtype": "Data", "width": 120, "disable_total": 1},
		{"fieldname": "residence_expiry", "label": _("Residence Expiry"), "fieldtype": "Date", "width": 110, "disable_total": 1},
		{"fieldname": "residence_status", "label": _("Residence"), "fieldtype": "Data", "width": 150, "disable_total": 1},
	]


def get_data(filters):
	from ksa_leave_tickets.accrual.engine import get_settings

	as_on = filters.as_on
	year_start = getdate(f"{as_on.year}-01-01")
	leave_type = get_settings().annual_leave_type
	emp_filters = {"status": "Active"}
	if filters.company:
		emp_filters["company"] = filters.company
	if filters.employee:
		emp_filters["name"] = filters.employee

	employees = frappe.get_all(
		"Employee",
		filters=emp_filters,
		fields=[
			"name",
			"employee_name",
			"date_of_joining",
			"ksa_nationality",
			"ksa_residence_expiry",
			"ksa_service_start_date",
		],
		order_by="employee_name",
	)
	posted = _posted_totals(year_start, as_on)
	rows = []
	for emp in employees:
		totals = posted.get(emp.name, {})
		rows.append(
			{
				"employee": emp.name,
				"employee_name": emp.employee_name,
				"nationality": emp.ksa_nationality or "",
				"date_of_joining": emp.date_of_joining,
				"service_years": calc.completed_years(
					getdate(emp.ksa_service_start_date or emp.date_of_joining), as_on
				),
				"balance": flt(_balance(emp.name, leave_type, as_on), 2),
				"accrued_ytd": flt(totals.get("accrued"), 2),
				"unpaid_ytd": flt(totals.get("unpaid"), 2),
				"last_month": totals.get("last_month") or "",
				"residence_expiry": emp.ksa_residence_expiry,
				"residence_status": _residence_status(emp, as_on),
			}
		)
	return rows


def _balance(employee, leave_type, as_on):
	if not leave_type:
		return 0
	from hrms.hr.doctype.leave_application.leave_application import get_leave_balance_on

	return get_leave_balance_on(employee, leave_type, as_on, for_consumption=False) or 0


def _posted_totals(start, end):
	"""Per employee: days the accrual posted and unpaid days in [start, end], posted rows only."""
	result = {}
	for row in frappe.get_all(
		LOG,
		filters={"status": "Posted", "period_start": ["between", [start, end]]},
		fields=["employee", "accrued_days", "unpaid_days", "period_start"],
	):
		t = result.setdefault(row.employee, {"accrued": 0.0, "unpaid": 0.0, "last_month": None})
		t["accrued"] += flt(row.accrued_days)
		t["unpaid"] += flt(row.unpaid_days)
		month = getdate(row.period_start).strftime("%Y-%m")
		if not t["last_month"] or month > t["last_month"]:
			t["last_month"] = month
	return result


def _residence_status(emp, as_on):
	if emp.ksa_nationality == SAUDI_COUNTRY:
		return _("Not needed (Saudi)")
	if not emp.ksa_residence_expiry:
		return _("Not entered")
	left = (getdate(emp.ksa_residence_expiry) - as_on).days
	if left < 0:
		return _("Expired {0} days ago").format(-left)
	if left <= SOON_DAYS:
		return _("Expires in {0} days").format(left)
	return _("Valid")


def get_summary(rows):
	expired = sum(1 for r in rows if r["residence_status"].startswith(_("Expired")))
	soon = sum(1 for r in rows if r["residence_status"].startswith(_("Expires")))
	balance = sum(r["balance"] or 0 for r in rows)
	unpaid = sum(r["unpaid_ytd"] or 0 for r in rows)
	return [
		card(_("Employees"), len(rows), "Int"),
		card(_("Annual Leave Balance (Days)"), balance, indicator="Blue"),
		card(_("Unpaid Days This Year"), unpaid, indicator="Orange" if unpaid else "Green"),
		card(_("Residence Expiring Soon"), soon, "Int", indicator="Orange" if soon else "Green"),
		card(_("Residence Expired"), expired, "Int", indicator="Red" if expired else "Green"),
	]
