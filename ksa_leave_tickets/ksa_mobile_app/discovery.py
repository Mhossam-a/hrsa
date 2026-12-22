"""Publishing new DocTypes in the app.

Two ways a DocType reaches the mobile app without touching any code:

1. *Auto-add* - when ``Auto-add New DocTypes`` is on, every DocType created from the
   UI is appended to the module registry automatically (``on_doctype_created``).
2. *Discover* - the control center / Desk button lists every suitable DocType that is
   not published yet (``candidates``) so the admin can add them in one tap.
"""

import frappe
from frappe.utils import cint

from ksa_leave_tickets.ksa_mobile_app.utils import SETTINGS, save_settings

EXCLUDED_MODULES = {
	"Core",
	"Desk",
	"Email",
	"Website",
	"Integrations",
	"Printing",
	"Custom",
	"Workflow",
	"Social",
	"Geo",
	"Automation",
	"KSA Mobile App",
}

PALETTE = [
	"#0284C7",
	"#0891B2",
	"#0F766E",
	"#059669",
	"#B45309",
	"#EA580C",
	"#DC2626",
	"#E11D48",
	"#475569",
	"#2563EB",
]

ICON_HINTS = [
	(("advance", "petty", "cash", "loan"), "hand-coins"),
	(("leave", "vacation", "holiday"), "tree-palm"),
	(("travel", "trip", "mission"), "plane"),
	(("expense", "claim", "receipt", "reimburse"), "receipt"),
	(("ticket", "issue", "support", "complaint", "grievance"), "life-buoy"),
	(("asset", "custody", "equipment", "device"), "package"),
	(("training", "course", "learning"), "graduation-cap"),
	(("feedback", "survey", "suggestion"), "message-square"),
	(("purchase", "material", "order"), "shopping-cart"),
	(("overtime", "shift", "schedule"), "clock"),
	(("request",), "file-input"),
]


def guess_icon(name: str) -> str:
	low = name.lower()
	for words, icon in ICON_HINTS:
		if any(w in low for w in words):
			return icon
	return "file-text"


def pick_color(name: str) -> str:
	return PALETTE[sum(ord(c) for c in name) % len(PALETTE)]


def default_row(doctype: str, has_employee: bool, auto_added: bool = False) -> dict:
	return {
		"module_type": "DocType",
		"reference_doctype": doctype,
		"label": doctype,
		"icon": guess_icon(doctype),
		"color": pick_color(doctype),
		"group_name": "Requests" if has_employee else "Other",
		"enabled": 1,
		"show_on_home": 0,
		"list_scope": "Mine",
		"allow_create": 1,
		"allow_edit": 1,
		"auto_added": 1 if auto_added else 0,
	}


def employee_linked_doctypes() -> set[str]:
	parents = set(frappe.get_all("DocField", filters={"fieldtype": "Link", "options": "Employee"}, pluck="parent"))
	parents |= set(frappe.get_all("Custom Field", filters={"fieldtype": "Link", "options": "Employee"}, pluck="dt"))
	return parents


def candidates(txt: str | None = None, limit: int = 60) -> list[dict]:
	"""DocTypes that could be published and are not yet in the registry."""
	settings = frappe.get_doc(SETTINGS)
	existing = {r.reference_doctype for r in settings.modules if r.reference_doctype}
	emp_linked = employee_linked_doctypes()

	filters = {"istable": 0, "issingle": 0}
	if txt:
		filters["name"] = ["like", f"%{txt}%"]
	rows = frappe.get_all(
		"DocType", filters=filters, fields=["name", "module", "custom"], limit_page_length=2000
	)

	out = []
	for r in rows:
		if r.name in existing or r.module in EXCLUDED_MODULES:
			continue
		has_employee = r.name in emp_linked
		if not txt and not (has_employee or cint(r.custom)):
			continue
		if not frappe.has_permission(r.name, "read"):
			continue
		out.append(
			{
				"name": r.name,
				"module": r.module,
				"custom": cint(r.custom),
				"has_employee": has_employee,
				"icon": guess_icon(r.name),
			}
		)

	out.sort(key=lambda d: (not d["has_employee"], not d["custom"], d["name"]))
	return out[:limit]


def add_doctypes(doctypes: list[str], auto_added: bool = False) -> int:
	settings = frappe.get_doc(SETTINGS)
	existing = {r.reference_doctype for r in settings.modules if r.reference_doctype}
	emp_linked = employee_linked_doctypes()
	added = 0
	for dt in doctypes:
		if dt in existing or not frappe.db.exists("DocType", dt):
			continue
		settings.append("modules", default_row(dt, dt in emp_linked, auto_added))
		added += 1
	if added:
		save_settings(settings, automatic=True)
	return added


# ---------------------------------------------------------------------- hooks
def on_doctype_created(doc, method=None):
	flags = frappe.flags
	if flags.in_install or flags.in_migrate or flags.in_import or flags.in_patch or flags.in_test:
		return
	if doc.istable or doc.issingle or cint(doc.get("is_virtual")) or doc.module in EXCLUDED_MODULES:
		return

	try:
		if not cint(frappe.db.get_single_value(SETTINGS, "auto_add_new_doctypes")):
			return
		add_doctypes([doc.name], auto_added=True)
	except Exception:
		# never block the creation of a DocType because of the mobile app
		frappe.log_error(title="Mobile App: could not auto-add DocType")


def on_doctype_trashed(doc, method=None):
	if doc.name.startswith("ESS Hub "):
		return
	try:
		frappe.db.delete("ESS Hub Module", {"parenttype": SETTINGS, "reference_doctype": doc.name})
		if frappe.db.exists("ESS Hub Form Layout", doc.name):
			frappe.delete_doc("ESS Hub Form Layout", doc.name, ignore_permissions=True, force=True)
		frappe.clear_cache(doctype=SETTINGS)
	except Exception:
		pass
