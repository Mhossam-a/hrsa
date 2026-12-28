"""The mobile app (/ess): its API, its tab in KSA HR Settings, and taking over from the stand-alone
ess_hub app. The tests create their own users and employees and are rolled back at the end."""

from unittest import mock

import frappe

from ksa_leave_tickets import hooks
from ksa_leave_tickets.ksa_mobile_app import discovery, layout
from ksa_leave_tickets.ksa_mobile_app import setup as mobile_setup
from ksa_leave_tickets.ksa_mobile_app.api import admin, approvals, attendance, core, engine, leave, payroll
from ksa_leave_tickets.ksa_mobile_app.setup import seed_default_modules
from ksa_leave_tickets.ksa_mobile_app.utils import SETTINGS, get_visible_modules, save_settings, translate
from ksa_leave_tickets.setup import takeover
from ksa_leave_tickets.tests.utils import COMPANY, BaseTestCase, ensure_company

EMPLOYEE_USER = "ess.employee@example.com"
OTHER_USER = "ess.other@example.com"
HR_USER = "ess.hr@example.com"


def configure(**values):
	"""Set the mobile settings explicitly so a test never depends on what the site had before."""
	frappe.set_user("Administrator")
	settings = frappe.get_doc(SETTINGS)
	settings.update({"enable_geofence": 0, "require_location": 0, "min_gap_seconds": 0, **values})
	settings.save()


def make_user(email, roles):
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": email.split("@")[0],
				"send_welcome_email": 0,
				"user_type": "System User",
			}
		).insert(ignore_permissions=True)
	frappe.get_doc("User", email).add_roles(*roles)


def make_employee(email):
	name = frappe.db.get_value("Employee", {"user_id": email})
	if name:
		return name
	return (
		frappe.get_doc(
			{
				"doctype": "Employee",
				"first_name": email.split("@")[0],
				"last_name": "Test",
				"gender": "Male",
				"date_of_birth": "1990-01-01",
				"date_of_joining": "2020-01-01",
				"company": COMPANY,
				"status": "Active",
				"user_id": email,
				"create_user_permission": 0,
			}
		)
		.insert(ignore_permissions=True)
		.name
	)


class TestMobileApp(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		ensure_company()
		settings = frappe.get_doc(SETTINGS)  # the recommended screens, whatever HR chose on this site
		settings.set("modules", [])
		settings.save()
		make_user(EMPLOYEE_USER, ["Employee"])
		make_user(OTHER_USER, ["Employee"])
		make_user(HR_USER, ["Employee", "HR Manager"])
		cls.emp = make_employee(EMPLOYEE_USER)
		cls.other = make_employee(OTHER_USER)
		make_employee(HR_USER)
		seed_default_modules(only_missing=True)

	def setUp(self):
		# tests share one transaction: start each of them with a clean attendance history
		frappe.set_user("Administrator")
		for employee in (self.emp, self.other):
			frappe.db.delete("Employee Checkin", {"employee": employee})
		frappe.local._ess_employee_cache = {}

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local._ess_employee_cache = {}
		for name in frappe.get_all(layout.LAYOUT_DOCTYPE, pluck="name"):  # every test starts from the default look
			frappe.delete_doc(layout.LAYOUT_DOCTYPE, name, ignore_permissions=True)
		frappe.local.ess_hub_layouts = {}

	@classmethod
	def tearDownClass(cls):
		try:
			frappe.db.rollback()  # the next test class commits (DocType clean-up): nothing of ours may be in that transaction
			super().tearDownClass()
		finally:
			frappe.clear_cache()  # settings cached during the tests must not outlive their rolled-back transaction

	# ----------------------------------------------------------- modules
	def test_registry_is_seeded_with_builtin_screens(self):
		keys = {r.builtin_key for r in frappe.get_doc(SETTINGS).modules if r.module_type == "Built-in"}
		self.assertTrue({"attendance", "leave", "payslips", "custody", "approvals"} <= keys)

	def test_modules_follow_native_permissions(self):
		frappe.set_user(EMPLOYEE_USER)
		visible = {m.get("key") or m.get("doctype") for m in get_visible_modules()}
		self.assertIn("leave", visible)
		self.assertIn("approvals", visible)

	def test_disabled_module_is_hidden(self):
		frappe.set_user("Administrator")
		settings = frappe.get_doc(SETTINGS)
		row = next(r for r in settings.modules if r.builtin_key == "holidays")
		row.enabled = 0
		settings.save()
		frappe.set_user(EMPLOYEE_USER)
		self.assertNotIn("holidays", {m.get("key") for m in get_visible_modules()})

	# ------------------------------------------------------------ engine
	def test_engine_refuses_unpublished_doctypes(self):
		frappe.set_user("Administrator")
		unpublished = ("User", "Employee", "Salary Structure")
		settings = frappe.get_doc(SETTINGS)  # a site may have published some of them: start from "not published"
		settings.set("modules", [r for r in settings.modules if r.reference_doctype not in unpublished])
		settings.save()
		frappe.set_user(EMPLOYEE_USER)
		for dt in unpublished:
			with self.assertRaises(frappe.PermissionError):
				engine.records(dt)

	def test_owner_cannot_reassign_a_request_to_someone_else(self):
		if not frappe.db.exists("DocType", "Attendance Request"):
			self.skipTest("HRMS not installed")
		frappe.set_user(EMPLOYEE_USER)
		saved = engine.save(
			"Attendance Request",
			{"from_date": "2026-01-05", "to_date": "2026-01-05", "reason": "Work From Home", "employee": self.other},
		)
		# creation is bound to the logged-in employee ...
		self.assertEqual(saved["doc"]["employee"], self.emp)
		# ... and so is every later edit
		edited = engine.save(
			"Attendance Request", {"name": saved["doc"]["name"], "explanation": "x", "employee": self.other}
		)
		self.assertEqual(edited["doc"]["employee"], self.emp)

	def test_child_tables_follow_the_parent_permissions(self):
		"""Child DocTypes have no permissions of their own (Frappe uses the parent's): their
		columns, their values and what the user types in them must all reach the app."""
		if not frappe.db.exists("DocType", "Expense Claim"):
			self.skipTest("HRMS not installed")
		frappe.set_user(EMPLOYEE_USER)
		meta = frappe.get_meta("Expense Claim")
		table = next(
			f for s in engine._sections(meta, None) for f in s["fields"] if f["fieldname"] == "expenses"
		)
		self.assertIn("amount", {c["fieldname"] for c in table["child_fields"]})

		row = {"expense_date": "2026-01-05", "description": "Taxi", "amount": 45}
		self.assertEqual(engine._child_rows([row], "Expense Claim Detail", "Expense Claim"), [row])

		doc = frappe.get_doc({"doctype": "Expense Claim", "employee": self.emp, "expenses": [row]})
		payload = engine._doc_payload(doc)
		self.assertEqual(payload["expenses"][0]["description"], "Taxi")
		self.assertEqual(payload["expenses"][0]["amount"], 45)

	def test_scope_mine_only_lists_own_records(self):
		if not frappe.db.exists("DocType", "Attendance Request"):
			self.skipTest("HRMS not installed")
		frappe.set_user(EMPLOYEE_USER)
		engine.save("Attendance Request", {"from_date": "2026-01-06", "to_date": "2026-01-06", "reason": "On Duty"})
		frappe.set_user(OTHER_USER)
		rows = engine.records("Attendance Request")["rows"]
		self.assertFalse([r for r in rows if r.get("employee_name", "").startswith("ess.employee")])

	# -------------------------------------------------------- attendance
	def test_checkin_alternates_between_in_and_out(self):
		configure()
		frappe.set_user(EMPLOYEE_USER)
		first = attendance.checkin()
		second = attendance.checkin()
		self.assertEqual(first["log_type"], "IN")
		self.assertEqual(second["log_type"], "OUT")
		self.assertEqual(second["state"]["next_type"], "IN")

	def test_checkin_throttle(self):
		configure(min_gap_seconds=60)
		frappe.set_user(EMPLOYEE_USER)
		attendance.checkin()
		with self.assertRaises(frappe.ValidationError):
			attendance.checkin()

	def test_geofence_is_enforced_on_the_server(self):
		configure(
			enable_geofence=1,
			office_latitude=30.0444,
			office_longitude=31.2357,
			geofence_radius=150,
			allow_outside_geofence=0,
		)
		frappe.set_user(EMPLOYEE_USER)
		with self.assertRaises(frappe.ValidationError):
			attendance.checkin(latitude=31.2001, longitude=29.9187, accuracy=10)  # Alexandria
		with self.assertRaises(frappe.ValidationError):
			attendance.checkin()  # location is mandatory with a geofence
		ok = attendance.checkin(latitude=30.0445, longitude=31.2358, accuracy=10)
		self.assertEqual(ok["log_type"], "IN")

	def test_haversine(self):
		self.assertAlmostEqual(attendance.haversine_m(30.0, 31.0, 30.0, 31.0), 0, places=3)
		# one degree of latitude is ~111.2 km
		self.assertAlmostEqual(attendance.haversine_m(30.0, 31.0, 31.0, 31.0) / 1000, 111.2, delta=0.5)

	# ---------------------------------------------------------- payroll
	def test_payslips_are_personal(self):
		if not frappe.db.exists("DocType", "Salary Slip"):
			self.skipTest("HRMS not installed")
		frappe.set_user(EMPLOYEE_USER)
		self.assertEqual(payroll.slips()["slips"], [])  # nothing published for the test employee

	# ------------------------------------------------------------ admin
	def test_control_center_is_for_hr_only(self):
		frappe.set_user(EMPLOYEE_USER)
		with self.assertRaises(frappe.PermissionError):
			admin.get_config()
		with self.assertRaises(frappe.PermissionError):
			admin.save_config(settings={"app_title": "nope"})

		frappe.set_user(HR_USER)
		cfg = admin.get_config()
		self.assertIn("modules", cfg["settings"])
		with self.assertRaises(frappe.ValidationError):
			admin.save_config(settings={"primary_color": "red"})

	def test_hr_can_reorder_and_rename_modules(self):
		frappe.set_user(HR_USER)
		cfg = admin.get_config()["settings"]
		rows = cfg["modules"]
		rows[0]["label"] = "Renamed by HR"
		rows.reverse()
		saved = admin.save_config(modules=rows)
		self.assertEqual(saved["modules"][-1]["label"], "Renamed by HR")

	# ------------------------------------------------------- discovery
	def test_new_doctype_can_be_published(self):
		frappe.set_user("Administrator")
		self.assertEqual(discovery.add_doctypes(["ToDo"]), 1)
		self.assertEqual(discovery.add_doctypes(["ToDo"]), 0)  # idempotent
		rows = [r for r in frappe.get_doc(SETTINGS).modules if r.reference_doctype == "ToDo"]
		self.assertEqual(len(rows), 1)
		self.assertEqual(rows[0].list_scope, "Mine")

	def test_discover_lists_unpublished_doctypes_only(self):
		frappe.set_user("Administrator")
		published = {r.reference_doctype for r in frappe.get_doc(SETTINGS).modules}
		names = {c["name"] for c in discovery.candidates(limit=500)}
		self.assertFalse(names & published)

	# ------------------------------------------------------ form layout
	def _save_layout(self, doctype, rules):
		frappe.set_user(HR_USER)
		return admin.save_config(forms=[{"reference_doctype": doctype, "layout": rules}])

	@staticmethod
	def _fields(meta_payload):
		return {f["fieldname"]: f for s in meta_payload["sections"] for f in s["fields"]}

	def test_layout_is_sanitised(self):
		meta = frappe.get_meta("Leave Application")
		names = [df.fieldname for df in meta.fields if df.fieldtype in ("Data", "Link", "Date", "Select")][:9]
		clean = layout.sanitize(
			{
				"fields": {"company": {"hidden": "1", "label": "  Org  ", "evil": 1}, "nope": {"hidden": 1}, "department": "x"},
				"summary": [names[0], names[0], "ghost", *names[1:]],
				"comments": 0,
			},
			meta,
		)
		self.assertEqual(clean["fields"], {"company": {"hidden": 1, "label": "Org"}})
		self.assertEqual(clean["summary"], names[: layout.MAX_SUMMARY])
		self.assertEqual((clean["comments"], clean["timeline"], clean["attachments"]), (0, 1, 1))
		self.assertEqual(layout.sanitize("not json")["summary"], [])

	def test_technical_fields_are_hidden_by_default_in_every_request(self):
		frappe.set_user(EMPLOYEE_USER)
		fields = self._fields(engine.meta("Leave Application"))
		self.assertEqual(fields["naming_series"]["hide"], "view")
		self.assertEqual(fields["leave_approver"]["hide"], "view")  # a user link whose readable name sits beside it
		self.assertIsNone(fields["leave_type"]["hide"])

	def test_admin_can_hide_rename_and_highlight_fields(self):
		saved = self._save_layout(
			"Leave Application",
			{
				"fields": {
					"company": {"hidden": 1},
					"employee": {"hidden": 1},  # required without a default: the form could never be saved
					"naming_series": {"hidden": 0},  # technical, but the admin wants it
					"department": {"label": "Section", "label_ar": "القسم"},
				},
				"summary": ["posting_date", "ghost"],
				"timeline": 0,
			},
		)
		stored = {f["reference_doctype"]: f["layout"] for f in saved["forms"]}
		self.assertEqual(stored["Leave Application"]["summary"], ["posting_date"])

		frappe.set_user(EMPLOYEE_USER)
		m = engine.meta("Leave Application", "en")
		fields = self._fields(m)
		self.assertEqual(fields["company"]["hide"], "always")
		self.assertIsNone(fields["employee"]["hide"])
		self.assertIsNone(fields["naming_series"]["hide"])
		self.assertEqual(fields["department"]["label"], "Section")
		self.assertEqual(self._fields(engine.meta("Leave Application", "ar"))["department"]["label"], "القسم")
		self.assertEqual(m["summary_fields"], ["posting_date"])
		self.assertFalse(m["summary_auto"])
		self.assertFalse(m["layout"]["timeline"])

		# without the rules the app falls back to its automatic pick
		self._save_layout("Leave Application", {})
		frappe.set_user(EMPLOYEE_USER)
		m = engine.meta("Leave Application", "en")
		self.assertTrue(m["summary_auto"])
		self.assertIn("from_date", m["summary_fields"])

	def test_hidden_fields_leave_the_automatic_list_columns(self):
		meta = frappe.get_meta("Attendance Request")
		plain = {"list_fields": []}  # no explicit columns chosen: the DocType's own list view decides
		auto = engine._list_columns(meta, plain, None, None)
		self.assertTrue(auto)
		self._save_layout("Attendance Request", {"fields": {auto[0]: {"hidden": 1}}})
		self.assertNotIn(auto[0], engine._list_columns(meta, plain, None, None))

	def test_comments_can_be_turned_off_per_doctype(self):
		if not frappe.db.exists("DocType", "Attendance Request"):
			self.skipTest("HRMS not installed")
		frappe.set_user(EMPLOYEE_USER)
		name = engine.save("Attendance Request", {"from_date": "2026-01-07", "to_date": "2026-01-07", "reason": "On Duty"})["doc"]["name"]
		before = len(engine.get("Attendance Request", name)["comments"])
		self.assertTrue(engine.add_comment("Attendance Request", name, "first"))
		self.assertEqual(len(engine.get("Attendance Request", name)["comments"]), before + 1)
		self._save_layout("Attendance Request", {"comments": 0})
		frappe.set_user(EMPLOYEE_USER)
		self.assertEqual(engine.get("Attendance Request", name)["comments"], [])
		with self.assertRaises(frappe.PermissionError):
			engine.add_comment("Attendance Request", name, "second")

	def test_layouts_can_be_managed_from_the_desk(self):
		from ksa_leave_tickets.ksa_mobile_app.doctype.ess_hub_form_layout.ess_hub_form_layout import (
			load_fields,
		)

		frappe.set_user("Administrator")
		frappe.get_doc(
			{
				"doctype": layout.LAYOUT_DOCTYPE,
				"reference_doctype": "Leave Application",
				"show_comments": 0,
				"form_fields": [
					{"fieldname": "company", "visibility": "Hide"},
					{"fieldname": "posting_date", "highlight": 1},
					{"fieldname": "department", "label": "Section", "label_ar": "القسم"},
				],
			}
		).insert()
		frappe.local.ess_hub_layouts = {}

		frappe.set_user(EMPLOYEE_USER)
		m = engine.meta("Leave Application", "en")
		fields = self._fields(m)
		self.assertEqual(fields["company"]["hide"], "always")
		self.assertEqual(fields["department"]["label"], "Section")
		self.assertEqual(m["summary_fields"], ["posting_date"])
		self.assertFalse(m["layout"]["comments"])

		# a field that does not exist is refused
		frappe.set_user("Administrator")
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc(
				{"doctype": layout.LAYOUT_DOCTYPE, "reference_doctype": "Attendance Request", "form_fields": [{"fieldname": "ghost"}]}
			).insert()

		# resetting from the app removes the document again
		frappe.set_user(HR_USER)
		admin.save_config(forms=[{"reference_doctype": "Leave Application", "layout": {}}])
		self.assertFalse(frappe.db.exists(layout.LAYOUT_DOCTYPE, "Leave Application"))

		# "Load Fields" lists what is not in the table yet
		rows = {r["fieldname"]: r for r in load_fields("Leave Application", existing=["company"])}
		self.assertNotIn("company", rows)
		self.assertIn("leave_type", rows)
		self.assertTrue(rows["naming_series"]["hint"])
		frappe.set_user(EMPLOYEE_USER)
		with self.assertRaises(frappe.PermissionError):
			load_fields("Leave Application")

	def test_new_look_defaults(self):
		from ksa_leave_tickets.ksa_mobile_app.utils import DEFAULT_PRIMARY, branding

		self.assertEqual(frappe.get_meta(SETTINGS).get_field("primary_color").default, DEFAULT_PRIMARY)
		self.assertIn(branding()["tile_style"], ("Unified", "Colorful"))
		# (bootstrap() itself commits the CSRF token, so the helper is tested instead)
		self.assertEqual(set(core._home_flags()), {"checkin", "stats", "quick_access", "events", "recent"})

	def test_other_apps_can_publish_doctypes_from_hooks(self):
		frappe.set_user("Administrator")
		settings = frappe.get_doc(SETTINGS)
		settings.set("modules", [r for r in settings.modules if r.reference_doctype != "ToDo"])
		settings.save()
		frappe.db.set_default(mobile_setup.PUBLISHED_KEY, "[]")

		spec = [{"doctype": "ToDo", "label": "My Tasks", "icon": "clipboard-list", "group": "Other", "pin": 1}, "No Such DocType"]
		real = frappe.get_hooks
		fake = lambda name=None, *a, **k: spec if name == "ess_hub_doctypes" else real(name, *a, **k)  # noqa: E731
		with mock.patch.object(frappe, "get_hooks", side_effect=fake):
			self.assertEqual(mobile_setup.publish_hook_doctypes(), 1)
			self.assertEqual(mobile_setup.publish_hook_doctypes(), 0)  # published once

		row = [r for r in frappe.get_doc(SETTINGS).modules if r.reference_doctype == "ToDo"][0]
		self.assertEqual((row.label, row.icon, row.show_on_home), ("My Tasks", "clipboard-list", 1))

		# an administrator who removes it is not overruled by the next migrate
		settings = frappe.get_doc(SETTINGS)
		settings.set("modules", [r for r in settings.modules if r.reference_doctype != "ToDo"])
		settings.save()
		with mock.patch.object(frappe, "get_hooks", side_effect=fake):
			self.assertEqual(mobile_setup.publish_hook_doctypes(), 0)

	def test_recent_requests_are_stable_even_with_many_modules(self):
		if not frappe.db.exists("DocType", "Attendance Request"):
			self.skipTest("HRMS not installed")
		frappe.set_user(EMPLOYEE_USER)
		engine.save("Attendance Request", {"from_date": "2026-01-12", "to_date": "2026-01-12", "reason": "On Duty"})
		settings = frappe.get_doc(SETTINGS)
		first = core._recent_requests(settings)
		self.assertTrue([i for i in first if i["doctype"] == "Attendance Request"])
		self.assertEqual(first, core._recent_requests(settings))  # same answer every time (no set ordering)

	def test_form_layout_editor_is_for_hr_only(self):
		frappe.set_user(EMPLOYEE_USER)
		with self.assertRaises(frappe.PermissionError):
			admin.form_fields("Leave Application")
		with self.assertRaises(frappe.PermissionError):
			admin.save_config(forms=[{"reference_doctype": "Leave Application", "layout": {"summary": ["posting_date"]}}])

		frappe.set_user(HR_USER)
		info = admin.form_fields("Leave Application")
		by_name = {f["fieldname"]: f for f in info["fields"]}
		self.assertTrue(by_name["naming_series"]["technical"])
		self.assertTrue(by_name["employee"]["locked"])
		self.assertTrue(info["auto_summary"])
		self.assertIn("Leave Application", {t["doctype"] for t in admin.get_config()["form_targets"]})

	# --------------------------------------------------------- renderer
	def test_renderer_only_serves_app_routes(self):
		from ksa_leave_tickets.ksa_mobile_app.renderer import ESSPageRenderer

		for path in ("ess", "ess/", "ess/leave", "ess/m/Leave Application/HR-LAP-2026-00001", "ess/sw.js", "ess/manifest.webmanifest"):
			self.assertTrue(ESSPageRenderer(path).can_render(), path)
		# files are never answered with the SPA shell (the service worker once got HTML for them)
		for path in ("ess/icons/icon-192.png", "ess/assets/index-abc.js", "ess/app.css", "essay", "app"):
			self.assertFalse(ESSPageRenderer(path).can_render(), path)

	def test_manifest_and_service_worker_never_set_cookies(self):
		"""A Guest Set-Cookie answering a request that started before a login would overwrite the session."""
		from frappe.auth import CookieManager

		from ksa_leave_tickets.ksa_mobile_app.renderer import ESSPageRenderer

		for path in ("ess/manifest.webmanifest", "ess/sw.js"):
			frappe.local.cookie_manager = CookieManager()
			frappe.local.cookie_manager.set_cookie("sid", "Guest")
			frappe.local.cookie_manager.delete_cookie("user_id")
			response = ESSPageRenderer(path).render()
			self.assertIn(response.status_code, (200, 404))
			self.assertEqual(frappe.local.cookie_manager.cookies, {})
			self.assertEqual(frappe.local.cookie_manager.to_delete, [])

	def test_leave_types_come_in_the_language_of_the_app(self):
		if not frappe.db.exists("Leave Type", "Sick Leave"):
			self.skipTest("no standard leave type on this site")
		allocation = frappe.get_doc(
			{
				"doctype": "Leave Allocation",
				"employee": self.emp,
				"leave_type": "Sick Leave",
				"from_date": "2026-01-01",
				"to_date": "2026-12-31",
				"new_leaves_allocated": 10,
			}
		)
		allocation.insert(ignore_permissions=True)
		allocation.submit()
		arabic = translate("Sick Leave", "ar")
		self.assertNotEqual(arabic, "Sick Leave")
		frappe.set_user(EMPLOYEE_USER)
		for lang, expected in (("ar", arabic), ("en", "Sick Leave"), (None, "Sick Leave")):
			row = next(b for b in leave.balances(frappe.get_doc("Employee", self.emp), "2026-06-01", lang) if b["leave_type"] == "Sick Leave")
			self.assertEqual(row["label"], expected)
			info = {x["name"]: x["label"] for x in leave.overview(lang)["leave_types"]}
			self.assertTrue(info)
			self.assertEqual(info, {name: translate(name, lang) for name in info})

	# -------------------------------------------------------- dashboard
	def test_dashboard_never_fails_as_a_whole(self):
		frappe.set_user(EMPLOYEE_USER)
		data = core.dashboard()
		self.assertIn("errors", data)
		self.assertEqual(data["approvals"], 0)
		self.assertIsInstance(approvals.collect(), list)


# --------------------------------------------------------------------------- workflows
WF_DOCTYPE = "ESS Test Request"
WF_NAME = "ESS Test Approval"
APPROVER_ROLE = "ESS Test Approver"
APPROVER_1 = "ess.approver1@example.com"
APPROVER_2 = "ess.approver2@example.com"


class TestMobileSettings(BaseTestCase):
	"""One settings screen for HR and the mobile app."""

	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def test_a_wrong_hr_rule_does_not_block_the_mobile_app(self):
		frappe.db.set_single_value(SETTINGS, "threshold_years", -1)
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc(SETTINGS).save()
		admin.save_config(settings={"app_title": "Portal"})
		self.assertEqual(frappe.db.get_single_value(SETTINGS, "app_title"), "Portal")
		self.assertEqual(frappe.db.get_single_value(SETTINGS, "threshold_years"), -1)

	def test_mobile_rules_are_checked_on_both_screens(self):
		for save in (lambda d: d.save(), save_settings):
			settings = frappe.get_doc(SETTINGS)
			settings.update({"enable_geofence": 1, "office_latitude": 0, "office_longitude": 0})
			with self.assertRaises(frappe.ValidationError):
				save(settings)

	def test_the_accountant_cannot_change_the_mobile_tab(self):
		make_user("ess.accounts@example.com", ["Accounts Manager"])
		before = [r.name for r in frappe.get_doc(SETTINGS).modules]
		self.assertTrue(before)
		frappe.set_user("ess.accounts@example.com")
		settings = frappe.get_doc(SETTINGS)
		settings.app_title = "Changed"
		settings.set("modules", settings.modules[:1])
		settings.save()
		frappe.set_user("Administrator")
		after = frappe.get_doc(SETTINGS)
		self.assertNotEqual(after.app_title, "Changed")
		self.assertEqual([r.name for r in after.modules], before)

	def test_putting_back_the_recommended_screens(self):
		from ksa_leave_tickets.ksa_mobile_app.settings import reset_default_modules

		settings = frappe.get_doc(SETTINGS)
		settings.set("modules", [r for r in settings.modules if r.builtin_key != "leave"])
		settings.save()
		reset_default_modules()
		self.assertIn("leave", {r.builtin_key for r in frappe.get_doc(SETTINGS).modules})
		make_user("ess.accounts@example.com", ["Accounts Manager"])
		frappe.set_user("ess.accounts@example.com")
		with self.assertRaises(frappe.PermissionError):
			reset_default_modules()


class TestTakingOverFromESSHub(BaseTestCase):
	OLD = mobile_setup.OLD_SETTINGS

	def setUp(self):
		frappe.set_user("Administrator")
		self.fields = [f for f in admin.SETTING_FIELDS] + ["logo"]
		# a site that has the old app and just received this one
		frappe.db.delete("Singles", {"doctype": SETTINGS, "field": ("in", self.fields)})
		frappe.db.delete(mobile_setup.SCREENS, {"parenttype": ("in", (SETTINGS, self.OLD))})
		for field, value in {"app_title": "Our Portal", "primary_color": "#123456", "home_show_events": "0", "geofence_radius": "350"}.items():
			self.save_old(field, value)
		for idx, (key, color) in enumerate((("payslips", "#111111"), ("leave", "#8B5CF6")), 1):
			row = frappe.new_doc(mobile_setup.SCREENS)
			row.update({"parent": self.OLD, "parenttype": self.OLD, "parentfield": "modules", "idx": idx})
			row.update({"module_type": "Built-in", "builtin_key": key, "label": key, "color": color, "enabled": 1})
			row.db_insert()
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def tearDown(self):
		frappe.db.rollback()
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def save_old(self, field, value):
		frappe.db.sql("insert into `tabSingles` (doctype, field, value) values (%s, %s, %s)", (self.OLD, field, value))

	def migrate(self):
		from ksa_leave_tickets.setup import install

		mobile_setup.take_over()
		install.fill_new_settings()
		mobile_setup.after_migrate()

	def test_settings_and_screens_move_and_new_settings_get_defaults(self):
		frappe.db.set_default(mobile_setup.LEGACY_PUBLISHED_KEY, '["KSA Ticket Request"]')
		with mock.patch.object(takeover, "is_installed", return_value=True):
			self.assertIn("ess_hub", takeover.legacy_status()[-1])
			self.migrate()
		s = frappe.get_doc(SETTINGS)
		self.assertEqual((s.app_title, s.primary_color, s.home_show_events, s.geofence_radius), ("Our Portal", "#123456", 0, 350))
		self.assertEqual((s.home_show_recent, s.tile_style, s.stale_in_hours), (1, "Unified", 16))
		self.assertEqual([r.builtin_key for r in s.modules][:2], ["payslips", "leave"])
		self.assertEqual([r.color for r in s.modules][:2], ["#111111", "#059669"])  # the first violet one is replaced
		# published by the old app before and removed there by HR: it does not come back
		self.assertNotIn("KSA Ticket Request", [r.reference_doctype for r in s.modules])
		self.assertIn("KSA Ticket Entitlement", [r.reference_doctype for r in s.modules])
		self.assertEqual(takeover.saved_values(self.OLD), {})

	def test_settings_that_were_never_saved_still_find_their_screens(self):
		"""Frappe 16 reads the rows of a table by the stored name of the settings record."""
		frappe.db.delete("Singles", {"doctype": SETTINGS, "field": "name"})
		with mock.patch.object(takeover, "is_installed", return_value=True):
			self.migrate()
		frappe.clear_document_cache(SETTINGS, SETTINGS)
		self.assertEqual(frappe.get_doc(SETTINGS).modules[0].builtin_key, "payslips")
		keys = frappe.get_all(mobile_setup.SCREENS, {"parenttype": SETTINGS, "builtin_key": "leave"})
		self.assertEqual(len(keys), 1)

	def test_a_first_install_next_to_the_old_app(self):
		"""Frappe saves the defaults of every settings screen before the app's own code runs."""
		for df in frappe.get_meta(SETTINGS).fields:
			if df.fieldname in self.fields and df.default:
				frappe.db.set_single_value(SETTINGS, df.fieldname, df.default)
		with mock.patch.object(takeover, "is_installed", return_value=True):
			self.migrate()
		s = frappe.get_doc(SETTINGS)
		self.assertEqual((s.app_title, s.geofence_radius, s.modules[0].builtin_key), ("Our Portal", 350, "payslips"))

	def test_the_old_screen_filled_again_changes_nothing(self):
		with mock.patch.object(takeover, "is_installed", return_value=True):
			self.migrate()
			frappe.db.delete("Singles", {"doctype": self.OLD})
			self.save_old("app_title", "ESS Hub")
			self.migrate()
		self.assertEqual(frappe.db.get_single_value(SETTINGS, "app_title"), "Our Portal")
		with mock.patch.object(takeover, "is_installed", return_value=False):
			mobile_setup.after_other_app_uninstall("another_app")
			self.assertTrue(takeover.saved_values(self.OLD))
			with mock.patch.object(frappe.db, "commit"):
				mobile_setup.after_other_app_uninstall("ess_hub")
			self.assertEqual(takeover.saved_values(self.OLD), {})
			self.assertEqual(takeover.legacy_status(), [])
		self.assertEqual(frappe.db.get_single_value(SETTINGS, "app_title"), "Our Portal")

	def test_doctypes_come_back_after_a_sync_of_the_old_app(self):
		with mock.patch.object(takeover, "import_file_by_path") as import_file:
			takeover.take_over_records(mobile_setup.MODULE)
			import_file.assert_not_called()
			frappe.db.set_value("DocType", mobile_setup.SCREENS, "module", "HR")
			takeover.take_over_records(mobile_setup.MODULE)
		self.assertEqual([c.args[0].rsplit("/", 1)[1] for c in import_file.call_args_list], ["ess_hub_module.json"])

	def test_calls_of_the_old_page_are_answered_here(self):
		import importlib
		import pkgutil

		from ksa_leave_tickets.ksa_mobile_app import api

		methods = set()
		for info in pkgutil.iter_modules(api.__path__):
			module = importlib.import_module(f"{api.__name__}.{info.name}")
			for name, fn in vars(module).items():
				if getattr(fn, "__module__", None) == module.__name__ and fn in frappe.whitelisted:
					methods.add(f"{info.name}.{name}")
		redirected = hooks.override_whitelisted_methods
		old = "ess_hub.api."
		self.assertEqual({k.removeprefix(old) for k in redirected if k.startswith(old)}, methods)
		for new in redirected.values():
			self.assertTrue(callable(frappe.get_attr(new)))


class TestWorkflowApprovals(BaseTestCase):
	"""Who sees which approval when several users share a workflow role.

	Frappe distributes workflow actions by role, so the app asks Frappe, per document, what
	the current user may do (role + transition condition + User Permissions + self-approval).
	"""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls._wipe()  # leftovers of an aborted earlier run must never leak into this one

		if not frappe.db.exists("Role", APPROVER_ROLE):
			frappe.get_doc({"doctype": "Role", "role_name": APPROVER_ROLE}).insert(ignore_permissions=True)
		if not frappe.db.exists("DocType", WF_DOCTYPE):
			frappe.get_doc(
				{
					"doctype": "DocType",
					"name": WF_DOCTYPE,
					"module": "HR",
					"custom": 1,
					"autoname": "hash",
					"fields": [
						{"fieldname": "employee", "label": "Employee", "fieldtype": "Link", "options": "Employee"},
						{"fieldname": "amount", "label": "Amount", "fieldtype": "Currency", "in_list_view": 1},
						{"fieldname": "workflow_state", "label": "State", "fieldtype": "Link", "options": "Workflow State"},
					],
					"permissions": [
						{"role": "Employee", "read": 1, "write": 1, "create": 1, "if_owner": 1},
						{"role": APPROVER_ROLE, "read": 1, "write": 1},
					],
				}
			).insert()

		for state, style in (("Draft", "Warning"), ("Awaiting Approval", "Info"), ("Approved", "Success"), ("Rejected", "Danger")):
			if not frappe.db.exists("Workflow State", state):
				frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": state, "style": style}).insert(ignore_permissions=True)
		for action in ("Send", "Approve", "Escalate", "Reject"):
			if not frappe.db.exists("Workflow Action Master", action):
				frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": action}).insert(ignore_permissions=True)

		if frappe.db.exists("Workflow", WF_NAME):
			frappe.delete_doc("Workflow", WF_NAME, force=True)
		frappe.get_doc(
			{
				"doctype": "Workflow",
				"workflow_name": WF_NAME,
				"document_type": WF_DOCTYPE,
				"is_active": 1,
				"workflow_state_field": "workflow_state",
				"states": [
					{"state": "Draft", "doc_status": "0", "allow_edit": "Employee"},
					{"state": "Awaiting Approval", "doc_status": "0", "allow_edit": APPROVER_ROLE},
					{"state": "Approved", "doc_status": "0", "allow_edit": APPROVER_ROLE},
					{"state": "Rejected", "doc_status": "0", "allow_edit": APPROVER_ROLE},
				],
				"transitions": [
					{"state": "Draft", "action": "Send", "next_state": "Awaiting Approval", "allowed": "Employee", "allow_self_approval": 1},
					{"state": "Awaiting Approval", "action": "Approve", "next_state": "Approved", "allowed": APPROVER_ROLE, "allow_self_approval": 0, "condition": "doc.amount <= 1000"},
					{"state": "Awaiting Approval", "action": "Escalate", "next_state": "Approved", "allowed": APPROVER_ROLE, "allow_self_approval": 0, "condition": "doc.amount > 1000"},
					{"state": "Awaiting Approval", "action": "Reject", "next_state": "Rejected", "allowed": APPROVER_ROLE, "allow_self_approval": 0},
				],
			}
		).insert(ignore_permissions=True)

		ensure_company()
		make_user(EMPLOYEE_USER, ["Employee"])
		make_user(OTHER_USER, ["Employee"])
		make_user(APPROVER_1, ["Employee", APPROVER_ROLE])
		make_user(APPROVER_2, ["Employee", APPROVER_ROLE])
		for email in (EMPLOYEE_USER, OTHER_USER, APPROVER_1, APPROVER_2):
			make_employee(email)
		frappe.clear_cache()

	@classmethod
	def _wipe(cls):
		"""Remove the throw-away workflow, DocType (rows + table) and User Permissions."""
		frappe.set_user("Administrator")
		users = [EMPLOYEE_USER, OTHER_USER, APPROVER_1, APPROVER_2]
		frappe.db.delete("User Permission", {"user": ["in", users]})
		if frappe.db.exists("Workflow", WF_NAME):
			frappe.delete_doc("Workflow", WF_NAME, force=True)
		if frappe.db.exists("DocType", WF_DOCTYPE):
			frappe.delete_doc("DocType", WF_DOCTYPE, force=True)
		if frappe.db.table_exists(WF_DOCTYPE):
			frappe.db.sql_ddl(f"drop table `tab{WF_DOCTYPE}`")
		frappe.db.commit()

	@classmethod
	def tearDownClass(cls):
		try:
			frappe.db.rollback()  # whatever the tests wrote must not be committed by the cleanup below
			cls._wipe()
		finally:
			super().tearDownClass()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local._ess_employee_cache = {}

	# helpers --------------------------------------------------------------
	def file(self, user, amount, send=True):
		from frappe.model.workflow import apply_workflow

		frappe.set_user(user)
		doc = frappe.get_doc(
			{"doctype": WF_DOCTYPE, "amount": amount, "employee": frappe.db.get_value("Employee", {"user_id": user})}
		).insert()
		if send:
			doc = apply_workflow(doc, "Send")
		return doc.name

	def inbox(self, user):
		frappe.set_user(user)
		frappe.local._ess_employee_cache = {}
		return {i["name"]: i for i in approvals.collect() if i["doctype"] == WF_DOCTYPE}

	# tests ----------------------------------------------------------------
	def test_only_people_with_the_role_see_it_and_all_of_them_do(self):
		name = self.file(EMPLOYEE_USER, 500)
		self.assertIn(name, self.inbox(APPROVER_1))
		self.assertIn(name, self.inbox(APPROVER_2))
		self.assertNotIn(name, self.inbox(OTHER_USER))  # a colleague without the role
		self.assertNotIn(name, self.inbox(EMPLOYEE_USER))  # not even the author

	def test_a_draft_is_not_an_approval(self):
		name = self.file(EMPLOYEE_USER, 500, send=False)
		for user in (EMPLOYEE_USER, APPROVER_1, APPROVER_2):
			self.assertNotIn(name, self.inbox(user))

	def test_transition_condition_decides_the_buttons(self):
		small = self.file(EMPLOYEE_USER, 300)
		big = self.file(EMPLOYEE_USER, 5000)
		inbox = self.inbox(APPROVER_1)
		self.assertEqual([a["action"] for a in inbox[small]["actions"]], ["Approve", "Reject"])
		self.assertEqual([a["action"] for a in inbox[big]["actions"]], ["Escalate", "Reject"])
		self.assertEqual({a["action"]: a["style"] for a in inbox[small]["actions"]}["Reject"], "Danger")

	def test_one_decision_clears_it_for_every_approver(self):
		name = self.file(EMPLOYEE_USER, 400)
		frappe.set_user(APPROVER_1)
		approvals.act(WF_DOCTYPE, name, "workflow", workflow_action="Approve")
		self.assertNotIn(name, self.inbox(APPROVER_1))
		self.assertNotIn(name, self.inbox(APPROVER_2))
		self.assertEqual(frappe.db.get_value(WF_DOCTYPE, name, "workflow_state"), "Approved")

	def test_nobody_approves_their_own_request(self):
		name = self.file(APPROVER_1, 200)
		self.assertNotIn(name, self.inbox(APPROVER_1))
		self.assertIn(name, self.inbox(APPROVER_2))
		frappe.set_user(APPROVER_1)
		with self.assertRaises(frappe.ValidationError):
			approvals.act(WF_DOCTYPE, name, "workflow", workflow_action="Approve")
		self.assertEqual(engine.get(WF_DOCTYPE, name)["transitions"], [])

	def test_user_permissions_hide_documents_from_an_approver(self):
		name = self.file(EMPLOYEE_USER, 250)
		restricted_to = frappe.db.get_value("Employee", {"user_id": APPROVER_2})
		frappe.get_doc(
			{"doctype": "User Permission", "user": APPROVER_2, "allow": "Employee", "for_value": restricted_to, "apply_to_all_doctypes": 1}
		).insert(ignore_permissions=True)
		frappe.clear_cache()
		self.assertNotIn(name, self.inbox(APPROVER_2))
		self.assertIn(name, self.inbox(APPROVER_1))

	def test_author_cannot_edit_after_sending(self):
		name = self.file(EMPLOYEE_USER, 100)
		frappe.set_user(EMPLOYEE_USER)
		self.assertFalse(engine.get(WF_DOCTYPE, name)["can_edit"])
		frappe.set_user("Administrator")
		frappe.get_doc("DocType", WF_DOCTYPE)  # sanity: still there
		from ksa_leave_tickets.ksa_mobile_app.utils import workflow_blocks_edit

		frappe.set_user(EMPLOYEE_USER)
		self.assertTrue(workflow_blocks_edit(frappe.get_doc(WF_DOCTYPE, name)))
		frappe.set_user(APPROVER_1)
		self.assertFalse(workflow_blocks_edit(frappe.get_doc(WF_DOCTYPE, name)))

	def test_a_state_editable_by_several_roles(self):
		"""Frappe keeps one state row per role that may edit it (Draft: Employee, HR User, ...).
		Any of those rows allows editing, and the state is listed once."""
		from ksa_leave_tickets.ksa_mobile_app.utils import workflow_blocks_edit

		name = self.file(EMPLOYEE_USER, 100)
		frappe.set_user("Administrator")
		wf = frappe.get_doc("Workflow", WF_NAME)
		wf.append("states", {"state": "Awaiting Approval", "doc_status": "0", "allow_edit": "Employee"})
		wf.save(ignore_permissions=True)
		frappe.clear_cache()
		try:
			states = [o["value"] for o in engine.meta(WF_DOCTYPE)["status_options"]]
			self.assertEqual(states.count("Awaiting Approval"), 1)
			frappe.set_user(EMPLOYEE_USER)
			self.assertFalse(workflow_blocks_edit(frappe.get_doc(WF_DOCTYPE, name)))
			frappe.set_user(OTHER_USER)
			self.assertFalse(workflow_blocks_edit(frappe.get_doc(WF_DOCTYPE, name)))  # has Employee too
		finally:
			frappe.set_user("Administrator")
			wf.reload()
			wf.set("states", [s for s in wf.states if not (s.state == "Awaiting Approval" and s.allow_edit == "Employee")])
			wf.save(ignore_permissions=True)
			frappe.clear_cache()

	def test_activity_tells_who_decided_and_when(self):
		name = self.file(EMPLOYEE_USER, 400)
		frappe.set_user(APPROVER_1)
		approvals.act(WF_DOCTYPE, name, "workflow", workflow_action="Approve")
		events = engine.get(WF_DOCTYPE, name)["activity"]
		self.assertEqual([e["kind"] for e in events], ["created", "status", "status"])
		self.assertEqual([e.get("state") for e in events[1:]], ["Awaiting Approval", "Approved"])
		self.assertTrue(events[2]["by"])  # the approver's name, not an id
		frappe.set_user("Administrator")
		# turning the timeline off removes it from the payload
		layout.save_layout(WF_DOCTYPE, {"timeline": 0})
		frappe.set_user(APPROVER_1)
		self.assertEqual(engine.get(WF_DOCTYPE, name)["activity"], [])

	def test_approver_may_open_the_documents_they_decide_on(self):
		name = self.file(EMPLOYEE_USER, 100)
		frappe.set_user(APPROVER_1)
		# the DocType is not published in the app: the workflow role is what grants access
		self.assertEqual(engine.get(WF_DOCTYPE, name)["doc"]["name"], name)
		frappe.set_user(OTHER_USER)
		with self.assertRaises(frappe.PermissionError):
			engine.get(WF_DOCTYPE, name)
