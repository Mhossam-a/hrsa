import frappe

from ksa_leave_tickets.setup.install import CONTRACT_PRINT_FORMAT
from ksa_leave_tickets.tests.utils import BaseTestCase, ensure_basics, make_employee


def render(employee):
	# render the template body directly: the standard print wrapper needs built assets, which this test bench lacks
	pf = frappe.get_doc("Print Format", CONTRACT_PRINT_FORMAT)
	return frappe.render_template(pf.html, {"doc": frappe.get_doc("Employee", employee)})


class TestContractPrintFormat(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("contract_pf_test")

	def tearDown(self):
		frappe.db.rollback(save_point="contract_pf_test")

	def test_contract_shows_residence_and_leave_clauses(self):
		emp = make_employee(
			"2020-01-01",
			ksa_nationality="Egypt",
			ksa_id_number="2345678901",
			ksa_residence_number="2123456789",
			ksa_residence_expiry="2030-05-31",
		)
		html = render(emp.name)
		self.assertIn("2123456789", html)
		self.assertIn("2345678901", html)
		self.assertIn("Egypt", html)
		self.assertIn("المادة 117", html)
		self.assertIn("المادة 109", html)
		self.assertIn("سياسات الإجازات الأخرى", html)

	def test_empty_residence_is_a_dash(self):
		emp = make_employee("2020-01-01")
		html = render(emp.name)
		self.assertIn("رقم الإقامة", html)
		self.assertNotIn("None", html)
