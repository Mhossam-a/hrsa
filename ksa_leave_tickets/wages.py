"""Monthly wage of an employee on a date, for the leave liability and the end-of-service payout.

Daily wage = monthly wage / 30 (the Labor Law's usual month), unless a report filter says otherwise."""

import frappe
from frappe import _
from frappe.utils import flt

ASSIGNMENT = "Salary Structure Assignment Base"
SLIP = "Last Salary Slip Gross"
MANUAL = "Manual"
DAYS_IN_MONTH = 30


def monthly_wage(employee, on, basis=ASSIGNMENT):
	"""(amount, currency, source text). ``basis`` is ASSIGNMENT or SLIP."""
	if basis == SLIP:
		slip = frappe.get_all(
			"Salary Slip",
			filters={"employee": employee, "docstatus": 1, "start_date": ("<=", on)},
			fields=["name", "gross_pay", "currency"],
			order_by="start_date desc",
			limit=1,
		)
		if slip:
			return flt(slip[0].gross_pay), slip[0].currency, _("Salary Slip {0}").format(slip[0].name)
		return 0, None, _("No submitted Salary Slip")
	ssa = frappe.get_all(
		"Salary Structure Assignment",
		filters={"employee": employee, "docstatus": 1, "from_date": ("<=", on)},
		fields=["name", "base", "currency"],
		order_by="from_date desc",
		limit=1,
	)
	if ssa:
		return flt(ssa[0].base), ssa[0].currency, _("Assignment {0}").format(ssa[0].name)
	return 0, None, _("No Salary Structure Assignment")
