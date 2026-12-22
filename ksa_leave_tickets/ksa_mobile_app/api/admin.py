"""Control center API - what appears in the app, branding and check-in rules.

Restricted to System Manager / HR Manager. Writes go through the normal
``KSA HR Settings`` document (Mobile App tab), so validation, permissions and version history apply.
"""

import frappe
from frappe import _
from frappe.utils import cint

from ksa_leave_tickets.ksa_mobile_app import discovery, layout
from ksa_leave_tickets.ksa_mobile_app.api import engine
from ksa_leave_tickets.ksa_mobile_app.setup import seed_default_modules
from ksa_leave_tickets.ksa_mobile_app.utils import (
	APPROVAL_DOCTYPES,
	BUILTINS,
	SETTINGS,
	doctype_exists,
	only_hr_admin,
	save_settings,
	translate,
)

SETTING_FIELDS = {
	"app_title": str,
	"app_title_ar": str,
	"primary_color": str,
	"accent_color": str,
	"tile_style": str,
	"default_theme": str,
	"default_language": str,
	"home_show_checkin": int,
	"home_show_stats": int,
	"home_show_quick_access": int,
	"home_show_events": int,
	"home_show_recent": int,
	"enable_checkin": int,
	"require_location": int,
	"enable_geofence": int,
	"allow_outside_geofence": int,
	"office_latitude": float,
	"office_longitude": float,
	"geofence_radius": int,
	"min_gap_seconds": int,
	"stale_in_hours": int,
	"show_colleague_events": int,
	"custody_ignore_permissions": int,
	"mask_amounts_by_default": int,
	"auto_add_new_doctypes": int,
}

ROW_FIELDS = (
	"enabled",
	"module_type",
	"builtin_key",
	"reference_doctype",
	"label",
	"label_ar",
	"icon",
	"color",
	"group_name",
	"show_on_home",
	"allowed_role",
	"list_scope",
	"employee_field",
	"list_fields",
	"allow_create",
	"allow_edit",
)


def _serialize(doc) -> dict:
	data = {f: doc.get(f) for f in SETTING_FIELDS}
	data["logo"] = doc.logo
	data["modules"] = [
		{"name": r.name, **{f: r.get(f) for f in ROW_FIELDS}, "auto_added": cint(r.auto_added)}
		for r in doc.modules
	]
	data["forms"] = [
		{"reference_doctype": name, "layout": layout.form_layout(name)}
		for name in frappe.get_all(layout.LAYOUT_DOCTYPE, pluck="reference_doctype", order_by="reference_doctype")
		if frappe.db.exists("DocType", name)
	]
	return data


def _form_targets(doc) -> list[dict]:
	"""DocTypes whose detail screen the admin can customise: everything the app renders."""
	seen: dict[str, dict] = {}

	def add(doctype, label="", label_ar="", icon=None, color=None):
		seen.setdefault(doctype, {"doctype": doctype, "label": label or doctype, "label_ar": label_ar or "", "icon": icon, "color": color})

	for r in doc.modules:
		if r.module_type == "DocType" and r.reference_doctype:
			add(r.reference_doctype, r.label, r.label_ar, r.icon, r.color)
		elif r.module_type == "Built-in":
			spec = BUILTINS.get(r.builtin_key) or {}
			for dt in spec.get("derived", {}):
				add(dt, icon=spec.get("icon"), color=spec.get("color"))
	for dt in APPROVAL_DOCTYPES:
		add(dt, icon="stamp", color="#EF4444")
	return [t for t in seen.values() if doctype_exists(t["doctype"])]


@frappe.whitelist()
def get_config():
	only_hr_admin()
	doc = frappe.get_doc(SETTINGS)
	return {
		"settings": _serialize(doc),
		"builtins": sorted(BUILTINS),
		"new_doctypes": len(discovery.candidates(limit=200)),
		"form_targets": _form_targets(doc),
	}


@frappe.whitelist(methods=["POST"])
def save_config(settings=None, modules=None, forms=None):
	"""``settings``: partial dict of SETTING_FIELDS. ``modules``: the complete ordered list of rows.
	``forms``: the edited ``{reference_doctype, layout}`` form customisations."""
	only_hr_admin()
	doc = frappe.get_doc(SETTINGS)

	values = frappe.parse_json(settings) if settings else {}
	for key, cast in SETTING_FIELDS.items():
		if key in values:
			v = values[key]
			doc.set(key, cast(v) if v not in (None, "") else (0 if cast in (int, float) else ""))

	if modules is not None:
		rows = frappe.parse_json(modules) or []
		by_name = {r.name: r for r in doc.modules}
		ordered = []
		for item in rows:
			row = by_name.get(item.get("name"))
			if row is None:
				row = frappe.new_doc("ESS Hub Module", parent_doc=doc, parentfield="modules")
			for f in ROW_FIELDS:
				if f in item:
					row.set(f, item[f])
			ordered.append(row)
		doc.set("modules", [])
		for position, row in enumerate(ordered, 1):
			row.idx = position  # the order the admin arranged must survive a reload
			doc.append("modules", row)

	save_settings(doc)

	# only the layouts that were edited are sent; an untouched (default) layout removes its document
	for item in (frappe.parse_json(forms) or []) if forms is not None else []:
		dt = item.get("reference_doctype")
		if dt and frappe.db.exists("DocType", dt):
			layout.save_layout(dt, item.get("layout"))

	return _serialize(frappe.get_doc(SETTINGS))


@frappe.whitelist()
def form_fields(doctype):
	"""Every field of a DocType with the app's current defaults, for the Forms editor."""
	only_hr_admin()
	if not frappe.db.exists("DocType", doctype):
		frappe.throw(_("DocType {0} does not exist").format(doctype))
	m = frappe.get_meta(doctype)
	out, section = [], None
	for df in m.fields:
		if df.fieldtype in ("Section Break", "Tab Break"):
			section = df.label or None
			continue
		if df.fieldtype in ("Column Break", "HTML", "Button", "Heading", "Image", "Fold") or cint(df.hidden):
			continue
		out.append(
			{
				"fieldname": df.fieldname,
				"label": df.label or df.fieldname,
				"label_ar": translate(df.label, "ar") if df.label else "",
				"fieldtype": df.fieldtype,
				"section": section,
				"reqd": cint(df.reqd),
				"read_only": cint(df.read_only),
				"technical": layout.is_technical(df, m),
				"locked": layout.must_stay(df),
				"in_list_view": cint(df.in_list_view),
			}
		)
	current = layout.form_layout(doctype)
	return {
		"doctype": doctype,
		"fields": out,
		"layout": current,
		"auto_summary": layout.summary_for(m, {**current, "summary": []}, engine.summary_exclude(doctype, m, None)),
	}


@frappe.whitelist()
def discover(txt=None):
	only_hr_admin()
	return discovery.candidates(txt=txt)


@frappe.whitelist(methods=["POST"])
def add_doctypes(doctypes):
	only_hr_admin()
	names = frappe.parse_json(doctypes) if isinstance(doctypes, str) else doctypes
	return {"added": discovery.add_doctypes(names or [])}


@frappe.whitelist(methods=["POST"])
def restore_defaults():
	only_hr_admin()
	return {"added": seed_default_modules(only_missing=True)}
