"""The flow chart on the first tab of KSA HR Settings: it says what the settings say, and every box opens
a place that exists."""

import re
from unittest.mock import patch

import frappe
from frappe.utils import add_days, today

from ksa_leave_tickets import ksa_law, settings_chart
from ksa_leave_tickets.accrual import calc
from ksa_leave_tickets.guide import TOPICS
from ksa_leave_tickets.insurance import NON_SAUDI, SAUDI, SAUDI_NEW
from ksa_leave_tickets.insurance.calc import get_settings, rate_on
from ksa_leave_tickets.ksa_end_of_service.award import BY_REASON
from ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_leave_salary_advance import (
	ksa_leave_salary_advance as advance,
)
from ksa_leave_tickets.tests.utils import (
	ANNUAL,
	COMPANY,
	BaseTestCase,
	assign_salary,
	ensure_basics,
	ensure_component,
	ensure_ticket_policy,
	make_employee,
)

SETTINGS = "KSA HR Settings"
HR, STAFF = "ksa.chart.hr@example.com", "ksa.chart.staff@example.com"


class TestSettingsChart(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		ensure_basics()
		for user, role in ((HR, "HR User"), (STAFF, "Employee")):
			if not frappe.db.exists("User", user):
				frappe.get_doc(
					{"doctype": "User", "email": user, "first_name": user[:12], "send_welcome_email": 0, "roles": [{"role": role}]}
				).insert()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_chart_test")
		self.settings(
			enabled=1, mode="Live", annual_leave_type=ANNUAL, accrual_timing="End of the Month",
			days_before_threshold=21, days_after_threshold=30, threshold_years=5, unpaid_method="Article 116", article_116_days=20,
		)  # fmt: skip

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="ksa_chart_test")
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def settings(self, **values):
		frappe.db.set_single_value(SETTINGS, values)
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def boxes(self, name):
		return next(p["boxes"] for p in settings_chart.get()["paths"] if p["name"] == name)

	def missing(self, name):
		return {m["text"]: m["field"] or m["route"] for b in self.boxes(name) for m in b["missing"]}

	def test_every_box_opens_a_place_that_exists(self):
		fields = {df.fieldname for df in frappe.get_meta(SETTINGS).fields}
		self.settings(enabled=0, annual_leave_type=None, gosi_component=None, gratuity_rule=None, leave_payout_component=None, advance_earning_component=None)
		chart = settings_chart.get()
		self.assertEqual([p["name"] for p in chart["paths"]], ["leave", "other", "salary", "tickets", "leaving", "alerts"])
		for path in chart["paths"]:
			self.assertIn(path["topic"], TOPICS)
			self.assertEqual(path["boxes"][-1]["kind"], "end")
			self.assertEqual(path["missing"], sum(len(b["missing"]) for b in path["boxes"]))
			for box in path["boxes"]:
				self.assertEqual(box["kind"] == "ask", bool(box.get("yes") and box.get("no")), box["title"])
				self.assertTrue(box["kind"] == "ask" or box["text"] or box["missing"], box["title"])
				self.assertTrue(all(m["field"] or m["route"] for m in box["missing"]))
				for place in (box, *box["missing"]):
					if place["field"]:
						self.assertIn(place["field"], fields)
					elif place["route"]:
						kind, name, *about = place["route"]
						self.assertTrue(frappe.db.exists("Report" if kind == "query-report" else "DocType", name), name)
						if kind == "Form":
							self.assertTrue(frappe.db.exists(name, about[0]))
		self.assertTrue(frappe.db.exists("DocType", chart["start"]["route"][1]))

	def test_annual_leave_says_what_the_settings_say(self):
		days, unpaid, timing, *_rest = self.boxes("leave")
		self.assertTrue(days["text"].startswith("21 days, then 30 after 5 years"), days["text"])
		self.assertIn("20 days", unpaid["yes"])
		self.assertEqual(timing["text"], "End of the Month")
		self.assertEqual(self.missing("leave"), {})

		said = {unpaid["yes"]}
		for method in calc.METHODS:
			self.settings(unpaid_method=method, unpaid_threshold_days=5)
			text = self.boxes("leave")[1]["yes"]
			self.assertEqual("5 " in text, method in (calc.THRESHOLD, calc.STOP_ABOVE), text)
			said.add(text)
		self.assertEqual(len(said), len(calc.METHODS))  # each method has words of its own

		self.settings(days_before_threshold=30, accrual_timing="Every Day", mode="Preview")
		days, _unpaid, timing, *_rest = self.boxes("leave")
		self.assertTrue(days["text"].startswith("30 days every year"), days["text"])
		self.assertEqual(timing["text"], "Every Day")
		self.assertEqual(list(self.missing("leave").values()), ["mode"])
		self.settings(enabled=0, annual_leave_type=None)
		self.assertEqual(sorted(self.missing("leave").values()), ["annual_leave_type", "enabled"])

	def test_salary_shows_the_rates_and_what_stops_it(self):
		_contract, _slip, saudi, net, advance, paid = self.boxes("salary")
		rates = {group: rate_on(group, today(), get_settings().gosi_rates) for group in (SAUDI, SAUDI_NEW, NON_SAUDI)}
		self.assertIn(f"{rates[SAUDI].employee_rate:g}%", saudi["yes"])
		self.assertIn(f"{rates[SAUDI_NEW].employee_rate:g}%", saudi["yes"])
		self.assertEqual(saudi["no"], "Nothing comes off a non-Saudi.")
		self.assertIn(f"{rates[SAUDI].employer_rate:g}% for a Saudi, {rates[NON_SAUDI].employer_rate:g}% for the others", net["text"])

		self.settings(payday=27, advance_on_approval="Every Annual Leave")
		*_others, advance_now, paid_now = self.boxes("salary")
		self.assertNotEqual(advance["yes"], advance_now["yes"])
		self.assertNotEqual(paid["text"], paid_now["text"])
		self.assertIn("27", paid_now["text"])

	def test_employees_without_a_salary_are_counted(self):
		employees = [make_employee(), make_employee()]
		without = lambda: int(re.search(r"\d+", self.boxes("salary")[0]["missing"][0]["text"])[0])  # noqa: E731
		before = without()
		assign_salary(employees[0].name)
		self.assertEqual(without(), before - 1)

	def test_gosi_component_that_nothing_deducts(self):
		component = "_KSA GOSI Chart"
		ensure_component(component, "KGCH", type="Deduction")
		self.settings(gosi_component=None)
		self.assertIn("gosi_component", self.missing("salary").values())
		self.settings(gosi_component=component, gosi_deduct="Already in My Salary Structure")
		self.assertNotIn("gosi_component", self.missing("salary").values())
		self.assertIn("gosi_deduct", self.missing("salary").values())
		self.settings(gosi_deduct="Add It Automatically")
		missing = self.missing("salary")
		self.assertNotIn("gosi_deduct", missing.values())
		self.assertIn(["Form", "Salary Component", component], missing.values())  # it has no account

	def test_the_payroll_payable_account_and_its_type(self):
		def said(*companies):
			staff = [frappe._dict(company=c) for c in companies]
			found = settings_chart.advance_missing(frappe.get_cached_doc(SETTINGS), staff)
			return {m["text"]: m["route"] for m in found if m and m["text"].startswith("Whole month")}

		account = frappe.db.get_value("Company", COMPANY, "default_payroll_payable_account")
		wanted = advance.payable_account_type()
		for kind, text in (("Payable", "must be Payable."), ("", "must be empty.")):  # HRMS 16, HRMS 15
			with patch.object(advance, "payable_account_type", lambda kind=kind: kind):
				frappe.db.set_value("Account", account, "account_type", kind)
				self.assertEqual(said(COMPANY), {})  # right type
				frappe.db.set_value("Account", account, "account_type", "" if kind else "Payable")
				self.assertEqual(said(COMPANY), {f"Whole month: the Account Type of {account} {text}": ["Form", "Account", account]})
				self.assertEqual(said(), {})  # a company without employees doesn't count

		make_employee()  # and on the chart itself, with the rule of the HRMS that is installed
		frappe.db.set_value("Account", account, "account_type", "" if wanted else "Payable")
		self.assertTrue([route for route in self.missing("salary").values() if route[:2] == ["Form", "Account"]])

		frappe.db.set_value("Company", COMPANY, "default_payroll_payable_account", None)  # no account: the company is opened
		self.assertEqual(list(said(COMPANY).values()), [["Form", "Company", COMPANY]])

	def test_the_account_on_the_salary_of_an_employee(self):
		"""A salary keeps the account it was made with, so the one of the company can be right and the payroll refused."""
		right = advance.payable_account_type()
		wrong = "" if right else "Payable"
		company = frappe.db.get_value("Company", COMPANY, "default_payroll_payable_account")
		frappe.db.set_value("Account", company, "account_type", right)
		own = frappe.copy_doc(frappe.get_doc("Account", company))
		own.update({"account_name": "_KSA Chart Payable", "account_type": wrong})
		own.insert()
		employee = make_employee()

		def salary(from_date, account):
			name = assign_salary(employee.name, from_date=from_date).name
			frappe.db.set_value("Salary Structure Assignment", name, "payroll_payable_account", account)

		def opened():
			staff = frappe.get_all("Employee", filters={"name": employee.name, "status": "Active"}, fields=["name", "company"])
			found = settings_chart.advance_missing(frappe.get_cached_doc(SETTINGS), staff)
			return [m["route"] for m in found if m and m["text"].startswith("Whole month")]

		self.assertEqual(opened(), [])  # no salary yet
		salary("2025-01-01", own.name)
		self.assertEqual(opened(), [["Form", "Account", own.name]])
		frappe.db.set_value("Employee", employee.name, "status", "Left")
		self.assertEqual(opened(), [])
		frappe.db.set_value("Employee", employee.name, "status", "Active")
		salary("2025-06-01", company)  # only the salary of today counts, not an older one
		self.assertEqual(opened(), [])
		salary(add_days(today(), 30), own.name)  # nor one that has not started
		self.assertEqual(opened(), [])
		frappe.db.set_value("Account", company, "account_type", wrong)  # named once, though the company and the salary have it
		self.assertEqual(opened(), [["Form", "Account", company]])

	def test_tickets_follow_the_policies(self):
		policy = ensure_ticket_policy("_KSA Chart Tickets").name
		frappe.db.set_value("KSA Ticket Policy", {"disabled": 0}, "disabled", 1)
		self.assertEqual(list(self.missing("tickets").values()), [["List", "KSA Ticket Policy"]])
		frappe.db.set_value("KSA Ticket Policy", policy, {"disabled": 0, "cycle_years": 2, "validity_months": 18, "requires_leave": 1, "allow_cash_in_lieu": 0})
		name, due, asked, booked, _ledger = self.boxes("tickets")
		self.assertEqual((name["text"], name["missing"]), ("_KSA Chart Tickets", []))
		self.assertEqual(re.findall(r"\d+", due["text"]), ["2", "18"])
		self.assertIn("annual leave", asked["yes"])
		frappe.db.set_value("KSA Ticket Policy", policy, {"requires_leave": 0, "allow_cash_in_lieu": 1, "cycle_years": 1})
		_name, due, asked_now, booked_now, _ledger = self.boxes("tickets")
		self.assertEqual(re.findall(r"\d+", due["text"]), ["18"])
		self.assertNotEqual(asked["yes"], asked_now["yes"])
		self.assertNotEqual(booked["title"], booked_now["title"])

	def test_end_of_service_follows_the_reason(self):
		self.settings(award_when_leaving="Always the Full Award")
		full = self.boxes("leaving")[1]["yes"]
		doc = frappe.get_doc(SETTINGS)
		doc.award_when_leaving = BY_REASON
		doc.set("award_steps", [{"condition": c, "years": y, "share": s} for c, y, s in ksa_law.ARTICLE_85])
		doc.set("leaving_reasons", [{"reason": str(reason), "award": award} for reason, award in ksa_law.LEAVING_REASONS])
		with patch.object(frappe, "get_cached_doc", return_value=doc):
			resigned = settings_chart.end_of_service(doc)[1]
		self.assertNotEqual(resigned["yes"], full)
		self.assertEqual(len(resigned["yes"].split("\n")), len(ksa_law.ARTICLE_85))
		self.assertIn("Dismissed for cause", resigned["no"])

	def test_alerts_show_only_the_days_in_use(self):
		self.settings(iqama_alert_days=45, passport_alert_days=0, contract_alert_email=0, residency_alert_email=0)
		_night, soon, alert, _renewal = self.boxes("alerts")
		self.assertIn("Iqama 45", soon["yes"])
		self.assertNotIn("Passport", soon["yes"])
		self.assertEqual((alert["text"], alert["missing"]), ("Inside the system", []))
		self.settings(contract_alert_email=1)
		with patch("ksa_leave_tickets.mail.can_send", return_value=False):
			self.assertEqual(self.missing("alerts"), {"No account sends email yet.": "alert_email_account"})

	def test_arabic_and_permission(self):
		with patch.object(frappe.local, "lang", "ar"):
			chart = settings_chart.get()
			for path in chart["paths"]:
				for text in (path["title"], *(b["title"] for b in path["boxes"]), *(b[k] for b in path["boxes"] for k in ("yes", "no") if k in b)):
					self.assertNotRegex(text, "[A-Za-z]{3}")
		frappe.set_user(HR)
		self.assertTrue(settings_chart.get()["paths"])
		frappe.set_user(STAFF)
		self.assertRaises(frappe.PermissionError, settings_chart.get)
