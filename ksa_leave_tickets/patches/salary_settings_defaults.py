"""Defaults for the settings added with the Salary tab, on sites that already saved KSA Leave Settings
(Frappe applies field defaults only to a new document)."""

import frappe

SETTINGS = "KSA Leave Settings"
DEFAULTS = {"wage_days_in_month": 30, "advance_on_approval": "By Hand", "advance_min_leave_days": 0, "payday": 0}


def execute():
	frappe.reload_doc("ksa_leave_tickets", "doctype", "ksa_leave_settings")
	for field, value in DEFAULTS.items():
		if frappe.db.sql("select 1 from `tabSingles` where doctype = %s and field = %s", (SETTINGS, field)):
			continue
		frappe.db.set_single_value(SETTINGS, field, value)
	frappe.clear_document_cache(SETTINGS, SETTINGS)
