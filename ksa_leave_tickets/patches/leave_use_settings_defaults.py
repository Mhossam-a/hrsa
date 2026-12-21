"""Frappe doesn't apply field defaults to an existing Single document, so the settings added
with the minimum service, Article 116 and settlement options would stay empty on sites that
already saved KSA Leave Settings. An empty Article 116 field would save as 0 (no free days)."""

import frappe

SETTINGS = "KSA Leave Settings"
DEFAULTS = {
	"min_service_months": 0,
	"article_116_days": 20,
	"settlement_wage_basis": "Salary Structure Assignment Base",
}


def execute():
	frappe.reload_doc("ksa_leave_tickets", "doctype", "ksa_leave_settings")
	for field, value in DEFAULTS.items():
		if frappe.db.sql("select 1 from `tabSingles` where doctype = %s and field = %s", (SETTINGS, field)):
			continue
		frappe.db.set_single_value(SETTINGS, field, value)
	frappe.clear_document_cache(SETTINGS, SETTINGS)
