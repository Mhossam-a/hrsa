"""My Page: what an employee sees of their own, what HR can open, and where each request stands."""

from types import SimpleNamespace

import frappe
from frappe.utils import add_days, add_months, getdate, today

from ksa_leave_tickets.ksa_mobile_app.setup import seed_default_modules
from ksa_leave_tickets.ksa_my_page import api, requests, setup
from ksa_leave_tickets.ksa_my_page.requests import APPROVED, CANCELLED, DRAFT, REJECTED, WAITING, state_of
from ksa_leave_tickets.setup.install import ensure_ticket_workflow
from ksa_leave_tickets.tests.test_contracts import make_contract
from ksa_leave_tickets.tests.utils import (
	ANNUAL,
	COMPANY,
	DESTINATION,
	STRUCTURE,
	BaseTestCase,
	assign_salary,
	configure,
	ensure_basics,
	ensure_ticket_policy,
	make_employee,
	make_leave,
)

SETTINGS = "KSA HR Settings"
ME, OTHER, HR, HR_ALONE = (f"my.page.{n}@example.com" for n in ("me", "other", "hr", "alone"))
TODAY = getdate(today())
POLICY = "_KSA My Page Tickets"


def make_user(email, roles, **values):
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{"doctype": "User", "email": email, "first_name": email.split("@")[0], "send_welcome_email": 0, "user_type": "System User"}
		).insert(ignore_permissions=True)
	user = frappe.get_doc("User", email)
	user.set("roles", [{"role": r} for r in roles])
	user.update({"default_workspace": None, "default_app": None, **values})
	user.save(ignore_permissions=True)
	return email


class TestMyPage(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		ensure_basics()
		configure()
		settings = frappe.get_doc(SETTINGS)  # the recommended screens, whatever HR chose on this site
		settings.set("modules", [])
		for doctype, create in (("KSA Ticket Request", 1), ("KSA Leave Accrual Log", 0)):
			settings.append(
				"modules",
				{"module_type": "DocType", "reference_doctype": doctype, "label": doctype, "enabled": 1, "allow_create": create, "group_name": "Requests"},
			)
		settings.save()
		seed_default_modules(only_missing=True)
		ensure_ticket_workflow()
		ensure_ticket_policy(POLICY)
		make_user(ME, ["Employee"])
		make_user(OTHER, ["Employee"])
		make_user(HR, ["Employee", "HR User"])
		make_user(HR_ALONE, ["HR Manager"])
		cls.emp = make_employee(
			"2023-03-10", user_id=ME, ksa_ticket_policy=POLICY, ksa_ticket_destination=DESTINATION
		).name
		cls.other = make_employee("2025-01-01", user_id=OTHER).name
		# with "Create User Permission" HR would see only their own record, everywhere in the system
		cls.hr = make_employee("2025-01-01", user_id=HR, create_user_permission=0).name
		assign_salary(cls.emp, base=8000)
		assign_salary(cls.other, base=7000)

	@classmethod
	def tearDownClass(cls):
		try:
			frappe.db.rollback()
			super().tearDownClass()
		finally:
			frappe.clear_cache()

	def setUp(self):
		self.login("Administrator")
		frappe.db.savepoint("my_page_test")

	def tearDown(self):
		self.login("Administrator")
		frappe.db.rollback(save_point="my_page_test")
		frappe.clear_cache(user=HR)  # a rolled-back User Permission
		frappe.clear_document_cache(SETTINGS, SETTINGS)
		frappe.clear_document_cache("System Settings", "System Settings")

	def login(self, user):
		frappe.set_user(user)
		frappe.local._ess_employee_cache = {}

	def page(self, user=ME, employee=None):
		self.login(user)
		return api.get(employee)

	def allocate(self, days=30):
		doc = frappe.get_doc(
			{
				"doctype": "Leave Allocation",
				"employee": self.emp,
				"leave_type": ANNUAL,
				"from_date": add_months(TODAY, -6),
				"to_date": add_days(add_months(TODAY, 6), -1),
				"new_leaves_allocated": days,
			}
		).insert()
		doc.submit()

	# --------------------------------------------------------------------------- whose page

	def test_an_employee_opens_only_their_own_page(self):
		page = self.page()
		self.assertEqual((page["employee"]["name"], page["own"], page["can_choose"]), (self.emp, True, False))
		self.assertEqual(self.page(employee=self.emp)["own"], True)
		with self.assertRaises(frappe.PermissionError):
			self.page(employee=self.other)

	def test_hr_opens_the_page_of_any_employee(self):
		page = self.page(HR, self.emp)
		self.assertEqual((page["employee"]["name"], page["own"], page["can_choose"], page["has_own"]), (self.emp, False, True, True))
		self.assertIsNone(page["approvals"])
		self.assertEqual(self.page(HR)["employee"]["name"], self.hr)

	def test_a_user_without_an_employee_record_gets_a_message_not_an_error(self):
		page = self.page(HR_ALONE)
		self.assertEqual((page["employee"], page["can_choose"]), (None, True))
		self.assertFalse(self.page(HR_ALONE, self.emp)["has_own"])

	def test_hr_limited_to_one_company_cannot_open_the_others(self):
		frappe.get_doc({"doctype": "User Permission", "user": HR, "allow": "Employee", "for_value": self.hr}).insert()
		with self.assertRaises(frappe.PermissionError):
			self.page(HR, self.emp)

	# ------------------------------------------------------------------------------ the cards

	def test_the_length_of_service(self):
		page = api.person(frappe._dict(name=self.emp, employee_name="A", date_of_joining=add_days(add_months(TODAY, -27), -1)))
		self.assertEqual((page["service_years"], page["service_months"]), (2, 3))
		page = api.person(frappe._dict(name=self.emp, employee_name="A", date_of_joining=add_days(TODAY, 5)))
		self.assertEqual((page["service_years"], page["service_months"]), (0, 0))

	def test_leave_balance_the_annual_leave_first_and_the_next_leave(self):
		self.allocate(30)
		make_leave(self.emp, add_days(TODAY, 10), add_days(TODAY, 14), ANNUAL)
		card = self.page()["leave"]
		self.assertEqual(card["balances"][0]["leave_type"], ANNUAL)
		self.assertEqual((card["balances"][0]["total"], card["balances"][0]["remaining"]), (30, 25))
		self.assertEqual(card["coming"]["in_days"], 10)
		self.assertIn("21", card["rate"])

	def test_tickets_ready_and_the_next_one(self):
		card = self.page()["tickets"]
		self.assertEqual(card["ready"], [])
		self.assertEqual(getdate(card["next_due"]).strftime("%m-%d"), "03-10")
		self.assertTrue(TODAY < getdate(card["next_due"]) <= getdate(add_months(TODAY, 12)))
		self.login("Administrator")
		from ksa_leave_tickets.tickets.entitlements import create_entitlement

		emp = frappe.db.get_value(
			"Employee", self.emp, ["name", "company", "date_of_joining", "ksa_ticket_destination"], as_dict=True
		)
		create_entitlement(emp, frappe.get_doc("KSA Ticket Policy", POLICY), 90, add_days(TODAY, -1), frappe._dict(created=0, missing_fares=0, missing_destination=0))
		card = self.page()["tickets"]
		self.assertEqual(len(card["ready"]), 1)
		self.assertIsNone(self.page(OTHER)["tickets"])

	def test_the_next_ticket_follows_the_cycle_and_the_start_of_the_policy(self):
		policy = frappe._dict(cycle_years=2, generate_from="2020-01-01")
		self.assertEqual(api.next_due(getdate("2023-03-10"), policy, getdate("2025-03-10")), getdate("2027-03-10"))
		self.assertEqual(api.next_due(getdate("2023-03-10"), policy, getdate("2025-03-09")), getdate("2025-03-10"))
		policy.generate_from = "2028-01-01"
		self.assertEqual(api.next_due(getdate("2023-03-10"), policy, getdate("2025-03-09")), getdate("2029-03-10"))
		self.assertEqual(api.next_due(getdate("2025-02-01"), policy, getdate("2025-03-09")), getdate("2029-02-01"))

	def test_the_contract_and_its_renewal(self):
		self.assertIsNone(self.page()["contract"])
		self.login("Administrator")
		start = add_months(TODAY, -6)
		first = make_contract(self.emp, start_date=start, salary_structure=STRUCTURE, base=8000)
		card = self.page()["contract"]
		self.assertEqual((card["start"], card["end"]), (str(getdate(start)), str(getdate(first.end_date))))
		self.assertEqual(card["days_left"], (getdate(first.end_date) - TODAY).days)
		self.login("Administrator")
		make_contract(
			self.emp,
			start_date=add_days(first.end_date, 1),
			contract_action="Renewal",
			previous_contract=first.name,
			salary_structure=STRUCTURE,
			base=8000,
		)
		card = self.page()["contract"]
		self.assertEqual(card["end"], str(getdate(first.end_date)))
		self.assertGreater(getdate(card["renewed_until"]), getdate(first.end_date))

	def test_without_a_contract_the_end_date_of_the_employee(self):
		frappe.db.set_value("Employee", self.emp, "contract_end_date", add_days(TODAY, 40))
		self.assertEqual(self.page()["contract"]["days_left"], 40)

	def test_the_documents_that_end_first_come_first(self):
		self.assertEqual(self.page()["documents"], [])
		frappe.db.set_value("Employee", self.emp, {"ksa_iqama_expiry": add_days(TODAY, 100), "ksa_medical_expiry": add_days(TODAY, 20)})
		self.assertEqual([(r["label"], r["days_left"], r["state"]) for r in self.page()["documents"]], [("Medical Insurance", 20, "Expires Soon"), ("Iqama", 100, "Valid")])

	def test_the_salary_is_shown_to_its_owner_and_can_be_switched_off(self):
		self.assertEqual(self.page()["salary"]["base"], 8000)
		frappe.db.set_single_value(SETTINGS, "my_page_salary", 0)
		frappe.clear_document_cache(SETTINGS, SETTINGS)
		self.assertIsNone(self.page()["salary"])

	def test_hr_sees_the_salary_only_with_permission_on_salaries(self):
		self.assertEqual(self.page(HR, self.emp)["salary"]["base"], 8000)
		can, api.can = api.can, lambda doctype, *args: False if doctype == "Salary Structure Assignment" else can(doctype, *args)
		try:
			self.assertNotIn("base", self.page(HR, self.emp)["salary"] or {})
		finally:
			api.can = can

	def test_one_broken_part_does_not_break_the_page(self):
		real, api.leave_card = api.leave_card, lambda emp: 1 / 0
		try:
			page = self.page()
		finally:
			api.leave_card = real
		self.assertIsNone(page["leave"])
		self.assertEqual(page["salary"]["base"], 8000)

	# ------------------------------------------------------------------------------- requests

	def test_the_types_are_the_screens_of_the_mobile_app(self):
		page = self.page()
		types = [a["doctype"] for a in page["actions"]]
		self.assertEqual(types[0], "Leave Application")
		self.assertIn("KSA Ticket Request", types)
		self.assertNotIn("KSA Leave Accrual Log", types)  # shown in the app, but nothing to ask for
		self.assertIn("Finance", {a["group"] for a in page["actions"]})
		self.login("Administrator")
		settings = frappe.get_doc(SETTINGS)
		for row in settings.modules:
			if row.reference_doctype == "KSA Ticket Request":
				row.enabled = 0
		settings.save()
		self.assertNotIn("KSA Ticket Request", [a["doctype"] for a in self.page()["actions"]])

	def test_my_requests_and_who_has_them(self):
		self.allocate(30)
		frappe.db.set_value("Employee", self.emp, "leave_approver", HR_ALONE)
		self.login(ME)
		doc = frappe.get_doc(
			{
				"doctype": "Leave Application",
				"employee": self.emp,
				"leave_type": ANNUAL,
				"from_date": add_days(TODAY, 5),
				"to_date": add_days(TODAY, 6),
				"company": COMPANY,
				"status": "Open",
				"leave_approver": HR_ALONE,
			}
		)
		doc.flags.ignore_permissions = True
		doc.insert()
		(row,) = self.page()["requests"]
		self.assertEqual((row["name"], row["state"]), (doc.name, WAITING))
		self.assertEqual(row["waiting_for"], frappe.db.get_value("User", HR_ALONE, "full_name"))
		self.assertIn("2", row["summary"])
		self.assertEqual(self.page(OTHER)["requests"], [])
		self.assertEqual([r["name"] for r in self.page(HR, self.emp)["requests"]], [doc.name])
		self.login("Administrator")
		doc.reload()
		doc.status = "Rejected"
		doc.submit()
		self.assertEqual(self.page()["requests"][0]["state"], REJECTED)

	def test_the_state_of_any_document(self):
		row = lambda docstatus: frappe._dict(docstatus=docstatus)  # noqa: E731
		plain = [
			(0, "Open", WAITING),
			(0, "Draft", WAITING),
			(1, "Approved", APPROVED),
			(1, "Rejected", REJECTED),
			(1, "Unpaid", APPROVED),
			(2, "Cancelled", CANCELLED),
			(0, "Resolved", APPROVED),
			(0, None, WAITING),
			(1, None, APPROVED),
		]
		for docstatus, value, expected in plain:
			self.assertEqual(state_of(row(docstatus), value, None, {}), expected, value)
		workflow = frappe.get_doc("Workflow", {"document_type": "KSA Ticket Request", "is_active": 1})
		styles = {"Rejected": "Danger", "Issued": "Success"}
		for docstatus, value, expected in [
			(0, "Draft", DRAFT),
			(0, "Pending Approval", WAITING),
			(1, "Approved", APPROVED),
			(0, "Rejected", REJECTED),
			(1, "Issued", APPROVED),
			(2, "Cancelled", CANCELLED),
		]:
			self.assertEqual(state_of(row(docstatus), value, workflow, styles), expected, value)
		who = requests.waiting_for(WAITING, frappe._dict(), "Pending Approval", None, workflow)
		self.assertEqual(who, frappe._("HR Manager"))

	def test_dates_in_a_summary_are_not_repeated(self):
		meta = frappe.get_meta("Attendance Request")
		row = frappe._dict(from_date=TODAY, to_date=TODAY, reason="On Duty")
		text = requests.summary(meta, row, ["from_date", "to_date", "reason"])
		self.assertEqual(text.count(requests.day(TODAY)), 1)
		row.to_date = getdate(add_days(TODAY, 3))
		text = requests.summary(meta, row, ["from_date", "to_date", "reason"])
		self.assertEqual((text.count(requests.day(TODAY)), text.count(requests.day(row.to_date))), (1, 1))

	# --------------------------------------------------------------------- opening it by itself

	def test_it_opens_after_sign_in_only_for_plain_employees(self):
		self.assertTrue(setup.opens_first(ME))
		self.assertFalse(setup.opens_first(HR))
		self.assertFalse(setup.opens_first(HR_ALONE))
		self.assertFalse(setup.opens_first("Administrator"))
		make_user(ME, ["Employee", "Leave Approver"])
		self.assertTrue(setup.opens_first(ME))
		make_user(ME, ["Employee", "Accounts User"])
		self.assertFalse(setup.opens_first(ME))

	def test_a_start_page_of_their_own_wins_and_so_does_the_setting(self):
		make_user(ME, ["Employee"], default_workspace="KSA Leave Tickets")
		self.assertFalse(setup.opens_first(ME))
		make_user(ME, ["Employee"])
		frappe.db.set_single_value(SETTINGS, "my_page_after_login", 0)
		self.assertFalse(setup.opens_first(ME))

	def test_the_page_each_version_lands_on(self):
		v15 = SimpleNamespace(user=ME, info=frappe._dict(user_type="System User", default_workspace=None))
		setup.on_session_creation(v15)
		self.assertEqual(v15.info.default_workspace, "My Page")
		frappe.local.flags.home_page = None
		setup.on_session_creation(SimpleNamespace(user=ME, info=frappe._dict(user_type="System User")))
		self.assertEqual(frappe.local.flags.home_page, "/desk/my-page")
		frappe.local.flags.home_page = None
		setup.on_session_creation(SimpleNamespace(user=HR, info=frappe._dict(user_type="System User")))
		self.assertIsNone(frappe.local.flags.home_page)
		setup.on_session_creation(SimpleNamespace(user=ME))  # a session made without a sign-in form

	def test_the_desk_opens_it_too(self):
		self.login(ME)
		boot = frappe._dict(user=frappe._dict())
		setup.boot_session(boot)
		self.assertEqual(boot.user.default_workspace["name"], "My Page")
		self.login(HR)
		boot = frappe._dict(user=frappe._dict())
		setup.boot_session(boot)
		self.assertNotIn("default_workspace", boot.user)

	def test_the_workspace_is_listed_for_an_employee(self):
		self.login(ME)
		from frappe.desk import desktop

		listed = getattr(desktop, "get_workspace_sidebar_items", None) or desktop.get_workspaces
		found = listed()
		pages = found["pages"] if isinstance(found, dict) and "pages" in found else found
		self.assertIn("My Page", [p["name"] for p in pages])
		self.assertTrue(frappe.has_permission("Custom HTML Block", "read", "KSA My Page"))
