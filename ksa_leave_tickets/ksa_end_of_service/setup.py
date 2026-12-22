"""End of service provision: custom fields, the KSA option on Gratuity Rule, and taking over from the
stand-alone eosb_provision app.

This module is that app moved in here, with the same DocType names, so every provision, setting and
journal entry made with it is used as it is. Its module has another name, because uninstalling an app
deletes the DocTypes of its modules, and because Frappe finds the code of a DocType by its module:
``take_over_records`` moves the DocTypes and reports here on every migrate. While the old app is still
installed its hooks keep running and ours stand still (``legacy_app_installed``).
``after_other_app_uninstall`` puts back the fields that its uninstaller removes."""

import json
from pathlib import Path

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.modules.import_file import import_file_by_path

LEGACY_APP = "eosb_provision"
APP = "ksa_leave_tickets"
MODULE = "KSA End of Service"
KSA_RULES_KEY = "ksa_gratuity_rules_with_ksa_method"
LEGACY_EXPENSE = "custom_gratuity_expense_account"
APP_CUSTOM_FIELDS = {
	"Salary Component": ["eosb_accounts_section", "eosb_accounts"],
	"Journal Entry": ["eosb_provision"],
}
LEGACY_PROVISION = "custom_gratuity_payable_account"
RULE_METHOD_FIELD = "work_experience_calculation_function"
KSA_OPTION = "KSA Labor Law"


def legacy_app_installed():
	return LEGACY_APP in frappe.get_installed_apps()


@frappe.whitelist()
def legacy_status():
	"""Shown on EOSB Provision Settings while the stand-alone app is still installed."""
	if not legacy_app_installed():
		return None
	return _(
		"The separate eosb_provision app is still installed. Its screens are now part of this app and use the same data. After a backup, uninstall eosb_provision from the site: the provisions, settings and journal entries stay."
	)


def after_migrate():
	take_over_records()
	make_custom_fields()
	add_ksa_work_experience_option()
	migrate_legacy_component_accounts()
	remember_ksa_rules()


def take_over_records():
	"""The module's DocTypes and reports belong to this app, also when the old app was synced after it."""
	folder = Path(frappe.get_app_path(APP, frappe.scrub(MODULE)))
	for doctype, kind in (("DocType", "doctype"), ("Report", "report")):
		for path in sorted((folder / kind).glob("*/*.json")):
			name = json.loads(path.read_text(encoding="utf-8"))["name"]
			if frappe.db.get_value(doctype, name, "module") != MODULE:
				import_file_by_path(str(path), force=True)


def remember_ksa_rules(doc=None, method=None):
	"""The old app's uninstaller switches these rules to another method, which changes the amounts.
	Runs on migrate and whenever a Gratuity Rule is saved, only while the old app is installed."""
	if not legacy_app_installed():
		return
	if not frappe.get_meta("Gratuity Rule").has_field(RULE_METHOD_FIELD):
		return
	rules = frappe.get_all("Gratuity Rule", filters={RULE_METHOD_FIELD: KSA_OPTION}, pluck="name")
	frappe.db.set_default(KSA_RULES_KEY, json.dumps(rules))


def after_other_app_uninstall(app_name):
	"""Hook after_app_uninstall: the old app was removed, this one continues with the same data."""
	if app_name != LEGACY_APP:
		return
	rules = json.loads(frappe.db.get_default(KSA_RULES_KEY) or "[]")
	take_over_records()
	make_custom_fields()
	add_ksa_work_experience_option()
	for rule in rules:
		if frappe.db.exists("Gratuity Rule", rule):
			frappe.db.set_value("Gratuity Rule", rule, RULE_METHOD_FIELD, KSA_OPTION)
	frappe.db.commit()


def make_custom_fields():
	create_custom_fields(
		{
			"Salary Component": [
				{
					"fieldname": "eosb_accounts_section",
					"fieldtype": "Section Break",
					"label": "EOSB Provision Accounts",
					"insert_after": "accounts",
				},
				{
					"fieldname": "eosb_accounts",
					"fieldtype": "Table",
					"label": "EOSB Provision Accounts",
					"options": "EOSB Component Account",
					"insert_after": "eosb_accounts_section",
					"description": "Expense account and provision account per company for this component",
				},
			],
			"Journal Entry": [
				{
					"fieldname": "eosb_provision",
					"fieldtype": "Link",
					"label": "EOSB Provision",
					"options": "EOSB Provision",
					"insert_after": "voucher_type",
					"read_only": 1,
					"no_copy": 1,
					"print_hide": 1,
				},
			],
		},
		update=True,
	)


def add_ksa_work_experience_option():
	"""يضيف "KSA Labor Law" لقايمة Work Experience Calculation Function في الـ Gratuity Rule
	(الحسبة بتاعتها موجودة في calculation.get_service). بيتعمل Property Setter، وبيتكرر عادي مع كل migrate."""
	field = frappe.get_meta("Gratuity Rule").get_field(RULE_METHOD_FIELD)
	if not field:
		return
	options = [o for o in (field.options or "").split("\n") if o]
	if KSA_OPTION in options:
		return
	frappe.make_property_setter(
		{
			"doctype": "Gratuity Rule",
			"fieldname": RULE_METHOD_FIELD,
			"property": "options",
			"value": "\n".join(options + [KSA_OPTION]),
			"property_type": "Text",
		},
		validate_fields_for_doctype=False,
	)
	frappe.clear_cache(doctype="Gratuity Rule")


def migrate_legacy_component_accounts():
	"""ينقل الحقلين القديمين custom_gratuity_expense_account / custom_gratuity_payable_account
	(لو موجودين في الـ Salary Component) لجدول EOSB Provision Accounts، بشركة الحساب.
	مابيكررش صف موجود لنفس الشركة."""
	meta = frappe.get_meta("Salary Component")
	if not (meta.has_field(LEGACY_EXPENSE) and meta.has_field(LEGACY_PROVISION)):
		return

	rows = frappe.get_all(
		"Salary Component",
		filters={LEGACY_EXPENSE: ("is", "set"), LEGACY_PROVISION: ("is", "set")},
		fields=["name", LEGACY_EXPENSE, LEGACY_PROVISION],
	)
	moved = 0
	for r in rows:
		exp, prov = r.get(LEGACY_EXPENSE), r.get(LEGACY_PROVISION)
		company = frappe.db.get_value("Account", exp, "company")
		if not company or frappe.db.get_value("Account", prov, "company") != company:
			continue
		if frappe.db.exists(
			"EOSB Component Account", {"parent": r.name, "parenttype": "Salary Component", "company": company}
		):
			continue
		doc = frappe.get_doc("Salary Component", r.name)
		doc.append("eosb_accounts", {"company": company, "expense_account": exp, "provision_account": prov})
		doc.flags.ignore_validate = True
		doc.flags.ignore_permissions = True
		doc.save()
		moved += 1
	if moved:
		print(f"EOSB Provision: moved legacy accounts of {moved} Salary Component(s) to EOSB Provision Accounts")


def before_uninstall():
	"""يمسح الحقول اللي الـ App ضافها على Salary Component و Journal Entry،
	عشان الشاشات دي ماتبوظش بعد إزالة الـ App."""
	for dt, fields in APP_CUSTOM_FIELDS.items():
		for fieldname in fields:
			name = frappe.db.get_value("Custom Field", {"dt": dt, "fieldname": fieldname})
			if name:
				frappe.delete_doc("Custom Field", name, ignore_permissions=True, force=True)
	frappe.clear_cache(doctype="Salary Component")
	frappe.clear_cache(doctype="Journal Entry")

	# نشيل "KSA Labor Law" من قايمة الـ Gratuity Rule، والـ Rules اللي مختارينها ترجع للافتراضي
	setter = frappe.db.get_value(
		"Property Setter",
		{"doc_type": "Gratuity Rule", "field_name": RULE_METHOD_FIELD, "property": "options"},
	)
	if setter:
		options = (frappe.db.get_value("Property Setter", setter, "value") or "").split("\n")
		if KSA_OPTION in options:
			frappe.db.set_value(
				"Gratuity Rule", {RULE_METHOD_FIELD: KSA_OPTION}, RULE_METHOD_FIELD, "Round off Work Experience"
			)
			remaining = [o for o in options if o and o != KSA_OPTION]
			frappe.db.set_value("Property Setter", setter, "value", "\n".join(remaining))
			frappe.clear_cache(doctype="Gratuity Rule")
