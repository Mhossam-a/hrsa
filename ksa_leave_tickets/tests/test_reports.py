import frappe

from ksa_leave_tickets.accrual import engine
from ksa_leave_tickets.tests.utils import (
	ANNUAL,
	COMPANY,
	BaseTestCase,
	allocations,
	configure,
	ensure_basics,
	make_employee,
	make_leave,
)


def report(name, **filters):
	module = frappe.get_module(
		f"ksa_leave_tickets.ksa_leave_tickets.report.{frappe.scrub(name)}.{frappe.scrub(name)}"
	)
	columns, data = module.execute(frappe._dict(filters))[:2]
	return columns, data


def summary(name, **filters):
	"""{label: value} of the cards above the report."""
	module = frappe.get_module(
		f"ksa_leave_tickets.ksa_leave_tickets.report.{frappe.scrub(name)}.{frappe.scrub(name)}"
	)
	return {card["label"]: card["value"] for card in module.execute(frappe._dict(filters))[4]}


class TestReports(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_report_test")
		configure()
		self.emp = make_employee("2015-01-01")
		make_leave(self.emp.name, "2026-02-01", "2026-02-14")
		engine.run_accrual(as_of="2026-04-05", employees=[self.emp.name], commit=False)

	def tearDown(self):
		frappe.db.rollback(save_point="ksa_report_test")
		frappe.clear_document_cache(engine.SETTINGS, engine.SETTINGS)

	def test_accrual_statement(self):
		_c, data = report("KSA Leave Accrual Statement", employee=self.emp.name, from_month="2026-01-01", to_month="2026-03-31")
		self.assertEqual([r["month"] for r in data], ["2026-01", "2026-02", "2026-03"])
		feb = data[1]
		self.assertEqual(feb["unpaid_days"], 14)
		self.assertAlmostEqual(feb["posted"], 1.25)  # 2.5 × 14 / 28
		self.assertEqual(feb["difference"], 0)

	def test_reconciliation_is_clean(self):
		_c, data = report("KSA Leave Balance Reconciliation", employee=self.emp.name, as_on="2026-04-05")
		self.assertEqual(len(data), 1)
		row = data[0]
		self.assertEqual(row.status, "OK", row.issues)
		self.assertAlmostEqual(row.accrued, 6.25)
		self.assertAlmostEqual(row.manual, 0)
		self.assertAlmostEqual(row.balance, 6.25)

	def test_reconciliation_flags_a_manual_change(self):
		alloc = allocations(self.emp.name)[0]
		frappe.db.set_value("Leave Allocation", alloc.name, "total_leaves_allocated", 99)
		_c, data = report("KSA Leave Balance Reconciliation", employee=self.emp.name, as_on="2026-04-05", only_issues=1)
		self.assertEqual(data[0].status, "Check")

	def test_unpaid_impact(self):
		_c, data = report("KSA Unpaid Leave Impact", employee=self.emp.name, from_month="2026-01-01", to_month="2026-03-31")
		self.assertEqual(len(data), 1)
		self.assertEqual(data[0]["month"], "2026-02")
		self.assertAlmostEqual(data[0]["days_lost"], 1.25)
		self.assertTrue(data[0]["applications"])

	def test_liability(self):
		_c, data = report("KSA Leave Liability", company=COMPANY, as_on="2026-04-05", leave_type=ANNUAL)
		row = next(r for r in data if r["employee"] == self.emp.name)
		self.assertAlmostEqual(row["balance"], 6.25)
		self.assertEqual(row["liability"], 0)  # no salary assignment in the test company

	def test_milestones(self):
		soon = make_employee("2021-05-10")
		_c, data = report("KSA Service Milestones", company=COMPANY, as_on="2026-04-05", months_ahead=2, months_back=0)
		self.assertIn(soon.name, [r["employee"] for r in data])
		self.assertNotIn(self.emp.name, [r["employee"] for r in data])
