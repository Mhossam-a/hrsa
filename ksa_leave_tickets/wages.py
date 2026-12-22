"""Monthly wage of an employee on a date, for the leave liability, the salary paid early and the
end-of-service payout.

Where it comes from and the days a month is divided by (30, the Labor Law's usual month) are set in
KSA Leave Settings, tab Salary."""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate

from ksa_leave_tickets.ksa_law import MONTH_DAYS

ASSIGNMENT = "Salary Structure Assignment Base"
SLIP = "Last Salary Slip Gross"
COMPONENTS = "Gratuity Rule Components"
MANUAL = "Manual"
SETTINGS = "KSA Leave Settings"


def days_in_month():
	return cint(frappe.db.get_single_value(SETTINGS, "wage_days_in_month")) or MONTH_DAYS


def default_basis():
	"""The basis from the settings, for places where nobody types the wage."""
	basis = frappe.db.get_single_value(SETTINGS, "settlement_wage_basis") or ASSIGNMENT
	return ASSIGNMENT if basis == MANUAL else basis


def monthly_wage(employee, on, basis=ASSIGNMENT):
	"""(amount, currency, source text). ``basis`` is ASSIGNMENT, SLIP or COMPONENTS."""
	if basis == COMPONENTS:
		return components_wage(employee, on)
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


def components_wage(employee, on):
	"""The end-of-service wage: the earnings listed in the Gratuity Rule (basic, housing, ...), read
	the same way as the EOSB provision, so leave and end of service are paid on one wage."""
	from ksa_leave_tickets.ksa_end_of_service import calculation as eosb

	settings = frappe.get_single("EOSB Provision Settings")
	if not settings.gratuity_rule:
		return 0, None, _("No Gratuity Rule in EOSB Provision Settings")
	company = frappe.db.get_value("Employee", employee, "company")
	components = frappe.get_all(
		"Gratuity Applicable Component", filters={"parent": settings.gratuity_rule}, pluck="salary_component"
	)
	on = getdate(on)
	found, errors = eosb.get_earnings([employee], {employee: on}, components, company, on, settings.earnings_source)
	wage = found.get(employee)
	if not wage:
		return 0, None, errors.get(employee) or _("No salary found")
	currency = frappe.get_cached_value("Company", company, "default_currency")
	return flt(sum(wage["components"].values()), 2), currency, _("{0}: {1}").format(
		wage["ref"], ", ".join(f"{c} {a:,.2f}" for c, a in wage["components"].items())
	)
