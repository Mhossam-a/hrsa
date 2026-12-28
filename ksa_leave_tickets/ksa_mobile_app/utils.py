"""Shared helpers of the mobile app (/ess).

Everything here is written to work on Frappe v15 and v16: it only relies on
long-standing public APIs (``frappe.get_list``, ``frappe.has_permission``,
``frappe.get_meta`` ...) and never on private/internal modules.
"""

import frappe
from frappe import _
from frappe.utils import cint

from ksa_leave_tickets.language import speaking

SETTINGS = "KSA HR Settings"  # its Mobile App tab
DEFAULT_PRIMARY = "#0F766E"
DEFAULT_ACCENT = "#D9480F"
HR_ADMIN_ROLES = ("System Manager", "HR Manager")

# Built-in (hand-crafted) screens. ``doctypes`` is the list of DocTypes that the
# screen needs: the screen is shown when the user may read at least one of them.
BUILTINS = {
	"attendance": {
		"icon": "calendar-check",
		"color": "#0284C7",
		"group": "Main",
		"doctypes": ["Employee Checkin", "Attendance"],
		"needs_employee": True,
		"derived": {"Attendance": 0, "Employee Checkin": 0},
	},
	"leave": {
		"icon": "tree-palm",
		"color": "#059669",
		"group": "Main",
		"doctypes": ["Leave Application"],
		"needs_employee": True,
		"derived": {"Leave Application": 1},
	},
	"payslips": {
		"icon": "wallet",
		"color": "#B45309",
		"group": "Finance",
		"doctypes": ["Salary Slip"],
		"needs_employee": True,
		"derived": {"Salary Slip": 0},
	},
	"custody": {
		"icon": "package",
		"color": "#F97316",
		"group": "Assets",
		"doctypes": [],
		"needs_employee": True,
		"derived": {"Asset": 0, "Asset Movement": 0, "Employee Advance": 0},
	},
	"approvals": {
		"icon": "stamp",
		"color": "#EF4444",
		"group": "Main",
		"doctypes": [],
		"needs_employee": False,
		"derived": {},
	},
	"holidays": {
		"icon": "party-popper",
		"color": "#E11D48",
		"group": "HR",
		"doctypes": [],
		"needs_employee": True,
		"derived": {},
	},
}

# DocTypes with a hand-written approve / reject flow (see api/approvals.py)
APPROVAL_DOCTYPES = ("Leave Application", "Expense Claim", "Shift Request")

_EMP_FIELDS = [
	"name",
	"employee_name",
	"first_name",
	"designation",
	"department",
	"company",
	"reports_to",
	"user_id",
	"image",
	"date_of_joining",
	"branch",
	"cell_number",
	"personal_email",
	"company_email",
	"holiday_list",
	"default_shift",
	"gender",
	"date_of_birth",
	"status",
	"leave_approver",
	"employee_number",
]


# --------------------------------------------------------------------- settings
def save_settings(settings, automatic: bool = False):
	"""Save the Mobile App part of KSA HR Settings. The rules of the other tabs are not checked again,
	so a value HR still has to fix there never blocks the mobile app. ``automatic``: install, migrate
	and new DocTypes, where nobody is there to answer for a deleted link or a permission."""
	settings.flags.mobile_only = True
	if automatic:
		settings.flags.ignore_permissions = settings.flags.ignore_links = settings.flags.ignore_mandatory = True
	settings.save()


def request_cache(name: str) -> dict:
	"""A dict that lives for the current request only (frappe.local is reset per request)."""
	store = getattr(frappe.local, name, None)
	if store is None:
		store = {}
		setattr(frappe.local, name, store)
	return store


def get_settings():
	return frappe.get_cached_doc(SETTINGS)


def is_hr_admin() -> bool:
	return bool(set(frappe.get_roles()) & set(HR_ADMIN_ROLES))


def only_hr_admin():
	if not is_hr_admin():
		frappe.throw(_("Only System Manager or HR Manager can do this."), frappe.PermissionError)


# --------------------------------------------------------------------- employee
def employee_row(filters) -> dict | None:
	meta = frappe.get_meta("Employee")
	fields = [f for f in _EMP_FIELDS if f == "name" or meta.has_field(f)]
	return frappe.db.get_value("Employee", filters, fields, as_dict=True)


def get_employee(user: str | None = None) -> dict | None:
	"""Active Employee linked to ``user`` (default: session user), memoised per request."""
	user = user or frappe.session.user
	if not user or user == "Guest":
		return None

	cache = request_cache("_ess_employee_cache")
	if user in cache:
		return cache[user]

	row = employee_row({"user_id": user, "status": "Active"})
	cache[user] = row or None
	return cache[user]


def require_employee() -> dict:
	emp = get_employee()
	if not emp:
		frappe.throw(
			_("No active Employee record is linked to your user. Please contact HR."),
			frappe.PermissionError,
		)
	return emp


# ------------------------------------------------------------------- safe calls
def safe(errors: list, section: str, fn, default=None):
	"""Run ``fn``; on failure record the error and return ``default``.

	Used by aggregate endpoints (dashboard) so that one broken widget - e.g. a
	DocType that is not installed or not permitted - never breaks the whole page.
	"""
	log_len = len(getattr(frappe.local, "message_log", []) or [])
	try:
		return fn()
	except Exception as e:
		errors.append({"section": section, "error": f"{type(e).__name__}: {str(e)[:160]}"})
		return default
	finally:
		# swallow popups created by frappe.throw / msgprint inside ``fn``
		if getattr(frappe.local, "message_log", None) is not None:
			del frappe.local.message_log[log_len:]


def doctype_exists(doctype: str) -> bool:
	return bool(frappe.db.exists("DocType", doctype))


def can(doctype: str, ptype: str = "read") -> bool:
	return doctype_exists(doctype) and bool(frappe.has_permission(doctype, ptype))


def installed(app: str) -> bool:
	return app in frappe.get_installed_apps()


# ------------------------------------------------------------------ translation
def _translations(lang: str) -> dict:
	store = request_cache("_ess_translations")
	if lang not in store:
		try:
			from frappe.translate import get_all_translations

			with speaking(lang):
				store[lang] = get_all_translations(lang) or {}
		except Exception:
			store[lang] = {}
	return store[lang]


def translate(text, lang: str | None):
	"""Translate a Frappe/ERPNext UI string into ``lang`` using the site's translation files."""
	if not text or not lang or lang.lower().startswith("en"):
		return text
	return _translations(lang).get(text, text)


# ---------------------------------------------------------------------- modules
def row_visible(row, roles: set) -> bool:
	if not cint(row.enabled):
		return False
	if row.allowed_role and row.allowed_role not in roles:
		return False
	return True


def get_visible_modules(settings=None) -> list[dict]:
	"""Registry rows the current user may see, after role + native permission checks."""
	s = settings or get_settings()
	roles = set(frappe.get_roles())
	emp = get_employee()
	out = []

	for row in s.modules:
		if not row_visible(row, roles):
			continue

		item = {
			"id": row.name,
			"type": "builtin" if row.module_type == "Built-in" else "doctype",
			"label": row.label or None,
			"label_ar": row.label_ar or None,
			"icon": row.icon or None,
			"color": row.color or None,
			"group": row.group_name or "Other",
			"pin": bool(cint(row.show_on_home)),
		}

		if row.module_type == "Built-in":
			spec = BUILTINS.get(row.builtin_key)
			if not spec:
				continue
			if spec["needs_employee"] and not emp:
				continue
			if spec["doctypes"] and not any(can(dt) for dt in spec["doctypes"]):
				continue
			item["key"] = row.builtin_key
			# rows seeded with the generic defaults still get the screen's own look
			if not row.icon or row.icon == "file-text":
				item["icon"] = spec["icon"]
			item["color"] = item["color"] or spec["color"]
			if not row.group_name or row.group_name == "Other":
				item["group"] = spec["group"]
		else:
			dt = row.reference_doctype
			if not dt or not can(dt):
				continue
			item["doctype"] = dt
			item["scope"] = row.list_scope or "Mine"
			item["can_create"] = bool(cint(row.allow_create)) and can(dt, "create")
			item["label"] = item["label"] or dt

		out.append(item)

	return out


def engine_config(doctype: str) -> dict | None:
	"""Configuration under which ``doctype`` may be used by the generic list/form engine.

	The engine is deliberately limited to DocTypes that the administrator published
	in the control center (or that a built-in screen / approval flow needs). Native
	Frappe permissions are enforced on top of that for every single call.
	"""
	s = get_settings()
	roles = set(frappe.get_roles())

	for row in s.modules:
		if not row_visible(row, roles):
			continue
		if row.module_type == "DocType" and row.reference_doctype == doctype:
			return {
				"scope": row.list_scope or "Mine",
				"employee_field": (row.employee_field or "").strip() or None,
				"list_fields": [f.strip() for f in (row.list_fields or "").split(",") if f.strip()],
				"allow_create": bool(cint(row.allow_create)),
				"allow_edit": bool(cint(row.allow_edit)),
			}

	for row in s.modules:
		if not row_visible(row, roles) or row.module_type != "Built-in":
			continue
		spec = BUILTINS.get(row.builtin_key) or {}
		if doctype in spec.get("derived", {}):
			return {
				"scope": "Mine",
				"employee_field": None,
				"list_fields": [],
				"allow_create": False,
				"allow_edit": bool(spec["derived"][doctype]),
			}
		if row.builtin_key == "approvals" and doctype in APPROVAL_DOCTYPES:
			return {
				"scope": "All permitted",
				"employee_field": None,
				"list_fields": [],
				"allow_create": False,
				"allow_edit": False,
			}

	# documents the user decides on in a Frappe workflow (any role with a transition)
	if is_workflow_approver(doctype, roles):
		return {
			"scope": "All permitted",
			"employee_field": None,
			"list_fields": [],
			"allow_create": False,
			"allow_edit": False,
		}
	return None


def workflow_state_styles(workflow) -> dict:
	"""state -> style (Success / Danger / Warning ...). The style lives on ``Workflow State``,
	not on the workflow's own state rows."""
	states = [s.state for s in workflow.states]
	if not states:
		return {}
	rows = frappe.get_all("Workflow State", filters={"name": ["in", states]}, fields=["name", "style"])
	return {r.name: r.style for r in rows if r.style}


def workflow_blocks_edit(doc) -> bool:
	"""A workflow state can limit editing to one role (``allow_edit``), exactly like on the
	desk form. Frappe only enforces it in the UI, so the app enforces it on the server too."""
	try:
		from frappe.model.workflow import get_workflow_name

		name = get_workflow_name(doc.doctype)
		if not name:
			return False
		workflow = frappe.get_cached_doc("Workflow", name)
		state = doc.get(workflow.workflow_state_field)
		# one row per role that may edit this state: any of them is enough
		rows = [s for s in workflow.states if s.state == state]
		if not rows or any(not r.allow_edit for r in rows):
			return False
		roles = set(frappe.get_roles())
		return not any(r.allow_edit in roles for r in rows)
	except Exception:
		return False


def is_workflow_approver(doctype: str, roles: set | None = None) -> bool:
	"""True when an active workflow on ``doctype`` has a transition one of my roles may take."""
	try:
		from frappe.model.workflow import get_workflow_name

		name = get_workflow_name(doctype)
		if not name:
			return False
		roles = roles or set(frappe.get_roles())
		return any(t.allowed in roles for t in frappe.get_cached_doc("Workflow", name).transitions)
	except Exception:
		return False


def ensure_engine_access(doctype: str) -> dict:
	cfg = engine_config(doctype)
	if not cfg or not can(doctype, "read"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	return cfg


def find_employee_field(doctype: str, preferred: str | None = None) -> str | None:
	"""Name of the Link field pointing to Employee on ``doctype`` (None if there is none)."""
	meta = frappe.get_meta(doctype)
	if preferred and meta.has_field(preferred):
		return preferred
	if meta.has_field("employee") and meta.get_field("employee").fieldtype == "Link":
		return "employee"
	candidates = [
		df.fieldname
		for df in meta.fields
		if df.fieldtype == "Link" and df.options == "Employee" and not df.get("hidden")
	]
	required = [f for f in candidates if meta.get_field(f).reqd]
	return (required or candidates or [None])[0]


# ---------------------------------------------------------------------- branding
def branding() -> dict:
	"""Public look & feel (safe to expose to guests: shown on the login screen)."""
	s = get_settings()
	return {
		"title": s.app_title or "ESS Hub",
		"title_ar": s.app_title_ar or None,
		"logo": s.logo or None,
		"primary": s.primary_color or DEFAULT_PRIMARY,
		"accent": s.accent_color or DEFAULT_ACCENT,
		"tile_style": s.tile_style or "Unified",
		"theme": (s.default_theme or "Auto").lower(),
		"language": {"Arabic": "ar", "English": "en"}.get(s.default_language or "Auto", "auto"),
	}
