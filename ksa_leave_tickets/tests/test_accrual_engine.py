"""Integration tests: the accrual posted into real HRMS Leave Allocations and Leave Ledger Entries.

Every test runs inside a savepoint that is rolled back afterwards."""

import frappe
from frappe.utils import flt

from ksa_leave_tickets.accrual import engine
from ksa_leave_tickets.tests.utils import (
	ANNUAL,
	COMPANY,
	BaseTestCase,
	allocations,
	balance,
	configure,
	ensure_basics,
	ensure_leave_type,
	ledger_total,
	logs,
	make_employee,
	make_leave,
)


def run(as_of, employees, **kwargs):
	return engine.run_accrual(as_of=as_of, employees=employees, commit=False, **kwargs)


class TestAccrualEngine(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_test")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="ksa_test")
		frappe.clear_document_cache(engine.SETTINGS, engine.SETTINGS)
		frappe.local.message_log = []

	# ------------------------------------------------------------------ basics

	def test_preview_writes_nothing_to_hrms(self):
		emp = make_employee("2024-01-01")
		configure(mode="Preview")
		run("2026-04-05", [emp.name])
		run("2026-04-05", [emp.name])  # rows are replaced, not duplicated
		rows = logs(emp.name)
		self.assertEqual([r.status for r in rows], ["Preview"] * 3)
		self.assertEqual([r.month_total for r in rows], [1.75] * 3)
		self.assertEqual(allocations(emp.name), [])

	def test_live_posts_each_month_once(self):
		emp = make_employee("2024-01-01")
		configure()
		summary = run("2026-04-05", [emp.name])
		self.assertEqual(summary.posted, 3)
		run("2026-04-05", [emp.name])  # second run: nothing new

		rows = logs(emp.name, status="Posted")
		self.assertEqual([str(r.period_start) for r in rows], ["2026-01-01", "2026-02-01", "2026-03-01"])
		self.assertEqual([r.accrued_days for r in rows], [1.75, 1.75, 1.75])

		allocs = allocations(emp.name)
		self.assertEqual(len(allocs), 1)
		alloc = allocs[0]
		self.assertEqual(alloc.ksa_accrual_managed, 1)
		self.assertEqual((str(alloc.from_date), str(alloc.to_date)), ("2026-01-01", "2026-12-31"))
		self.assertEqual(flt(alloc.total_leaves_allocated), 5.25)
		self.assertEqual(flt(alloc.new_leaves_allocated), 5.25)
		self.assertEqual(flt(ledger_total(alloc.name)), 5.25)
		self.assertEqual(flt(balance(emp.name, "2026-04-01")), 5.25)
		self.assertTrue(all(r.leave_allocation == alloc.name and r.leave_ledger_entry for r in rows))

	def test_preview_then_live(self):
		emp = make_employee("2024-01-01")
		configure(mode="Preview")
		run("2026-04-05", [emp.name])
		configure(mode="Live")
		run("2026-04-05", [emp.name])
		self.assertEqual([r.status for r in logs(emp.name)], ["Posted"] * 3)

	def test_five_year_threshold_inside_a_month(self):
		# completes 5 years on 11 Feb 2026: (10 × 1.75 + 18 × 2.5) / 28
		emp = make_employee("2021-02-11")
		configure(start_month="2026-02-01")
		run("2026-03-05", [emp.name])
		row = logs(emp.name)[0]
		self.assertAlmostEqual(row.accrued_days, round((10 * 1.75 + 18 * 2.5) / 28, 3))
		self.assertEqual(str(row.rate_change_date), "2026-02-11")

	def test_service_start_override(self):
		emp = make_employee("2024-01-01", ksa_service_start_date="2015-01-01")
		configure()
		run("2026-02-05", [emp.name])
		self.assertEqual(logs(emp.name)[0].accrued_days, 2.5)

	def test_excluded_employee(self):
		emp = make_employee("2024-01-01", ksa_exclude_from_accrual=1)
		configure()
		run("2026-04-05", [emp.name])
		self.assertEqual(logs(emp.name), [])

	def test_relieved_employee(self):
		emp = make_employee("2024-01-01", status="Left", relieving_date="2026-03-15")
		configure()
		run("2026-05-05", [emp.name])
		rows = logs(emp.name, status="Posted")
		self.assertEqual([r.accrued_days for r in rows], [1.75, 1.75, round(1.75 * 15 / 31, 3)])

	# ------------------------------------------------------------------ unpaid leave

	def test_unpaid_month_gives_nothing(self):
		emp = make_employee("2015-01-01")
		make_leave(emp.name, "2026-03-01", "2026-03-31")
		configure()
		run("2026-04-05", [emp.name])
		rows = logs(emp.name, status="Posted")
		self.assertEqual([r.accrued_days for r in rows], [2.5, 2.5, 0])
		self.assertEqual(rows[2].unpaid_days, 31)
		self.assertEqual(flt(allocations(emp.name)[0].total_leaves_allocated), 5.0)

	def test_partial_unpaid_and_half_day(self):
		emp = make_employee("2015-01-01")
		make_leave(emp.name, "2026-06-01", "2026-06-10")  # 10 days
		make_leave(emp.name, "2026-06-15", "2026-06-15", half_day=1, half_day_date="2026-06-15")
		configure(start_month="2026-06-01")
		run("2026-07-05", [emp.name])
		self.assertAlmostEqual(logs(emp.name)[0].accrued_days, round(2.5 * (30 - 10.5) / 30, 3))

	def test_late_unpaid_leave_posts_a_correction(self):
		emp = make_employee("2024-01-01")
		configure()
		run("2026-04-05", [emp.name])
		# approved later for February: the event recalculates February at once
		make_leave(emp.name, "2026-02-01", "2026-02-28")
		corrections = logs(emp.name, entry_type="Correction")
		self.assertEqual(len(corrections), 1)
		self.assertEqual(str(corrections[0].period_start), "2026-02-01")
		self.assertEqual(corrections[0].accrued_days, -1.75)
		alloc = allocations(emp.name)[0]
		self.assertEqual(flt(alloc.total_leaves_allocated), 3.5)
		self.assertEqual(flt(ledger_total(alloc.name)), 3.5)

		# cancelling the unpaid leave gives the days back
		leave = frappe.get_last_doc("Leave Application", filters={"employee": emp.name})
		leave.cancel()
		self.assertEqual(flt(allocations(emp.name)[0].total_leaves_allocated), 5.25)

	def test_paid_leave_does_not_reduce_accrual(self):
		emp = make_employee("2024-01-01")
		configure()
		run("2026-05-05", [emp.name])
		make_leave(emp.name, "2026-04-12", "2026-04-13", leave_type=ANNUAL)
		run("2026-05-05", [emp.name])
		self.assertEqual(logs(emp.name, entry_type="Correction"), [])
		self.assertEqual(flt(balance(emp.name, "2026-05-01")), 5.0)

	def test_absence_counts_only_when_enabled(self):
		emp = make_employee("2015-01-01")
		frappe.get_doc(
			{
				"doctype": "Attendance",
				"employee": emp.name,
				"attendance_date": "2026-06-03",
				"status": "Absent",
				"company": COMPANY,
			}
		).submit()
		configure(start_month="2026-06-01")
		run("2026-07-05", [emp.name])
		self.assertEqual(logs(emp.name)[0].accrued_days, 2.5)
		configure(start_month="2026-06-01", count_absent_as_unpaid=1)
		run("2026-07-05", [emp.name])
		self.assertEqual(flt(allocations(emp.name)[0].total_leaves_allocated), round(2.5 * 29 / 30, 3))

	# ------------------------------------------------------------------ guards

	def test_earned_and_unpaid_types_are_refused(self):
		ensure_leave_type("_KSA Earned", is_earned_leave=1, earned_leave_frequency="Monthly")
		with self.assertRaises(frappe.ValidationError):
			configure(annual_leave_type="_KSA Earned")
		with self.assertRaises(frappe.ValidationError):
			configure(annual_leave_type="_KSA Unpaid")

	def give_policy(self, employee):
		policy = frappe.get_doc(
			{
				"doctype": "Leave Policy",
				"title": "_KSA Policy",
				"leave_policy_details": [{"leave_type": ANNUAL, "annual_allocation": 21}],
			}
		).insert()
		policy.submit()
		frappe.get_doc(
			{
				"doctype": "Leave Policy Assignment",
				"employee": employee,
				"leave_policy": policy.name,
				"effective_from": "2026-01-01",
				"effective_to": "2026-12-31",
			}
		).submit()

	def test_policy_allocation_is_never_topped_up(self):
		emp = make_employee("2024-01-01")
		self.give_policy(emp.name)
		configure(accept_existing_allocations=1)  # even with the tick, policy allocations are left alone
		run("2026-04-05", [emp.name])
		self.assertEqual([r.status for r in logs(emp.name)], ["Skipped"] * 3)
		self.assertEqual(flt(allocations(emp.name)[0].total_leaves_allocated), 21)

	def test_a_year_from_a_policy_is_not_added_again_after_the_new_year(self):
		"""The months of a policy, or of a manual allocation nobody accepted, stay skipped once the accrual
		makes the allocation of the next year."""
		for manual in (False, True):
			with self.subTest(manual=manual):
				emp = make_employee("2024-01-01")
				configure()
				if manual:
					frappe.get_doc(
						{
							"doctype": "Leave Allocation", "employee": emp.name, "leave_type": ANNUAL, "new_leaves_allocated": 21,
							"from_date": "2026-01-01", "to_date": "2026-12-31",
						}
					).insert().submit()
				else:
					self.give_policy(emp.name)
				run("2026-12-31", [emp.name])
				self.assertEqual(balance(emp.name, "2026-12-31"), 21)
				for day in ("2027-01-01", "2027-01-02", "2027-02-01", "2027-02-02"):
					run(day, [emp.name])
				self.assertAlmostEqual(balance(emp.name, "2027-02-02"), 21 + 1.75)
				self.assertEqual({r.status for r in logs(emp.name, period_start=("<", "2027-01-01"))}, {"Skipped"})

	def test_manual_allocation_needs_confirmation(self):
		emp = make_employee("2024-01-01")
		opening = frappe.get_doc(
			{
				"doctype": "Leave Allocation",
				"employee": emp.name,
				"leave_type": ANNUAL,
				"from_date": "2026-01-01",
				"to_date": "2026-12-31",
				"new_leaves_allocated": 10,
			}
		).insert()
		opening.submit()
		configure()
		run("2026-04-05", [emp.name])
		self.assertEqual([r.status for r in logs(emp.name)], ["Skipped"] * 3)
		self.assertEqual(flt(allocations(emp.name)[0].total_leaves_allocated), 10)

		configure(accept_existing_allocations=1)
		run("2026-04-05", [emp.name])
		self.assertEqual([r.status for r in logs(emp.name)], ["Posted"] * 3)
		alloc = allocations(emp.name)[0]
		self.assertEqual(flt(alloc.total_leaves_allocated), 15.25)
		self.assertEqual(flt(ledger_total(alloc.name)), 15.25)

	def test_max_allowed_cap(self):
		ensure_leave_type(ANNUAL, is_carry_forward=1, max_leaves_allowed=3)
		emp = make_employee("2024-01-01")
		configure()
		run("2026-04-05", [emp.name])
		posted = logs(emp.name, status="Posted")
		self.assertEqual([r.accrued_days for r in posted], [1.75, 1.25])
		self.assertEqual([r.status for r in logs(emp.name, period_start="2026-03-01")], ["Skipped"])
		self.assertEqual(flt(allocations(emp.name)[0].total_leaves_allocated), 3)

	def test_cancelled_allocation_is_posted_again(self):
		emp = make_employee("2024-01-01")
		configure()
		run("2026-04-05", [emp.name])
		first = frappe.get_doc("Leave Allocation", allocations(emp.name)[0].name)
		first.cancel()
		self.assertEqual([r.status for r in logs(emp.name)], ["Reversed"] * 3)

		run("2026-04-05", [emp.name])
		allocs = allocations(emp.name)
		self.assertEqual(len(allocs), 1)
		self.assertNotEqual(allocs[0].name, first.name)
		self.assertEqual(flt(allocs[0].total_leaves_allocated), 5.25)

	def test_employee_date_change_recalculates(self):
		emp = make_employee("2024-01-01")
		configure()
		run("2026-04-05", [emp.name])
		emp.reload()
		emp.ksa_service_start_date = "2015-01-01"
		emp.save()
		corrections = logs(emp.name, entry_type="Correction")
		self.assertEqual([str(r.period_start) for r in corrections], ["2026-01-01", "2026-02-01", "2026-03-01"])
		self.assertEqual({r.accrued_days for r in corrections}, {0.75})

	# ------------------------------------------------------------------ year end

	def test_year_end_rollover_and_late_correction(self):
		emp = make_employee("2024-01-01")
		configure(start_month="2025-11-01")
		summary = run("2026-01-02", [emp.name])
		self.assertEqual(summary.rollovers, 1)
		old, new = allocations(emp.name)
		self.assertEqual(str(old.to_date), "2025-12-31")
		self.assertEqual((str(new.from_date), flt(new.unused_leaves), flt(new.total_leaves_allocated)), ("2026-01-01", 3.5, 3.5))
		self.assertEqual(flt(balance(emp.name, "2026-01-02")), 3.5)

		run("2026-02-02", [emp.name])
		self.assertEqual(flt(balance(emp.name, "2026-02-01")), 5.25)

		# unpaid leave for December approved after the year was carried forward
		make_leave(emp.name, "2025-12-01", "2025-12-31")
		correction = logs(emp.name, entry_type="Correction")[0]
		self.assertEqual(correction.accrued_days, -1.75)
		self.assertEqual(correction.leave_allocation, new.name)
		self.assertEqual(flt(balance(emp.name, "2026-02-01")), 3.5)

	def test_period_expired_by_hrms_before_december_was_posted(self):
		from hrms.hr.doctype.leave_ledger_entry.leave_ledger_entry import process_expired_allocation

		emp = make_employee("2024-01-01")
		configure(start_month="2025-11-01")
		run("2025-12-02", [emp.name])  # November only: one ledger entry
		process_expired_allocation()  # HRMS nightly job closes the 2025 allocation first
		self.assertEqual(allocations(emp.name)[0].expired, 1)

		run("2026-01-02", [emp.name])
		allocs = allocations(emp.name)
		self.assertEqual(len(allocs), 2)
		december = logs(emp.name, period_start="2025-12-01")[0]
		self.assertEqual(december.status, "Posted")
		self.assertEqual(december.leave_allocation, allocs[1].name)
		self.assertEqual(flt(balance(emp.name, "2026-01-02")), 3.5)

	# ------------------------------------------------------------------ access

	def test_employee_sees_only_own_rows(self):
		configure()
		mine, other = make_employee("2024-01-01"), make_employee("2024-01-01")
		run("2026-03-05", [mine.name, other.name])
		user = frappe.get_doc(
			{
				"doctype": "User",
				"email": f"ksa-{frappe.generate_hash(length=6)}@example.com",
				"first_name": "KSA",
				"send_welcome_email": 0,
			}
		).insert(ignore_permissions=True)
		# ERPNext gives the Employee role only to users linked to an employee. No User Permission is
		# created, so the row filter below comes from this app's permission hooks alone.
		mine.reload()
		mine.user_id = user.name
		mine.create_user_permission = 0
		mine.save()
		self.assertIn("Employee", frappe.get_roles(user.name))

		frappe.set_user(user.name)
		visible = frappe.get_list(engine.LOG, pluck="employee")
		self.assertTrue(visible)
		self.assertEqual(set(visible), {mine.name})
		other_row = frappe.get_all(engine.LOG, filters={"employee": other.name}, pluck="name")[0]
		self.assertFalse(frappe.has_permission(engine.LOG, "read", other_row))

	# ------------------------------------------------------------------ settings helpers

	def test_leave_period_allocation(self):
		frappe.get_doc(
			{
				"doctype": "Leave Period",
				"from_date": "2026-04-01",
				"to_date": "2027-03-31",
				"company": COMPANY,
				"is_active": 1,
			}
		).insert()
		emp = make_employee("2024-01-01")
		configure(start_month="2026-04-01", allocation_period="Leave Period")
		run("2026-06-05", [emp.name])
		alloc = allocations(emp.name)[0]
		self.assertEqual((str(alloc.from_date), str(alloc.to_date)), ("2026-04-01", "2027-03-31"))
		self.assertEqual(flt(alloc.total_leaves_allocated), 3.5)

	def test_preflight_lists_what_needs_attention(self):
		emp = make_employee("2024-01-01")
		frappe.get_doc(
			{
				"doctype": "Leave Allocation",
				"employee": emp.name,
				"leave_type": ANNUAL,
				"from_date": "2026-01-01",
				"to_date": "2026-12-31",
				"new_leaves_allocated": 5,
			}
		).insert().submit()
		configure()
		out = engine.preflight()
		self.assertEqual(out["errors"], [])
		self.assertTrue(any("manual allocation" in w for w in out["warnings"]))
		self.assertIn(emp.name, [a["employee"] for a in out["allocations"] if a["kind"] == "manual"])

	def test_explain_one_month(self):
		emp = make_employee("2015-01-01")
		make_leave(emp.name, "2026-06-01", "2026-06-10")
		configure(start_month="2026-06-01")
		out = engine.explain(emp.name, "2026-06-20")
		self.assertEqual((out["month"], out["accrued"], out["posted"], out["unpaid_days"]), ("2026-06", 1.667, 0, 10))
		self.assertIn("unpaid", out["breakdown"])

	# ------------------------------------------------------------------ Article 116

	def test_article_116_long_unpaid_leave(self):
		emp = make_employee("2015-01-01")  # 2.5 days a month
		# 25 days in May + 10 in June, filed as two applications with no day between: one leave of 35
		make_leave(emp.name, "2026-05-07", "2026-05-31")
		make_leave(emp.name, "2026-06-01", "2026-06-10")
		configure(unpaid_method="Article 116", article_116_days=20)
		run("2026-07-05", [emp.name])
		rows = {str(r.period_start): r for r in logs(emp.name, status="Posted")}
		# May: the first 20 days still accrue, the last 5 don't
		self.assertAlmostEqual(rows["2026-05-01"].month_total, round(2.5 - 2.5 * 5 / 31, 3))
		self.assertEqual(rows["2026-05-01"].unpaid_days, 5)
		self.assertIn("Article 116: 20 unpaid d still accrue", rows["2026-05-01"].breakdown)
		# June: all 10 days are beyond the first 20
		self.assertAlmostEqual(rows["2026-06-01"].month_total, round(2.5 - 2.5 * 10 / 30, 3))

		# the same leaves under the default method stop the accrual from the first day
		configure(unpaid_method="Proportional")
		out = engine.explain(emp.name, "2026-05-01")
		self.assertEqual(out["unpaid_days"], 25)
		self.assertEqual(out["excused_days"], 0)

	def test_article_116_leave_started_before_the_window(self):
		emp = make_employee("2015-01-01")
		make_leave(emp.name, "2026-05-20", "2026-06-15")  # 12 days in May, 15 in June
		configure(unpaid_method="Article 116", article_116_days=20, start_month="2026-06-01")
		out = engine.explain(emp.name, "2026-06-01")
		# 12 free days were used in May, so June has 8 free and 7 unpaid
		self.assertEqual((out["excused_days"], out["unpaid_days"]), (8, 7))

	def test_article_116_ignores_partially_paid_leave(self):
		emp = make_employee("2015-01-01")
		ensure_leave_type("_KSA Sick 75", is_ppl=1, fraction_of_daily_salary_per_leave=0.25)
		frappe.get_doc(
			{
				"doctype": "Leave Allocation",
				"employee": emp.name,
				"leave_type": "_KSA Sick 75",
				"from_date": "2026-01-01",
				"to_date": "2026-12-31",
				"new_leaves_allocated": 30,
			}
		).insert().submit()
		make_leave(emp.name, "2026-06-01", "2026-06-10", leave_type="_KSA Sick 75")
		configure(unpaid_method="Article 116", count_partial_pay_leave=1)
		out = engine.explain(emp.name, "2026-06-01")
		self.assertEqual((out["unpaid_days"], out["excused_days"]), (7.5, 0))

