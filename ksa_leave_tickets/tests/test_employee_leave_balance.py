import frappe
from frappe.utils import add_days, today

from ksa_leave_tickets.ksa_leave_tickets.report.ksa_employee_leave_balance.ksa_employee_leave_balance import (
	execute,
)
from ksa_leave_tickets.tests.utils import BaseTestCase, ensure_basics, make_employee


def row_for(employee, as_on):
	_cols, rows, *_rest = execute(frappe._dict(employee=employee.name, as_on=as_on))
	return rows[0]


class TestEmployeeLeaveBalance(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_balance_test")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="ksa_balance_test")

	def test_expatriate_residence_expiring_soon(self):
		emp = make_employee("2020-01-01", ksa_nationality_group="Non-Saudi", ksa_residence_number="2123456789",
			ksa_residence_expiry=add_days(today(), 30))
		row = row_for(emp, today())
		self.assertEqual(row["nationality"], "Non-Saudi")
		self.assertEqual(row["residence_status"], "Expires in 30 days")

	def test_expired_residence(self):
		emp = make_employee("2020-01-01", ksa_nationality_group="Non-Saudi", ksa_residence_expiry=add_days(today(), -5))
		self.assertEqual(row_for(emp, today())["residence_status"], "Expired 5 days ago")

	def test_saudi_has_no_residence_check(self):
		emp = make_employee("2020-01-01", ksa_nationality_group="Saudi")
		self.assertEqual(row_for(emp, today())["residence_status"], "Not needed (Saudi)")

	def test_missing_residence_date(self):
		emp = make_employee("2020-01-01", ksa_nationality_group="Non-Saudi")
		self.assertEqual(row_for(emp, today())["residence_status"], "Not entered")

	def test_summary_cards(self):
		emp = make_employee("2020-01-01", ksa_nationality_group="Non-Saudi", ksa_residence_expiry=add_days(today(), 10))
		_cols, rows, _d, _c, summary = execute(frappe._dict(employee=emp.name, as_on=today()))
		self.assertEqual(len(rows), 1)
		labels = [c["label"] for c in summary]
		self.assertIn("Residence Expiring Soon", labels)
		soon = next(c for c in summary if c["label"] == "Residence Expiring Soon")
		self.assertEqual(soon["value"], 1)
