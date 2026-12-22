"""Taking over from the stand-alone apps that became part of this one: eosb_provision (end of service)
and ess_hub (mobile app).

Their DocTypes keep their names here, so the data is used as it is, but in modules with other names:
uninstalling an app deletes the DocTypes of its modules, and Frappe finds the code of a DocType by its
module. ``take_over_records`` moves the DocTypes and reports to this app on every migrate, because the
old app may be synced after it."""

import json
from pathlib import Path

import frappe
from frappe.modules.import_file import import_file_by_path

APP = "ksa_leave_tickets"


def is_installed(app):
	return app in frappe.get_installed_apps()


def saved_values(doctype):
	"""What is stored for a settings screen, without defaults."""
	return dict(frappe.db.sql("select field, value from `tabSingles` where doctype = %s", (doctype,)))


def take_over_records(module):
	folder = Path(frappe.get_app_path(APP, frappe.scrub(module)))
	for doctype, kind in (("DocType", "doctype"), ("Report", "report")):
		for path in sorted((folder / kind).glob("*/*.json")):
			name = json.loads(path.read_text(encoding="utf-8"))["name"]
			if frappe.db.get_value(doctype, name, "module") != module:
				import_file_by_path(str(path), force=True)


def clear_settings(doctype, tables=()):
	"""Empty the settings screen of an old app; its DocType goes when the app is gone."""
	frappe.db.delete("Singles", {"doctype": doctype})
	for table in tables:
		frappe.db.delete(table, {"parenttype": doctype})
	frappe.clear_document_cache(doctype, doctype)


def drop_settings(doctype, tables=()):
	if frappe.db.exists("DocType", doctype):
		frappe.delete_doc("DocType", doctype, force=True, ignore_permissions=True)
	clear_settings(doctype, tables)


@frappe.whitelist()
def legacy_status():
	"""Shown on KSA HR Settings while one of the stand-alone apps is still installed."""
	from ksa_leave_tickets.ksa_end_of_service import setup as eosb
	from ksa_leave_tickets.ksa_mobile_app import setup as mobile

	return [message for message in (eosb.legacy_status(), mobile.legacy_status()) if message]
