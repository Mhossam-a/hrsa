"""Minimum service before annual leave, and the end-of-service leave settlement (Article 111)."""

from unittest.mock import patch

import frappe
from frappe.utils import flt, format_date

from ksa_leave_tickets.accrual import engine
from ksa_leave_tickets.ksa_leave_tickets.report.ksa_leave_liability.ksa_leave_liability import get_data
from ksa_leave_tickets.tests.utils import (
	ANNUAL,
	COMPANY,
	LWP,
	BaseTestCase,
	assign_salary,
	configure,
	ensure_basics,
	ensure_component,
	ensure_structure,
	make_employee,
	make_leave,
)

SETTLEMENT = "KSA Leave Settlement"
PAYOUT = "_KSA Leave Payout"


def allocate(employee, from_date="2026-01-01", days=21):
	doc = frappe.get_doc(
		{
			"doctype": "Leave Allocation",
			"employee": employee,
			"leave_type": ANNUAL,
			"from_date": from_date,
			"to_date": "2026-12-31",
			"new_leaves_allocated": days,
		}
	).insert()
	doc.submit()


def draft_leave(employee, from_date, to_date, leave_type=ANNUAL):
	return frappe.get_doc(
		{
			"doctype": "Leave Application",
			"employee": employee,
			"leave_type": leave_type,
			"from_date": from_date,
			"to_date": to_date,
			"posting_date": from_date,
			"company": COMPANY,
			"status": "Open",
		}
	).insert()


class LeaveUseCase(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()
		ensure_structure()
		ensure_component(PAYOUT, "_KLP", depends_on_payment_days=0)

	def setUp(self):
		frappe.set_user("Administrator")
		self.no_commit = patch.object(frappe.db, "commit", lambda *a, **k: None)
		self.no_commit.start()
		frappe.db.savepoint("ksa_use_test")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="ksa_use_test")
		self.no_commit.stop()
		frappe.clear_document_cache(engine.SETTINGS, engine.SETTINGS)
		frappe.local.message_log = []


class TestMinimumService(LeaveUseCase):
	def setUp(self):
		super().setUp()
		self.emp = make_employee("2026-03-15")
		allocate(self.emp.name, from_date="2026-03-15")
		self.employee_only = patch("ksa_leave_tickets.accrual.usage.can_override", return_value=False)

	def test_default_has_no_limit(self):
		configure(min_service_months=0)
		with self.employee_only:
			draft_leave(self.emp.name, "2026-03-20", "2026-03-22")

	def test_annual_leave_waits_for_the_months(self):
		configure(min_service_months=3)
		with self.employee_only:
			with self.assertRaisesRegex(frappe.ValidationError, "3 months of service"):
				draft_leave(self.emp.name, "2026-06-10", "2026-06-12")
			draft_leave(self.emp.name, "2026-06-15", "2026-06-16")  # exactly 3 months: allowed
			draft_leave(self.emp.name, "2026-04-01", "2026-04-02", leave_type=LWP)  # other leave types: no limit

	def test_service_start_date_counts(self):
		frappe.db.set_value("Employee", self.emp.name, "ksa_service_start_date", "2025-01-01")
		configure(min_service_months=3)
		with self.employee_only:
			draft_leave(self.emp.name, "2026-04-01", "2026-04-02")

	def test_hr_manager_exception_can_still_be_approved(self):
		configure(min_service_months=3)
		frappe.local.message_log = []
		leave = draft_leave(self.emp.name, "2026-04-01", "2026-04-02")  # as Administrator: a warning only
		self.assertIn("exception", str(frappe.local.message_log))
		with self.employee_only:  # the approver is not an HR Manager; the dates didn't change
			leave.status = "Approved"
			leave.submit()
		self.assertEqual(leave.docstatus, 1)

		other = draft_leave(self.emp.name, "2026-04-20", "2026-04-21")
		with self.employee_only, self.assertRaisesRegex(frappe.ValidationError, "months of service"):
			other.from_date = "2026-04-19"  # moving the start checks the rule again
			other.save()


class TestLeaveSettlement(LeaveUseCase):
	def setUp(self):
		super().setUp()
		self.emp = make_employee("2015-01-01")  # 2.5 days a month
		assign_salary(self.emp.name, base=9000)  # daily wage 300
		configure(leave_payout_component=PAYOUT)
		engine.run_accrual(as_of="2026-05-05", employees=[self.emp.name], commit=False)  # posts Jan to Apr
		frappe.db.set_value("Employee", self.emp.name, "relieving_date", "2026-06-15")

	def settlement(self, **values):
		return frappe.get_doc({"doctype": SETTLEMENT, "employee": self.emp.name, **values}).insert()

	def test_balance_plus_unposted_accrual_is_paid(self):
		doc = self.settlement()
		self.assertEqual(doc.posted_balance, 10)  # January to April, posted
		self.assertEqual(doc.pending_days, 3.75)  # May 2.5 + 15 days of June 1.25, not posted yet
		self.assertEqual(doc.days_to_pay, 13.75)
		self.assertEqual((doc.monthly_wage, doc.daily_wage, doc.amount), (9000, 300, 4125))
		self.assertEqual((str(doc.payroll_date), doc.salary_component), ("2026-06-15", PAYOUT))
		self.assertIn("2026-05: +2.5", doc.breakdown)
		self.assertIn(f"Balance on {format_date('2026-06-15')}", doc.breakdown)

		doc.submit()
		add = frappe.get_doc("Additional Salary", doc.additional_salary)
		self.assertEqual((add.docstatus, add.employee, add.salary_component), (1, self.emp.name, PAYOUT))
		self.assertEqual((flt(add.amount), str(add.payroll_date)), (4125, "2026-06-15"))
		self.assertEqual((add.ref_doctype, add.ref_docname), (SETTLEMENT, doc.name))

		doc.cancel()
		self.assertEqual(frappe.db.get_value("Additional Salary", add.name, "docstatus"), 2)

		amended = frappe.copy_doc(doc, ignore_no_copy=False)  # what the Amend button does
		amended.amended_from = doc.name
		amended.docstatus = 0
		amended.insert()
		amended.submit()
		self.assertNotEqual(amended.additional_salary, add.name)
		self.assertEqual(frappe.db.get_value("Additional Salary", amended.additional_salary, "docstatus"), 1)

	def test_a_year_that_is_in_the_balance_is_paid_once(self):
		"""The allocation of a policy holds the year, so the months the accrual skips are not paid on top."""
		for policy in ("KSA-TEST-LPA", None):
			with self.subTest(policy=policy):
				emp = make_employee("2020-01-01", relieving_date="2026-06-15")
				allocate(emp.name, days=12)
				frappe.db.set_value("Leave Allocation", {"employee": emp.name}, "leave_policy_assignment", policy)
				doc = frappe.get_doc({"doctype": SETTLEMENT, "employee": emp.name}).insert()
				self.assertEqual((doc.posted_balance, doc.pending_days, doc.days_to_pay), (12, 0, 12))
				self.assertIn(policy or "made by hand", doc.breakdown)

		doc.delete()
		configure(leave_payout_component=PAYOUT, accept_existing_allocations=1)  # HR says it is an opening balance
		doc = frappe.get_doc({"doctype": SETTLEMENT, "employee": emp.name}).insert()
		self.assertEqual((doc.posted_balance, doc.pending_days), (12, 13.75))

	def test_no_more_annual_leave_after_settlement(self):
		doc = self.settlement()
		doc.submit()
		with self.assertRaisesRegex(frappe.ValidationError, "paid in cash"):
			make_leave(self.emp.name, "2026-06-01", "2026-06-03", leave_type=ANNUAL)
		make_leave(self.emp.name, "2026-06-01", "2026-06-03", leave_type=LWP)  # other types are fine

	def test_liability_report_leaves_settled_employee_out(self):
		filters = frappe._dict(company=COMPANY, as_on="2026-05-31")
		self.assertIn(self.emp.name, [r["employee"] for r in get_data(filters, ANNUAL)])
		self.settlement().submit()
		self.assertNotIn(self.emp.name, [r["employee"] for r in get_data(filters, ANNUAL)])

	def test_preview_mode_uses_the_hrms_balance_only(self):
		configure(mode="Preview", leave_payout_component=PAYOUT)
		doc = self.settlement()
		self.assertEqual((doc.posted_balance, doc.pending_days, doc.days_to_pay), (10, 0, 10))
		self.assertIn("not live", doc.breakdown)

	def test_manual_wage(self):
		doc = self.settlement(wage_basis="Manual", monthly_wage=12000)
		self.assertEqual((doc.daily_wage, doc.amount, doc.wage_source), (400, 5500, "Entered manually"))

	def test_wage_basis_from_settings(self):
		configure(leave_payout_component=PAYOUT, settlement_wage_basis="Last Salary Slip Gross")
		doc = self.settlement()
		self.assertEqual((doc.wage_basis, doc.monthly_wage, doc.amount), ("Last Salary Slip Gross", 0, 0))
		self.assertEqual(doc.wage_source, "No submitted Salary Slip")
		with self.assertRaisesRegex(frappe.ValidationError, "amount is zero"):
			doc.submit()

	def test_relieving_date_after_the_last_allocation(self):
		frappe.db.set_value("Employee", self.emp.name, "relieving_date", "2027-01-10")
		doc = self.settlement()
		# 2026 balance (Jan-Apr posted) + May-Dec 2026 + 10 days of January 2027 not posted yet
		self.assertEqual(doc.posted_balance, 10)
		self.assertEqual(doc.pending_days, round(8 * 2.5 + 2.5 * 10 / 31, 3))
		self.assertIn("end of the last allocation", doc.breakdown)

	def test_checks(self):
		other = make_employee("2020-01-01")
		with self.assertRaisesRegex(frappe.ValidationError, "Relieving Date"):
			frappe.get_doc({"doctype": SETTLEMENT, "employee": other.name}).insert()
		with self.assertRaisesRegex(frappe.ValidationError, "Payroll Date must be between"):
			self.settlement(payroll_date="2026-07-01")
		self.settlement()
		with self.assertRaisesRegex(frappe.ValidationError, "already has settlement"):
			self.settlement()

	def test_nothing_to_pay(self):
		configure(mode="Preview", leave_payout_component=PAYOUT)  # balance 10, nothing pending
		make_leave(self.emp.name, "2026-05-10", "2026-05-19", leave_type=ANNUAL)  # 10 days taken
		doc = self.settlement()
		self.assertEqual((doc.days_to_pay, doc.amount), (0, 0))
		with self.assertRaisesRegex(frappe.ValidationError, "Nothing to pay"):
			doc.submit()
