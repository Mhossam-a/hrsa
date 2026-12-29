"""The days a passport needs after the travel, on sites that already saved KSA HR Settings (Frappe applies
field defaults only to a new document, and an empty field would save as 0: no check for the visa)."""

import frappe

from ksa_leave_tickets.residency import VISA_DAYS

SETTINGS, FIELD = "KSA HR Settings", "passport_travel_days"


def execute():
	frappe.reload_doc("ksa_leave_tickets", "doctype", "ksa_hr_settings")
	if not frappe.db.sql("select 1 from `tabSingles` where doctype = %s and field = %s", (SETTINGS, FIELD)):
		frappe.db.set_single_value(SETTINGS, FIELD, VISA_DAYS)
		frappe.clear_document_cache(SETTINGS, SETTINGS)
