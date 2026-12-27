"""The sender of the app's alerts: chosen in KSA HR Settings, tab Email."""

import frappe
from frappe.utils import add_days, getdate, today

from ksa_leave_tickets import mail
from ksa_leave_tickets.contracts import daily
from ksa_leave_tickets.residency import alerts
from ksa_leave_tickets.tests.test_contracts import make_contract
from ksa_leave_tickets.tests.utils import BaseTestCase, as_in_production, ensure_basics, make_employee

SETTINGS = "KSA HR Settings"
HR, STAFF = "ksa.mail.hr@example.com", "ksa.mail.staff@example.com"
ADDRESS = "ksa.alerts@example.com"
NAME = "KSA Test Alerts"


class TestMail(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		ensure_basics()
		for user, role in ((HR, "HR Manager"), (STAFF, "Employee")):
			if not frappe.db.exists("User", user):
				frappe.get_doc(
					{"doctype": "User", "email": user, "first_name": user[:12], "send_welcome_email": 0, "roles": [{"role": role}]}
				).insert()
		if not frappe.db.exists(mail.ACCOUNT, NAME):
			# straight to the table: saving an account connects to its server
			account = frappe.get_doc(
				{"doctype": mail.ACCOUNT, "email_account_name": NAME, "name": NAME, "email_id": ADDRESS, "enable_outgoing": 1, "smtp_server": "localhost"}
			)
			account.db_insert()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_mail_test")
		self.settings(alert_email_account=NAME, contract_alert_email=1, contract_alert_days=60, residency_alert_email=1, iqama_alert_days=60, residency_alerted_on=None)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="ksa_mail_test")
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def settings(self, **values):
		frappe.db.set_single_value(SETTINGS, values)
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def sent(self, action):
		"""The emails ``action`` hands to Frappe."""
		out, before = [], frappe.sendmail
		frappe.sendmail = lambda **kw: out.append(frappe._dict(kw))
		try:
			action()
		finally:
			frappe.sendmail = before
		return out

	def test_both_alerts_leave_from_the_chosen_account(self):
		emp = make_employee("2024-01-01", ksa_nationality_group="Non-Saudi", ksa_iqama_expiry=add_days(today(), 10))
		make_contract(emp.name, start_date=getdate(add_days(today(), -300)), end_date=add_days(today(), 30))
		for action in (daily.send_alerts, alerts.send):
			emails = [m for m in self.sent(action) if m.recipients == [HR]]
			self.assertEqual([m.sender for m in emails], [f"{NAME} <{ADDRESS}>"])

	def test_without_a_working_choice_the_default_account_sends(self):
		self.settings(alert_email_account=None)
		self.assertIsNone(mail.sender())
		self.settings(alert_email_account=NAME)
		frappe.db.set_value(mail.ACCOUNT, NAME, "enable_outgoing", 0)
		self.assertIsNone(mail.sender())
		self.assertEqual(mail.status()["stopped"], NAME)

	def test_a_user_without_an_address_is_skipped(self):
		frappe.db.set_value("User", HR, "email", "")
		self.assertEqual(self.sent(lambda: mail.send(HR, "x", "y", error="z")), [])

	def test_an_hr_manager_chooses_and_tests_it(self):
		frappe.set_user(HR)
		self.assertIn((NAME, ADDRESS), [tuple(r) for r in mail.outgoing_accounts(mail.ACCOUNT, "KSA Test", "name", 0, 20, {})])
		status = mail.status()
		self.assertEqual(status["sender"], f"{NAME} <{ADDRESS}>")
		self.assertIn(HR, status["recipients"])
		emails = self.sent(mail.send_test)
		self.assertEqual([(m.recipients, m.sender, m.now) for m in emails], [([HR], f"{NAME} <{ADDRESS}>", True)])
		doc = frappe.get_doc(SETTINGS)
		doc.flags.mobile_only = True  # the accrual rules are not the point here
		doc.save()
		self.assertEqual(doc.alert_email_account, NAME)

	def test_the_reason_of_a_failure_is_shown(self):
		def fail(**kw):
			raise frappe.OutgoingEmailError("Invalid login <b>535</b>")

		before, frappe.sendmail = frappe.sendmail, fail
		try:
			frappe.set_user(HR)
			with self.assertRaises(frappe.ValidationError) as e:
				mail.send_test()
			self.assertIn("Invalid login 535", str(e.exception))
			mail.send(HR, "x", "y", error="KSA test: not sent")  # an alert never stops the daily job
		finally:
			frappe.sendmail = before

	def test_staff_cannot_use_it(self):
		frappe.set_user(STAFF)
		with as_in_production():
			for call in (mail.status, mail.send_test, lambda: mail.outgoing_accounts(mail.ACCOUNT, "", "name", 0, 20, {})):
				self.assertRaises(frappe.PermissionError, call)
