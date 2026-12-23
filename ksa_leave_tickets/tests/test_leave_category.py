"""Leave categories on real employees: accrual, recalculation, validation and the assign tool."""

import frappe
from frappe.tests.utils import FrappeTestCase as BaseTestCase

from ksa_leave_tickets.accrual import engine
from ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_leave_category import ksa_leave_category
from ksa_leave_tickets.tests.utils import as_in_production, configure, ensure_basics, logs, make_employee


def run(as_of, employees):
	return engine.run_accrual(as_of=as_of, employees=employees, commit=False)


def make_category(name, days, after=None, years=5, same=0):
	if frappe.db.exists("KSA Leave Category", name):
		frappe.delete_doc("KSA Leave Category", name, force=True, ignore_permissions=True)
	return frappe.get_doc(
		{
			"doctype": "KSA Leave Category",
			"category_name": name,
			"same_days_every_year": same,
			"days_before_threshold": days,
			"days_after_threshold": after or days,
			"threshold_years": years,
		}
	).insert(ignore_permissions=True)


class TestLeaveCategory(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_cat")
		frappe.local.message_log = []

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="ksa_cat")
		frappe.clear_document_cache(engine.SETTINGS, engine.SETTINGS)
		frappe.local.message_log = []

	def test_thirty_days_from_day_one(self):
		cat = make_category("_KSA Thirty", 30, same=1)
		self.assertEqual((cat.days_after_threshold, cat.threshold_years), (30, 0))
		emp = make_employee("2024-01-01", ksa_leave_categories=[{"leave_category": cat.name, "from_date": "2024-01-01"}])
		other = make_employee("2024-01-01")
		configure()
		run("2026-03-05", [emp.name, other.name])
		self.assertEqual([r.accrued_days for r in logs(emp.name)], [2.5, 2.5])
		self.assertEqual([r.accrued_days for r in logs(other.name)], [1.75, 1.75])

	def test_category_change_mid_month(self):
		cat = make_category("_KSA Thirty", 30, same=1)
		emp = make_employee("2024-01-01", ksa_leave_categories=[{"leave_category": cat.name, "from_date": "2026-02-15"}])
		configure()
		run("2026-03-05", [emp.name])
		jan, feb = logs(emp.name)
		self.assertEqual(jan.accrued_days, 1.75)
		self.assertAlmostEqual(feb.accrued_days, round((14 * 1.75 + 14 * 2.5) / 28, 3))
		self.assertEqual(str(feb.rate_change_date), "2026-02-15")

	def test_adding_a_category_later_posts_a_correction(self):
		cat = make_category("_KSA Thirty", 30, same=1)
		emp = make_employee("2024-01-01")
		configure()
		run("2026-03-05", [emp.name])
		emp.reload()
		emp.append("ksa_leave_categories", {"leave_category": cat.name, "from_date": "2026-01-01", "reason": "Contract"})
		emp.save()  # on_update queues the recalculation (run inline in tests)
		totals = {}
		for r in logs(emp.name, status="Posted"):
			totals[str(r.period_start)] = round(totals.get(str(r.period_start), 0) + r.accrued_days, 3)
		# the recalculation also fills the later months up to today; January and February were corrected
		self.assertEqual((totals["2026-01-01"], totals["2026-02-01"]), (2.5, 2.5))

	def test_two_rows_on_the_same_date_are_refused(self):
		a = make_category("_KSA Thirty", 30, same=1)
		b = make_category("_KSA Managers", 25, 35, 3)
		with self.assertRaises(frappe.ValidationError):
			make_employee(
				"2024-01-01",
				ksa_leave_categories=[
					{"leave_category": a.name, "from_date": "2025-01-01"},
					{"leave_category": b.name, "from_date": "2025-01-01"},
				],
			)

	def test_rows_are_sorted_by_date(self):
		a = make_category("_KSA Thirty", 30, same=1)
		b = make_category("_KSA Managers", 25, 35, 3)
		emp = make_employee(
			"2024-01-01",
			ksa_leave_categories=[
				{"leave_category": a.name, "from_date": "2026-01-01"},
				{"leave_category": b.name, "from_date": "2024-01-01"},
			],
		)
		self.assertEqual([r.leave_category for r in emp.ksa_leave_categories], [b.name, a.name])
		self.assertEqual(engine.category_on(emp.name, "2025-06-01").category, b.name)
		self.assertEqual(engine.category_on(emp.name, "2026-06-01").category, a.name)

	def test_below_law_warns_but_saves(self):
		cat = make_category("_KSA Short", 15, same=1)
		self.assertTrue(frappe.db.exists("KSA Leave Category", cat.name))
		self.assertTrue(any("Article 109" in str(m) for m in frappe.local.message_log))

	def test_changing_the_days_recalculates_members(self):
		cat = make_category("_KSA Managers", 25, 25, 5)
		emp = make_employee("2024-01-01", ksa_leave_categories=[{"leave_category": cat.name, "from_date": "2024-01-01"}])
		configure()
		run("2026-03-05", [emp.name])
		cat.reload()
		cat.days_before_threshold = 30
		cat.days_after_threshold = 30
		cat.save()
		totals = {}
		for r in logs(emp.name, status="Posted"):
			totals[str(r.period_start)] = round(totals.get(str(r.period_start), 0) + r.accrued_days, 3)
		self.assertEqual((totals["2026-01-01"], totals["2026-02-01"]), (2.5, 2.5))

	def test_employees_move_between_categories(self):
		cat = make_category("_KSA Thirty", 30, same=1)
		emp, other = make_employee("2024-01-01"), make_employee("2025-02-01")
		res = ksa_leave_category.assign(cat.name, [emp.name], "2026-01-01", reason="Contract")
		self.assertEqual((res["added"], res["failed"]), (1, []))
		emp.reload()
		self.assertEqual([(r.leave_category, str(r.from_date), r.reason) for r in emp.ksa_leave_categories], [(cat.name, "2026-01-01", "Contract")])
		# without a date: since joining, and never on top of a history
		res = ksa_leave_category.assign(cat.name, frappe.as_json([emp.name, other.name]))
		self.assertEqual((res["added"], len(res["failed"])), (1, 1))
		self.assertIn(emp.name, res["failed"][0])
		other.reload()
		self.assertEqual([str(r.from_date) for r in other.ksa_leave_categories], ["2025-02-01"])
		res = ksa_leave_category.assign(cat.name, [emp.name], "2026-01-01")
		self.assertEqual((res["added"], len(res["failed"])), (0, 1))
		self.assertEqual(ksa_leave_category.get_members(cat.name)["current"], 2)

	def test_twenty_one_for_some_and_thirty_for_others(self):
		"""The whole job from the settings screen: two groups, two calls."""
		configure()
		staff = [make_employee("2024-01-01") for _i in range(3)]
		old_hand = make_employee("2015-01-01")
		res = ksa_leave_category.add_category("_KSA 30", 30, employees=[staff[0].name])
		self.assertEqual((res["category"], res["added"]), ("_KSA 30", 1))
		ksa_leave_category.add_category(
			"_KSA 21 always", 21, 1, employees=frappe.as_json([staff[1].name, old_hand.name])
		)
		run("2026-02-05", [e.name for e in [*staff, old_hand]])
		got = [logs(e.name)[0].accrued_days for e in [*staff, old_hand]]
		self.assertEqual(got, [2.5, 1.75, 1.75, 1.75])

		rows = {e.name: e for e in ksa_leave_category.employees_to_choose()}
		self.assertEqual((rows[staff[0].name].category, rows[staff[0].name].days), ("_KSA 30", 30))
		self.assertEqual((rows[staff[2].name].has_category, rows[staff[2].name].days), (False, 21))
		found = {c.name: c.employees for c in ksa_leave_category.overview()["categories"]}
		self.assertEqual((found["_KSA 30"], found["_KSA 21 always"]), (1, 2))

	def test_only_hr_assigns(self):
		frappe.set_user("Guest")
		with as_in_production(), self.assertRaises(frappe.PermissionError):
			ksa_leave_category.assign("x", [])

	def test_milestones_report_uses_category(self):
		from ksa_leave_tickets.ksa_leave_tickets.report.ksa_service_milestones import ksa_service_milestones as report

		cat = make_category("_KSA Thirty", 30, same=1)
		flat = make_employee("2021-03-10", ksa_leave_categories=[{"leave_category": cat.name, "from_date": "2021-03-10"}])
		normal = make_employee("2021-03-10")
		configure()
		_cols, rows, *_ = report.execute({"as_on": "2026-03-01", "months_ahead": 1, "months_back": 0})
		names = {r["employee"] for r in rows}
		self.assertIn(normal.name, names)
		self.assertNotIn(flat.name, names)
