"""End of service provision: custom fields, the KSA option on Gratuity Rule, and taking over from the
stand-alone eosb_provision app.

This module is that app moved in here, with the same DocType names, so every provision and journal
entry made with it is used as it is. Its settings screen is part of KSA HR Settings now
(``merge_old_settings``). Its module has another name, because uninstalling an app
deletes the DocTypes of its modules, and because Frappe finds the code of a DocType by its module:
``take_over_records`` moves the DocTypes and reports here on every migrate. While the old app is still
installed its Journal Entry checks keep running and ours stand still (``legacy_app_installed``).
``after_other_app_uninstall`` puts back the fields that its uninstaller removes."""

import json
from pathlib import Path

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.modules.import_file import import_file_by_path
from frappe.utils import cint

from ksa_leave_tickets import wages
from ksa_leave_tickets.ksa_end_of_service import calculation as calc

LEGACY_APP = "eosb_provision"
OLD_SETTINGS = "EOSB Provision Settings"
ACCOUNTS = "EOSB Company Account"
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
	"""Shown on KSA HR Settings while the stand-alone app is still installed."""
	if not legacy_app_installed():
		return None
	return _(
		"The separate eosb_provision app is still installed. Its screens are now part of this app and use the same data, and its settings are on this screen. After a backup, uninstall eosb_provision from the site: the provisions, settings and journal entries stay."
	)


def after_migrate():
	take_over_records()
	merge_old_settings()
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


def _saved(doctype):
	return dict(frappe.db.sql("select field, value from `tabSingles` where doctype = %s", (doctype,)))


def merge_old_settings():
	"""Moves EOSB Provision Settings into KSA HR Settings, with the choices that keep the same amounts.
	Runs on every migrate, because the old app may be on the site before or after this one."""
	old = _saved(OLD_SETTINGS)
	if old.get("gratuity_rule") and not _saved(calc.SETTINGS).get("gratuity_rule"):
		for field, value in converted(old).items():
			frappe.db.set_single_value(calc.SETTINGS, field, value)
		merge_month_days(cint(old.get("days_in_month")))
		frappe.db.sql(
			f"update `tab{ACCOUNTS}` set parent = %(new)s, parenttype = %(new)s where parenttype = %(old)s",
			{"new": calc.SETTINGS, "old": OLD_SETTINGS},
		)
		clear_old_settings()
	elif old.get("gratuity_rule") and cint(old.get("auto_create")):
		# filled in again on the old screen: the provision must not be created twice
		frappe.db.set_single_value(OLD_SETTINGS, "auto_create", 0)
	if not legacy_app_installed():
		if frappe.db.exists("DocType", OLD_SETTINGS):
			frappe.delete_doc("DocType", OLD_SETTINGS, force=True, ignore_permissions=True)
		clear_old_settings()
	frappe.clear_document_cache(calc.SETTINGS, calc.SETTINGS)


def clear_old_settings():
	frappe.db.delete("Singles", {"doctype": OLD_SETTINGS})
	frappe.db.delete(ACCOUNTS, {"parenttype": OLD_SETTINGS})
	frappe.clear_document_cache(OLD_SETTINGS, OLD_SETTINGS)


def converted(old):
	"""The values of the old screen as fields of the new one. What the old app did without asking (every
	unpaid day deducted, posted leave balance only) is written down as such."""
	new = {
		field: old[field]
		for field in ("gratuity_rule", "earnings_source", "slab_calculation", "relieving_date_handling", "opening_mode")
		if old.get(field)
	}
	new["submit_journal_entry"] = cint(old.get("submit_journal_entry"))
	new["book_per_employee"] = 1 if old.get("book_per_employee") is None else cint(old["book_per_employee"])
	new["use_ksa_leave"] = cint(old.get("use_ksa_leave"))
	# the first versions had one leave checkbox
	posted = calc.LEAVE_POST if cint(old.get("include_leave_provision")) else calc.LEAVE_OFF
	new["leave_provision_mode"] = old.get("leave_provision_mode") or posted
	if not cint(old.get("deduct_unpaid_days")):
		new["service_unpaid_days"] = calc.NO_DEDUCTION
	else:
		by_law = old.get("unpaid_days_method") == calc.ARTICLE_116
		new["service_unpaid_days"] = calc.ARTICLE_116 if by_law else calc.ALL_UNPAID
	every = "Every Quarter" if old.get("frequency") == "Quarterly" else "Every Month"
	new["provision_schedule"] = every if cint(old.get("auto_create")) else "By Hand"
	return new


def merge_month_days(old):
	"""Both screens had the days a month is divided by. A number HR chose wins over the default 30, and a
	difference is written in the comments of the settings, because it changes a day's wage."""
	now = wages.days_in_month()
	if not old or old == now:
		return
	used = old if now == wages.MONTH_DAYS else now
	frappe.db.set_single_value(calc.SETTINGS, "wage_days_in_month", used)
	note = _(
		"Days in a Month was {0} for the end of service provision and {1} for leave. It is one setting now: {2} is used for both. Please check it.",
		lang=frappe.db.get_single_value("System Settings", "language"),  # migrate itself runs in English
	)
	frappe.get_doc(calc.SETTINGS).add_comment("Comment", note.format(old, now, used))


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
	merge_old_settings()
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
