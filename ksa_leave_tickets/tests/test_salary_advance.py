from unittest.mock import patch

import frappe

from ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_leave_salary_advance.ksa_leave_salary_advance import (
	create_from_leave,
)
from ksa_leave_tickets.tests.utils import (
	ANNUAL,
	COMPANY,
	LWP,
	BaseTestCase,
	assign_salary,
	ensure_basics,
	ensure_structure,
	make_employee,
	make_leave,
)

ADV = "KSA Leave Salary Advance"


def allocate(employee, days=21):
	doc = frappe.get_doc(
		{
			"doctype": "Leave Allocation",
			"employee": employee,
			"leave_type": ANNUAL,
			"from_date": "2026-01-01",
			"to_date": "2026-12-31",
			"new_leaves_allocated": days,
		}
	).insert()
	doc.submit()


def company_payroll(employees, start="2026-11-01", end="2026-11-30"):
	return frappe.get_doc(
		{
			"doctype": "Payroll Entry",
			"company": COMPANY,
			"posting_date": end,
			"payroll_frequency": "Monthly",
			"start_date": start,
			"end_date": end,
			"currency": "SAR",
			"exchange_rate": 1,
			"payroll_payable_account": frappe.get_cached_value("Company", COMPANY, "default_payroll_payable_account"),
			"cost_center": frappe.get_cached_value("Company", COMPANY, "cost_center"),
			"employees": [{"employee": e} for e in employees],
		}
	).insert()


class TestSalaryAdvance(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()
		ensure_structure()

	def setUp(self):
		frappe.set_user("Administrator")
		# HRMS commits after creating salary slips; keep every test inside its own rollback
		self.no_commit = patch.object(frappe.db, "commit", lambda *a, **k: None)
		self.no_commit.start()
		frappe.db.savepoint("ksa_adv_test")
		frappe.db.set_single_value(
			"Payroll Settings", {"payroll_based_on": "Leave", "consider_unmarked_attendance_as": "Present"}
		)
		self.emp = make_employee("2024-01-01")
		assign_salary(self.emp.name, base=9000)
		allocate(self.emp.name)
		self.leave = make_leave(self.emp.name, "2026-11-10", "2026-11-25", leave_type=ANNUAL)

	def tearDown(self):
		frappe.db.rollback(save_point="ksa_adv_test")
		self.no_commit.stop()

	def advance(self):
		out = create_from_leave(self.leave.name, "2026-11-15")
		return frappe.get_doc(ADV, out["advance"]), frappe.get_doc("Payroll Entry", out["payroll_entry"])

	def test_creates_a_single_employee_payroll_for_the_month(self):
		adv, entry = self.advance()
		self.assertEqual((str(adv.start_date), str(adv.end_date)), ("2026-11-01", "2026-11-30"))
		self.assertEqual(adv.status, "Payroll Entry Created")
		self.assertEqual(entry.docstatus, 0)
		self.assertEqual([r.employee for r in entry.employees], [self.emp.name])
		self.assertEqual((str(entry.start_date), str(entry.end_date), entry.validate_attendance), ("2026-11-01", "2026-11-30", 0))

		entry.submit()  # HRMS creates the salary slip
		adv.reload()
		self.assertEqual(adv.status, "Salary Slip Created")
		slip = frappe.get_doc("Salary Slip", adv.salary_slip)
		self.assertEqual((slip.employee, str(slip.start_date), str(slip.end_date)), (self.emp.name, "2026-11-01", "2026-11-30"))
		self.assertEqual(slip.net_pay, 9000)  # annual leave is paid: full month
		self.assertEqual(adv.net_pay, 9000)

		slip.submit()
		self.assertEqual(frappe.db.get_value(ADV, adv.name, "status"), "Salary Slip Submitted")

	def test_company_payroll_skips_the_advanced_employee(self):
		other = make_employee("2024-01-01")
		assign_salary(other.name, base=7000)
		self.advance()
		entry = company_payroll([self.emp.name, other.name])
		self.assertEqual([r.employee for r in entry.employees], [other.name])
		self.assertEqual(entry.number_of_employees, 1)

	def test_one_advance_per_month(self):
		self.advance()
		with self.assertRaises(frappe.ValidationError):
			create_from_leave(self.leave.name, "2026-11-01")

	def test_month_must_touch_the_leave(self):
		with self.assertRaises(frappe.ValidationError):
			create_from_leave(self.leave.name, "2026-10-01")

	def test_unpaid_leave_has_no_salary_to_advance(self):
		lwp = make_leave(self.emp.name, "2026-10-05", "2026-10-08", leave_type=LWP)
		with self.assertRaises(frappe.ValidationError):
			create_from_leave(lwp.name, "2026-10-01")

	def test_attendance_payroll_with_unmarked_absent_is_refused(self):
		frappe.db.set_single_value(
			"Payroll Settings", {"payroll_based_on": "Attendance", "consider_unmarked_attendance_as": "Absent"}
		)
		with self.assertRaises(frappe.ValidationError):
			create_from_leave(self.leave.name, "2026-11-01")

	def test_existing_slip_blocks_the_advance(self):
		entry = company_payroll([self.emp.name])
		entry.submit()  # regular payroll already made the November slip
		with self.assertRaises(frappe.ValidationError):
			create_from_leave(self.leave.name, "2026-11-01")

	def test_cancel_before_payroll_removes_the_draft_entry(self):
		adv, entry = self.advance()
		adv.cancel()
		self.assertFalse(frappe.db.exists("Payroll Entry", entry.name))
		self.assertEqual(frappe.db.get_value(ADV, adv.name, "status"), "Cancelled")

	def test_cancel_after_slips_needs_the_payroll_cancelled_first(self):
		adv, entry = self.advance()
		entry.submit()
		adv.reload()
		with self.assertRaises(frappe.ValidationError):
			adv.cancel()
		entry.reload()
		entry.cancel()  # HRMS removes the slips; the advance is marked
		self.assertEqual(frappe.db.get_value(ADV, adv.name, "status"), "Payroll Cancelled")
		create_from_leave(self.leave.name, "2026-11-01")  # the month is free again

	def test_register_report(self):
		from ksa_leave_tickets.tests.test_reports import report

		adv, entry = self.advance()
		entry.submit()
		_c, rows = report("KSA Leave Salary Advance Register", employee=self.emp.name)
		self.assertEqual(len(rows), 1)
		self.assertEqual((rows[0].month, rows[0].status, rows[0].slips_for_month, rows[0].check), ("2026-11", "Salary Slip Created", 1, ""))
