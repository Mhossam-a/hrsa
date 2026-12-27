"""The rates GOSI publishes, put in the settings once, and the checks of the settings screen."""

import frappe
from frappe import _
from frappe.utils import flt, getdate

from ksa_leave_tickets.insurance import AUTOMATIC, DEFAULT_RATES

SETTINGS = "KSA HR Settings"
COMPONENT, ABBR = "GOSI Employee Share", "GOSIE"


def rate_rows():
	keys = ("nationality_group", "from_date", "employee_rate", "employer_rate", "min_wage", "max_wage")
	return [dict(zip(keys, row, strict=True)) for row in DEFAULT_RATES]


def after_migrate():
	if frappe.db.count("KSA GOSI Rate", {"parent": SETTINGS}):
		return
	doc = frappe.get_doc(SETTINGS)
	for values in rate_rows():
		doc.append("gosi_rates", values).db_insert()
	frappe.clear_document_cache(SETTINGS, SETTINGS)


@frappe.whitelist()
def default_rates():
	frappe.has_permission(SETTINGS, "read", throw=True)
	return rate_rows()


@frappe.whitelist()
def create_component():
	"""One click for a company that has no GOSI component yet. HR adds the account on it."""
	frappe.has_permission("Salary Component", "create", throw=True)
	if not frappe.db.exists("Salary Component", COMPONENT):
		frappe.get_doc(
			{
				"doctype": "Salary Component",
				"salary_component": COMPONENT,
				"salary_component_abbr": ABBR,
				"type": "Deduction",
				"depends_on_payment_days": 0,
				"is_tax_applicable": 0,
				"description": "Employee share of the social insurance (GOSI), added by KSA HR.",
			}
		).insert()
	return COMPONENT


def validate(settings):
	seen = set()
	for row in settings.gosi_rates or []:
		key = (row.nationality_group, getdate(row.from_date))
		if key in seen:
			frappe.throw(_("Rates, row {0}: this group already has a row from the same date").format(row.idx))
		seen.add(key)
		if not (0 <= flt(row.employee_rate) <= 100 and 0 <= flt(row.employer_rate) <= 100):
			frappe.throw(_("Rates, row {0}: a rate must be between 0 and 100").format(row.idx))
		if flt(row.max_wage) and flt(row.max_wage) < flt(row.min_wage):
			frappe.throw(_("Rates, row {0}: the highest wage is below the lowest").format(row.idx))
	for row in settings.gosi_components or []:
		if frappe.db.get_value("Salary Component", row.salary_component, "type") != "Earning":
			frappe.throw(_("{0} must be an Earning component").format(frappe.bold(row.salary_component)))
	component = settings.gosi_component
	about = component and frappe.db.get_value("Salary Component", component, ["type", "do_not_include_in_total"], as_dict=True)
	if about and about.type != "Deduction":
		frappe.throw(_("{0} must be a Deduction component").format(frappe.bold(component)))
	if about and about.do_not_include_in_total:
		frappe.throw(
			_("{0} is outside the total of the salary slip, so it takes nothing from the employee. Choose the component of the employee share here, not the one that shows the company share.").format(frappe.bold(component))
		)
	if settings.gosi_deduct == AUTOMATIC:
		if not component:
			frappe.throw(_("Choose the salary component of the employee share, so it can be added to the salary slip."))
		if not settings.gosi_components:
			frappe.throw(_("Choose the basic and housing components before adding the share to the salary slip."))
