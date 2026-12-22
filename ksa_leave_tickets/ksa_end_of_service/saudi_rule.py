"""The Saudi end-of-service award (Labor Law Article 84) as a standard HRMS Gratuity Rule."""

import frappe
from frappe import _

from ksa_leave_tickets.ksa_end_of_service.setup import KSA_OPTION

SLABS = (
	# from year, to year (0 = no limit), months of wage per year
	(0, 5, 0.5),
	(5, 0, 1),
)


@frappe.whitelist()
def create_saudi_rule(components, rule_name="KSA Labor Law - Article 84"):
	"""Half a month's wage for each of the first five years, one month for each year after them,
	counted on 30-day months with parts of a year in proportion."""
	frappe.has_permission("Gratuity Rule", "create", throw=True)
	components = [c for c in frappe.parse_json(components) or [] if c]
	if not components:
		frappe.throw(_("Choose at least one salary component"))
	if frappe.db.exists("Gratuity Rule", rule_name):
		frappe.throw(_("Gratuity Rule {0} already exists").format(frappe.bold(rule_name)))
	doc = frappe.get_doc(
		{
			"doctype": "Gratuity Rule",
			"__newname": rule_name,
			"name": rule_name,
			"calculate_gratuity_amount_based_on": "Sum of all previous slabs",
			"work_experience_calculation_function": KSA_OPTION,
			"total_working_days_per_year": 360,
			"minimum_year_for_gratuity": 0,
			"applicable_earnings_component": [{"salary_component": c} for c in dict.fromkeys(components)],
			"gratuity_rule_slabs": [
				{"from_year": start, "to_year": end, "fraction_of_applicable_earnings": months} for start, end, months in SLABS
			],
		}
	)
	doc.insert()
	return doc.name
