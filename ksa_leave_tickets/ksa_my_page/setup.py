"""The block the workspace shows, and opening the page after sign-in."""

import frappe
from frappe.utils import cint

SETTINGS = "KSA HR Settings"
WORKSPACE = "My Page"
BLOCK = "KSA My Page"
SCRIPT = 'frappe.require("ksa_my_page.bundle.js", () => frappe.ksa_my_page(root_element));'
# roles every user has, or that only add approving: the page has all of it
PLAIN_ROLES = {"All", "Guest", "Desk User", "Employee", "Employee Self Service", "Leave Approver", "Expense Approver"}


def after_migrate():
	show_workspace()
	ensure_block()


def show_workspace():
	"""v15 hides a workspace from users who can read no DocType of its module, and this module has none.
	A workspace without a module is shown to its roles."""
	if frappe.__version__.startswith("15.") and frappe.db.get_value("Workspace", WORKSPACE, "module"):
		frappe.db.set_value("Workspace", WORKSPACE, "module", "")
		frappe.clear_cache()


def ensure_block():
	"""Frappe does not ship Custom HTML Blocks with an app, so it is written here."""
	values = {"html": '<div class="mp"></div>', "script": SCRIPT, "style": "", "private": 0}
	if frappe.db.exists("Custom HTML Block", BLOCK):
		block = frappe.get_doc("Custom HTML Block", BLOCK)
		if all((block.get(k) or type(v)()) == v for k, v in values.items()):
			return
		block.update(values)
		block.save(ignore_permissions=True)
	else:
		block = frappe.new_doc("Custom HTML Block")
		block.update(values)
		block.insert(ignore_permissions=True, set_name=BLOCK)


def before_uninstall():
	"""Neither of the two is found by the module, which is how Frappe removes an app's records."""
	frappe.delete_doc("Workspace", WORKSPACE, ignore_permissions=True, ignore_missing=True, force=True)
	frappe.delete_doc("Custom HTML Block", BLOCK, ignore_permissions=True, ignore_missing=True, force=True)


def opens_first(user) -> bool:
	"""An employee without other work in the desk, who chose no start page."""
	if user in ("Administrator", "Guest") or not cint(frappe.db.get_single_value(SETTINGS, "my_page_after_login")):
		return False
	if frappe.get_system_settings("default_app"):  # the start page of the whole company
		return False
	roles = set(frappe.get_roles(user))
	if "Employee" not in roles or roles - PLAIN_ROLES:
		return False
	chosen = frappe.db.get_value("User", user, ["user_type", "default_workspace", "default_app"], as_dict=True)
	if chosen.user_type != "System User" or chosen.default_workspace or chosen.default_app:
		return False
	return bool(frappe.db.exists("Workspace", WORKSPACE) and frappe.db.exists("Employee", {"user_id": user, "status": "Active"}))


def on_session_creation(login_manager):
	"""v15 reads the landing page from the user's details it has just loaded; v16 asks the website for
	the home page of the user."""
	if getattr(login_manager, "info", None) and opens_first(login_manager.user):
		if "default_workspace" in login_manager.info:
			login_manager.info.default_workspace = WORKSPACE
		else:
			frappe.local.flags.home_page = "/desk/" + frappe.scrub(WORKSPACE).replace("_", "-")


def boot_session(bootinfo):
	"""The desk's own address, without a page, opens it too."""
	if frappe.session.user != "Guest" and opens_first(frappe.session.user):
		bootinfo.user.default_workspace = {"name": WORKSPACE, "public": 1, "title": WORKSPACE}
