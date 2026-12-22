"""EOSB Provision Settings saved with the stand-alone eosb_provision app keep giving the same amounts:
the leave checkbox of its first versions becomes a choice of three, and the two links to the annual
leave accrual start as that app worked. HR can switch them on in the settings."""

import frappe
from frappe.utils import cint

SETTINGS = "EOSB Provision Settings"
AS_BEFORE = {"unpaid_days_method": "As in HRMS Gratuity", "use_ksa_leave": 0}


def execute():
	saved = dict(frappe.db.sql("select field, value from `tabSingles` where doctype = %s", (SETTINGS,)))
	if not saved.get("gratuity_rule"):
		return  # never set up here: the defaults of the form apply
	if saved.get("include_leave_provision") is not None and not saved.get("leave_provision_mode"):
		mode = "Calculate and post" if cint(saved["include_leave_provision"]) else "Disabled"
		frappe.db.set_single_value(SETTINGS, "leave_provision_mode", mode)
	for field, value in AS_BEFORE.items():
		if saved.get(field) is None:
			frappe.db.set_single_value(SETTINGS, field, value)
	frappe.clear_document_cache(SETTINGS, SETTINGS)
