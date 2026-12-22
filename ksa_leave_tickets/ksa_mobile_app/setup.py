"""The mobile app (/ess): the screens it starts with, the DocTypes other apps publish in it, and taking
over from the stand-alone ess_hub app.

This module is that app moved in here, with the same DocType names (see setup/takeover.py). Its settings
screen is the Mobile App tab of KSA HR Settings now (``merge_old_settings``). While the old app is still
installed its page may be the one that answers /ess; its calls come here all the same, also from phones
that still have the old page open (``override_whitelisted_methods`` in hooks.py)."""

import json

import frappe
from frappe import _

from ksa_leave_tickets.ksa_mobile_app import layout
from ksa_leave_tickets.ksa_mobile_app.utils import (
	BUILTINS,
	DEFAULT_ACCENT,
	DEFAULT_PRIMARY,
	SETTINGS,
	save_settings,
)
from ksa_leave_tickets.setup import takeover

LEGACY_APP = "ess_hub"
OLD_SETTINGS = "ESS Hub Settings"
SCREENS = "ESS Hub Module"
MODULE = "KSA Mobile App"
PUBLISHED_KEY = "ksa_mobile_published_doctypes"  # DocTypes of other apps already put in the list once
LEGACY_PUBLISHED_KEY = "ess_hub_hook_doctypes"

# (builtin key, English label, Arabic label, pinned on Home)
BUILTIN_DEFAULTS = [
	("attendance", "Attendance", "الحضور والانصراف", 1),
	("leave", "Leaves", "الإجازات", 1),
	("payslips", "Payslips", "كشوف الرواتب", 1),
	("custody", "Custody", "العهد", 1),
	("approvals", "Approvals", "الموافقات", 0),
	("holidays", "Holidays", "الإجازات الرسمية", 0),
]

# (DocType, English label, Arabic label, icon, color, group, pinned on Home)
DOCTYPE_DEFAULTS = [
	("Expense Claim", "Expense Claims", "المصروفات", "receipt", "#14B8A6", "Finance", 1),
	("Employee Advance", "Advances", "السلف", "hand-coins", "#F59E0B", "Finance", 0),
	("Attendance Request", "Attendance Requests", "طلب تعديل حضور", "user-check", "#06B6D4", "Requests", 1),
	("Shift Request", "Shift Requests", "طلب تغيير وردية", "repeat", "#475569", "Requests", 0),
	("Travel Request", "Travel Requests", "طلبات السفر", "plane", "#3B82F6", "Requests", 0),
	(
		"Compensatory Leave Request",
		"Compensatory Leave",
		"طلب إجازة بدل",
		"calendar-plus",
		"#84CC16",
		"Requests",
		0,
	),
	("Issue", "Support Tickets", "بلاغات الدعم", "life-buoy", "#EF4444", "Other", 0),
]


def legacy_status():
	if not takeover.is_installed(LEGACY_APP):
		return None
	return _(
		"The separate ess_hub app is still installed. The mobile app is now part of this app: the same link (/ess), and its settings are in the Mobile App tab. After a backup, uninstall ess_hub from the site: the screens, form layouts and check-ins stay."
	)


def take_over():
	"""Before the defaults of KSA HR Settings are filled in, so the values of the old app win."""
	takeover.take_over_records(MODULE)
	merge_old_settings()


def after_migrate():
	repair_builtin_rows()
	# only seeds an empty registry: modules deleted on purpose are never re-added
	seed_default_modules()
	publish_hook_doctypes()


def before_uninstall():
	frappe.db.delete("DefaultValue", {"defkey": PUBLISHED_KEY, "parent": "__default"})


def after_other_app_uninstall(app_name):
	"""Hook after_app_uninstall: the old app was removed, this one continues with the same data."""
	if app_name != LEGACY_APP:
		return
	take_over()
	frappe.db.delete("DefaultValue", {"defkey": LEGACY_PUBLISHED_KEY, "parent": "__default"})
	frappe.db.commit()


def merge_old_settings():
	"""Moves ESS Hub Settings into the Mobile App tab, once: as long as this tab has no screens (they are
	put in right after). A saved value is no sign of that, because Frappe saves the defaults of every
	settings screen while an app is installed. Runs on every migrate, because the old app fills its
	empty screen with its defaults again as long as it is installed."""
	old = takeover.saved_values(OLD_SETTINGS)
	if old and not frappe.db.exists(SCREENS, {"parenttype": SETTINGS}):
		fields = {df.fieldname for df in frappe.get_meta(SETTINGS).fields}
		for field, value in old.items():
			if field in fields:
				frappe.db.set_single_value(SETTINGS, field, value)
		frappe.db.sql(
			f"update `tab{SCREENS}` set parent = %(new)s, parenttype = %(new)s where parenttype = %(old)s",
			{"new": SETTINGS, "old": OLD_SETTINGS},
		)
		frappe.db.sql(
			"""update `tabFile` set attached_to_doctype = %(new)s, attached_to_name = %(new)s
			where attached_to_doctype = %(old)s""",
			{"new": SETTINGS, "old": OLD_SETTINGS},
		)
		frappe.db.set_default(PUBLISHED_KEY, frappe.db.get_default(LEGACY_PUBLISHED_KEY) or "[]")
		replace_first_palette()
		takeover.clear_settings(OLD_SETTINGS, [SCREENS])
	move_first_form_layouts()
	if not takeover.is_installed(LEGACY_APP):
		takeover.drop_settings(OLD_SETTINGS, [SCREENS])
	frappe.clear_document_cache(SETTINGS, SETTINGS)


# ----------------------------------------------------- data of the first versions of ess_hub
PURPLES = {"#4F46E5", "#6366F1", "#8B5CF6", "#7C3AED", "#9333EA", "#A855F7", "#818CF8"}


def replace_first_palette():
	"""The first versions had a violet brand. A color the administrator chose later is not one of these."""
	if (frappe.db.get_single_value(SETTINGS, "primary_color") or "").upper() in PURPLES:
		frappe.db.set_single_value(SETTINGS, "primary_color", DEFAULT_PRIMARY)
		frappe.db.set_single_value(SETTINGS, "accent_color", DEFAULT_ACCENT)
	for row in frappe.get_all(
		SCREENS, filters={"parenttype": SETTINGS, "color": ("in", list(PURPLES))}, fields=["name", "builtin_key"]
	):
		color = BUILTINS.get(row.builtin_key, {}).get("color") or "#475569"
		frappe.db.set_value(SCREENS, row.name, "color", color)


def move_first_form_layouts():
	"""The first versions kept the form layouts in a table of the settings, as JSON."""
	if not frappe.db.table_exists("ESS Hub Form"):
		return
	for row in frappe.db.sql("select reference_doctype, layout from `tabESS Hub Form`", as_dict=True):
		if frappe.db.exists("DocType", row.reference_doctype):
			try:
				layout.save_layout(row.reference_doctype, row.layout)
			except Exception:
				frappe.log_error(title="Mobile App: could not move a form layout")
	frappe.delete_doc("DocType", "ESS Hub Form", force=True, ignore_missing=True)
	frappe.db.sql_ddl("drop table if exists `tabESS Hub Form`")


def repair_builtin_rows():
	"""Give built-in rows created with the generic defaults the look of their own screen."""
	settings = frappe.get_doc(SETTINGS)
	changed = False
	for row in settings.modules:
		spec = BUILTINS.get(row.builtin_key) if row.module_type == "Built-in" else None
		if not spec:
			continue
		if not row.icon or row.icon == "file-text":
			row.icon, changed = spec["icon"], True
		if not row.color:
			row.color, changed = spec["color"], True
		if not row.group_name or row.group_name == "Other":
			row.group_name, changed = spec["group"], True
	if changed:
		save_settings(settings, automatic=True)


def seed_default_modules(only_missing: bool = False) -> int:
	"""Fill the module registry with the recommended screens.

	``only_missing=False`` seeds only when the registry is empty (install / migrate).
	``only_missing=True`` adds every recommended module that is not listed yet.
	"""
	settings = frappe.get_doc(SETTINGS)
	if settings.modules and not only_missing:
		return 0

	existing = {(r.module_type, r.builtin_key or r.reference_doctype) for r in settings.modules}
	added = 0

	for key, label, label_ar, pin in BUILTIN_DEFAULTS:
		if ("Built-in", key) in existing:
			continue
		settings.append(
			"modules",
			{
				"module_type": "Built-in",
				"builtin_key": key,
				"label": label,
				"label_ar": label_ar,
				"icon": BUILTINS[key]["icon"],
				"color": BUILTINS[key]["color"],
				"group_name": BUILTINS[key]["group"],
				"enabled": 1,
				"show_on_home": pin,
			},
		)
		added += 1

	for doctype, label, label_ar, icon, color, group, pin in DOCTYPE_DEFAULTS:
		if ("DocType", doctype) in existing or not frappe.db.exists("DocType", doctype):
			continue
		settings.append(
			"modules",
			{
				"module_type": "DocType",
				"reference_doctype": doctype,
				"label": label,
				"label_ar": label_ar,
				"icon": icon,
				"color": color,
				"group_name": group,
				"enabled": 1,
				"show_on_home": pin,
				"list_scope": "Mine",
				"allow_create": 1,
				"allow_edit": 1,
			},
		)
		added += 1

	if added:
		save_settings(settings, automatic=True)
	return added


HOOK_FIELDS = {
	"label": "label",
	"label_ar": "label_ar",
	"icon": "icon",
	"color": "color",
	"group": "group_name",
	"pin": "show_on_home",
	"scope": "list_scope",
	"allow_create": "allow_create",
	"allow_edit": "allow_edit",
	"employee_field": "employee_field",
	"list_fields": "list_fields",
	"role": "allowed_role",
}


def publish_hook_doctypes() -> int:
	"""Publish the DocTypes other apps declare in their ``hooks.py``::

		ess_hub_doctypes = [
			"Vehicle Request",                                   # just the DocType, defaults guessed
			{"doctype": "Overtime Request", "label": "Overtime", "label_ar": "العمل الإضافي",
			 "icon": "clock", "group": "Requests", "pin": 1},
		]

	Each DocType is published once; if the administrator later removes or edits the module,
	the app does not put it back.
	"""
	try:
		specs = frappe.get_hooks("ess_hub_doctypes") or []
		if not specs:
			return 0
		from ksa_leave_tickets.ksa_mobile_app.discovery import default_row, employee_linked_doctypes

		done = set(json.loads(frappe.db.get_default(PUBLISHED_KEY) or "[]"))
		settings = frappe.get_doc(SETTINGS)
		existing = {r.reference_doctype for r in settings.modules if r.reference_doctype}
		linked = employee_linked_doctypes()
		added = 0
		for spec in specs:
			spec = {"doctype": spec} if isinstance(spec, str) else dict(spec or {})
			doctype = spec.get("doctype")
			if not doctype or doctype in done or not frappe.db.exists("DocType", doctype):
				continue
			done.add(doctype)
			if doctype in existing:
				continue
			row = default_row(doctype, doctype in linked)
			row.update({target: spec[key] for key, target in HOOK_FIELDS.items() if key in spec})
			settings.append("modules", row)
			added += 1
		if added:
			save_settings(settings, automatic=True)
		frappe.db.set_default(PUBLISHED_KEY, json.dumps(sorted(done)))
		return added
	except Exception:
		frappe.log_error(title="Mobile App: could not publish DocTypes from hooks")
		return 0
