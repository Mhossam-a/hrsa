"""Where the app shows in the desk: a page under HR on v15, an entry inside Frappe HR on v16."""

import json
import os

import frappe

from ksa_leave_tickets.setup import install
from ksa_leave_tickets.tests.utils import BaseTestCase

APP = frappe.get_app_path("ksa_leave_tickets")
WORKSPACE = "ksa_leave_tickets/workspace/ksa_leave_tickets/ksa_leave_tickets.json"
OLD_SIDEBAR = "workspace_sidebar/ksa_hr.json"
SIDEBAR = "ksa_leave_tickets/sidebar/ksa_hr/ksa_hr.json"


def load(path):
	with open(os.path.join(APP, path)) as f:
		return json.load(f)


def links(path, key="items"):
	return [(r["link_type"], r["link_to"]) for r in load(path)[key] if r["type"] == "Link" and r["link_type"] != "URL"]


class TestNavigation(BaseTestCase):
	def test_every_link_exists(self):
		for link_type, name in links(SIDEBAR):
			self.assertTrue(frappe.db.exists(link_type, name), f"{link_type} {name}")

	def test_same_links_on_every_version(self):
		self.assertEqual(links(SIDEBAR), links(OLD_SIDEBAR))
		self.assertEqual(links(SIDEBAR)[2:], links(WORKSPACE, "links"))  # after Home and Dashboard

	def test_every_screen_of_the_app_is_listed(self):
		listed = {name for _type, name in links(SIDEBAR)}
		modules = ("KSA Leave Tickets", "KSA End of Service", "KSA Mobile App")
		screens = frappe.get_all("DocType", filters={"module": ("in", modules), "istable": 0}, pluck="name")
		screens += frappe.get_all("Report", filters={"module": ("in", modules)}, pluck="name")
		self.assertEqual(set(screens) - listed, set())

	def test_the_mobile_app_opens_from_the_menu(self):
		for path in (SIDEBAR, OLD_SIDEBAR):
			self.assertEqual([r["url"] for r in load(path)["items"] if r.get("link_type") == "URL"], ["/ess"])
		self.assertEqual([r["url"] for r in load(WORKSPACE)["shortcuts"] if r["type"] == "URL"], ["/ess"])
		on_apps_page = frappe.get_hooks("add_to_apps_screen", app_name="ksa_leave_tickets")
		self.assertEqual(bool(on_apps_page), frappe.__version__.startswith("15"))

	def test_inside_frappe_hr_on_v16(self):
		self.assertEqual(load("dock/ksa_leave_tickets/ksa_leave_tickets.json")["mount_on"], "hrms")
		self.assertEqual(load("desktop_icon/ksa_hr.json")["parent_icon"], "Frappe HR")
		if frappe.db.exists("DocType", "Dock"):
			from frappe.desk.doctype.dock.dock import resolve_app_dock

			self.assertIn("KSA HR", [e["title"] for e in resolve_app_dock("hrms")])

	def test_workspace_is_under_hr_where_there_is_one(self):
		frappe.db.set_value("Workspace", install.WORKSPACE, "parent_page", "HR")
		install.place_workspace()
		parent = frappe.db.get_value("Workspace", install.WORKSPACE, "parent_page")
		self.assertEqual(parent, "HR" if frappe.db.exists("Workspace", "HR") else "")

	def test_connections_on_hrms_forms(self):
		for doctype, expected in (("Employee", "KSA Leave Settlement"), ("Leave Application", "KSA Leave Salary Advance")):
			shown = [i for t in frappe.get_meta(doctype).get_dashboard_data().transactions for i in t["items"]]
			self.assertIn(expected, shown)
