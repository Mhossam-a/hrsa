"""When annual leave days reach the balance: after the month, on its first day, on the joining day of
each month, or every day. The size of a day never changes, so every choice gives the same year."""

from contextlib import contextmanager
from datetime import date, timedelta
from unittest import TestCase
from unittest.mock import patch

import frappe
from frappe.utils import add_days, flt, getdate

from ksa_leave_tickets.accrual import calc, engine, events
from ksa_leave_tickets.tests.utils import (
	ANNUAL,
	BaseTestCase,
	allocations,
	balance,
	configure,
	ensure_basics,
	ledger_total,
	logs,
	make_employee,
	make_leave,
)

END, START, JOINING, DAILY = calc.TIMINGS


@contextmanager
def on_day(day):
	"""The recalculation started by a document event runs as of today."""
	with patch.object(engine, "today", return_value=day), patch.object(events, "today", return_value=day):
		yield


class TestPeriods(TestCase):
	def test_month_of_service(self):
		joined = date(2024, 3, 15)
		self.assertEqual(calc.service_month(date(2026, 1, 15), joined), (date(2026, 1, 15), date(2026, 2, 14)))
		self.assertEqual(calc.service_month(date(2026, 1, 14), joined), (date(2025, 12, 15), date(2026, 1, 14)))

	def test_joined_on_the_31st(self):
		joined = date(2025, 1, 31)
		self.assertEqual(calc.service_month(date(2026, 2, 10), joined), (date(2026, 1, 31), date(2026, 2, 27)))
		self.assertEqual(calc.service_month(date(2026, 2, 28), joined), (date(2026, 2, 28), date(2026, 3, 30)))
		self.assertEqual(calc.service_month(date(2026, 3, 31), joined), (date(2026, 3, 31), date(2026, 4, 29)))

	def test_what_the_balance_has_on_a_date(self):
		on, joined = date(2026, 3, 20), date(2024, 6, 10)
		self.assertEqual(calc.granted_through(on, END, joined), date(2026, 2, 28))
		self.assertEqual(calc.granted_through(on, START, joined), date(2026, 3, 31))
		self.assertEqual(calc.granted_through(on, JOINING, joined), date(2026, 3, 9))
		self.assertEqual(calc.granted_through(on, DAILY, joined), date(2026, 3, 19))
		self.assertEqual(calc.granted_through(date(2026, 3, 10), JOINING, joined), date(2026, 3, 9))
		self.assertEqual(calc.granted_through(date(2026, 3, 9), JOINING, joined), date(2026, 2, 9))

	def test_no_day_twice_and_none_lost(self):
		"""Every pair of timings, on a joining day from each part of the month."""
		first, last = date(2026, 1, 1), date(2026, 12, 31)
		for joined in (date(2024, 1, 1), date(2024, 5, 15), date(2023, 8, 31)):
			for old in calc.TIMINGS:
				for new in calc.TIMINGS:
					before = calc.uncovered(first, date(2026, 6, 20), [], old, joined)
					covered = [(p.start, p.end) for p in before]
					after = calc.uncovered(first, last, covered, new, joined)
					seen = {}
					for p in before + after:
						self.assertGreaterEqual(p.days, (p.end - p.start).days + 1)
						day = p.start
						while day <= p.end:
							seen[day] = seen.get(day, 0) + 1
							day += timedelta(days=1)
					with self.subTest(joined=joined, old=old, new=new):
						self.assertEqual(set(seen.values()), {1})
						self.assertTrue({first + timedelta(days=i) for i in range(365)} <= set(seen))

	def test_a_gap_left_by_a_cancelled_allocation(self):
		out = calc.uncovered(date(2026, 1, 1), date(2026, 3, 31), [(date(2026, 2, 10), date(2026, 2, 20))], END, date(2024, 1, 1))
		self.assertEqual(
			[(p.start.isoformat(), p.end.isoformat(), p.days) for p in out],
			[
				("2026-01-01", "2026-01-31", 31),
				("2026-02-01", "2026-02-09", 28),
				("2026-02-21", "2026-02-28", 28),
				("2026-03-01", "2026-03-31", 31),
			],
		)

	def test_same_days_over_twelve_months_of_service(self):
		joined = date(2025, 4, 12)
		for timing in (END, JOINING):
			periods = calc.uncovered(date(2025, 4, 1), date(2030, 4, 11), [], timing, joined)
			total = sum(
				calc.accrue_period(p, joined, relieving_date=date(2030, 4, 11)).accrued for p in periods
			)
			self.assertAlmostEqual(total, 21 * 5, delta=0.08)  # five years, before the 30 days start

	def test_every_month_of_service_is_equal(self):
		joined = date(2024, 5, 15)
		for p in calc.uncovered(date(2026, 1, 15), date(2026, 12, 14), [], JOINING, joined):
			self.assertEqual(calc.accrue_period(p, joined).accrued, 1.75)

	def test_changing_to_the_joining_day_keeps_whole_months_whole(self):
		joined = date(2024, 5, 15)
		(rest, *_more) = calc.uncovered(date(2026, 1, 1), date(2026, 4, 14), [(date(2026, 1, 1), date(2026, 2, 28))], JOINING, joined)
		self.assertEqual((rest.start, rest.end, rest.days), (date(2026, 3, 1), date(2026, 3, 14), 31))

	def test_label(self):
		self.assertEqual(calc.period_label(date(2026, 2, 1), date(2026, 2, 28)), "2026-02")
		self.assertEqual(calc.period_label(date(2026, 2, 5), date(2026, 3, 4)), "2026-02-05 : 2026-03-04")


class TestTiming(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_timing_test")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="ksa_timing_test")
		frappe.clear_document_cache(engine.SETTINGS, engine.SETTINGS)
		frappe.local.message_log = []

	def run_on(self, as_of, emp, **kwargs):
		return engine.run_accrual(as_of=as_of, employees=[emp.name], commit=False, **kwargs)

	def nightly(self, emp, first, last):
		day = getdate(first)
		while day <= getdate(last):
			self.run_on(day, emp)
			day = getdate(add_days(day, 1))

	def assert_consistent(self, emp, expected):
		"""Allocation, ledger and log agree with each other and with ``expected``."""
		allocs = allocations(emp.name)
		self.assertAlmostEqual(sum(flt(a.new_leaves_allocated) for a in allocs), expected, places=3)
		for a in allocs:
			self.assertAlmostEqual(flt(a.total_leaves_allocated), flt(ledger_total(a.name)), places=3)
		self.assertAlmostEqual(sum(flt(r.accrued_days) for r in logs(emp.name, status="Posted")), expected, places=3)

	# ------------------------------------------------------------------ each timing

	def test_end_of_month(self):
		emp = make_employee("2024-01-01")
		configure()
		self.run_on("2026-01-31", emp)
		self.assertEqual(allocations(emp.name), [])
		self.run_on("2026-02-01", emp)
		self.assert_consistent(emp, 1.75)

	def test_start_of_month(self):
		emp = make_employee("2024-01-01")
		configure(accrual_timing=START)
		self.run_on("2026-01-01", emp)
		self.assert_consistent(emp, 1.75)
		self.run_on("2026-01-31", emp)
		self.assert_consistent(emp, 1.75)
		self.run_on("2026-02-01", emp)
		self.assert_consistent(emp, 3.5)
		self.assertEqual(flt(balance(emp.name, "2026-02-01")), 3.5)  # usable on the day it is added
		self.assertEqual(flt(balance(emp.name, "2026-01-31")), 1.75)

	def test_start_of_month_new_joiner(self):
		emp = make_employee("2026-03-16")
		configure(accrual_timing=START)
		self.run_on("2026-03-16", emp)
		self.assert_consistent(emp, round(1.75 * 16 / 31, 3))

	def test_start_of_month_unpaid_leave_is_taken_back(self):
		emp = make_employee("2024-01-01")
		configure(accrual_timing=START)
		self.run_on("2026-02-01", emp)
		with on_day("2026-02-05"):
			make_leave(emp.name, "2026-02-10", "2026-02-23")  # 14 days of the running month
		self.assert_consistent(emp, 3.5 - 0.875)
		self.assertEqual(flt(balance(emp.name, "2026-02-23")), 3.5 - 0.875)
		self.assertEqual([r.entry_type for r in logs(emp.name)].count("Correction"), 1)

	def test_start_of_month_employee_leaves(self):
		emp = make_employee("2024-01-01")
		configure(accrual_timing=START)
		self.run_on("2026-03-01", emp)
		emp.reload()
		emp.update({"status": "Left", "relieving_date": "2026-03-10"})
		with on_day("2026-03-05"):
			emp.save(ignore_permissions=True)
		self.assert_consistent(emp, round(3.5 + 1.75 * 10 / 31, 3))

	def test_joining_day(self):
		emp = make_employee("2024-05-15")
		configure(accrual_timing=JOINING)
		self.run_on("2026-01-14", emp)
		self.assertEqual(allocations(emp.name), [])
		self.run_on("2026-01-15", emp)  # from Accrue From Month (1 January) to 14 January
		first = round(1.75 * 14 / 31, 3)
		self.assert_consistent(emp, first)
		self.run_on("2026-02-14", emp)
		self.assert_consistent(emp, first)
		self.run_on("2026-02-15", emp)
		self.assert_consistent(emp, first + 1.75)
		self.run_on("2026-04-20", emp)  # two joining days at once, after a stop
		self.assert_consistent(emp, first + 1.75 * 3)
		self.assertEqual(flt(balance(emp.name, "2026-04-20")), first + 1.75 * 3)

	def test_every_day_grows_one_entry(self):
		emp = make_employee("2024-01-01")
		configure(accrual_timing=DAILY)
		self.run_on("2026-01-01", emp)
		self.assertEqual(allocations(emp.name), [])
		self.nightly(emp, "2026-01-02", "2026-01-11")
		self.assert_consistent(emp, round(1.75 * 10 / 31, 3))
		self.assertEqual(flt(balance(emp.name, "2026-01-11")), round(1.75 * 10 / 31, 3))
		self.assertEqual(len(logs(emp.name)), 1)
		self.nightly(emp, "2026-01-30", "2026-03-02")
		self.assert_consistent(emp, round(3.5 + 1.75 / 31, 3))
		rows = logs(emp.name)
		self.assertEqual([r.accrued_days for r in rows], [1.75, 1.75, round(1.75 / 31, 3)])
		self.assertEqual({r.entry_type for r in rows}, {"Accrual"})
		self.assertEqual([str(r.accrued_through) for r in rows], ["2026-01-31", "2026-02-28", "2026-03-01"])
		entries = frappe.db.count("Leave Ledger Entry", {"transaction_name": allocations(emp.name)[0].name})
		self.assertEqual(entries, 3)

	def test_every_day_with_unpaid_leave(self):
		emp = make_employee("2024-01-01")
		configure(accrual_timing=DAILY)
		self.nightly(emp, "2026-02-01", "2026-02-06")
		with on_day("2026-02-06"):
			make_leave(emp.name, "2026-02-04", "2026-02-20")
		self.assert_consistent(emp, round(1.75 + 1.75 * 3 / 28, 3))  # the 5th, posted before, went back
		self.nightly(emp, "2026-02-07", "2026-02-20")
		self.assert_consistent(emp, round(1.75 + 1.75 * 3 / 28, 3))  # nothing for the unpaid days
		self.nightly(emp, "2026-02-21", "2026-03-01")
		self.assert_consistent(emp, round(1.75 + 1.75 * 11 / 28, 3))
		self.assertEqual(logs(emp.name)[-1].unpaid_days, 17)

	def test_every_day_late_unpaid_leave_after_the_month(self):
		emp = make_employee("2024-01-01")
		configure(accrual_timing=DAILY)
		self.nightly(emp, "2026-02-27", "2026-03-04")
		with on_day("2026-03-04"):
			make_leave(emp.name, "2026-02-01", "2026-02-14")
		self.assert_consistent(emp, round(1.75 + 0.875 + 1.75 * 3 / 31, 3))
		self.assertEqual([r.accrued_days for r in logs(emp.name, entry_type="Correction")], [-0.875])

	def test_every_day_over_new_year(self):
		emp = make_employee("2024-01-01")
		configure(accrual_timing=DAILY, start_month="2026-12-01")
		self.nightly(emp, "2026-12-29", "2027-01-03")
		self.assertEqual(len(allocations(emp.name)), 2)
		self.assertEqual([r.accrued_days for r in logs(emp.name)], [1.75, round(1.75 * 2 / 31, 3)])
		self.assertAlmostEqual(flt(balance(emp.name, "2027-01-03")), 1.75 + round(1.75 * 2 / 31, 3), places=3)

	def test_every_day_does_not_drift_over_a_year(self):
		emp = make_employee("2024-01-01")
		configure(accrual_timing=DAILY, recheck_months=0)
		day = getdate("2026-01-02")
		while day <= getdate("2027-01-01"):
			self.run_on(day, emp)
			day = getdate(add_days(day, 3))
		self.run_on("2027-01-01", emp)
		self.assertEqual([r.accrued_days for r in logs(emp.name)], [1.75] * 12)
		self.assertEqual(flt(balance(emp.name, "2026-12-31"), 3), 21.0)

	# ------------------------------------------------------------------ changing the timing

	def test_changing_the_timing_never_counts_a_day_twice(self):
		"""All twelve changes, in the middle of a month, then a full year: always 21 days."""
		joined = "2024-05-15"
		for old in calc.TIMINGS:
			for new in calc.TIMINGS:
				if old == new:
					continue
				emp = make_employee(joined)
				configure(accrual_timing=old)
				self.run_on("2026-03-20", emp)
				had = sum(flt(r.accrued_days) for r in logs(emp.name))
				configure(accrual_timing=new)
				self.run_on("2026-03-20", emp)
				has = sum(flt(r.accrued_days) for r in logs(emp.name))
				with self.subTest(old=old, new=new):
					self.assertGreaterEqual(flt(has, 3), flt(had, 3))  # nothing is taken back
					self.assertFalse(logs(emp.name, entry_type="Correction"))
					for on in ("2026-04-01", "2026-04-15", "2026-07-01", "2027-01-15"):
						self.run_on(on, emp)
					rows = [r for r in logs(emp.name) if getdate(r.period_start) <= date(2026, 12, 31)]
					january = sum(flt(r.accrued_days) for r in rows if getdate(r.period_end) > date(2026, 12, 31))
					total = sum(flt(r.accrued_days) for r in rows)
					if january:  # a month of service that ends on 14 January: 14 of its days are of 2027
						total -= 1.75 * 14 / 31
					self.assertAlmostEqual(total, 21, delta=0.03)  # 14 days of April against 14 of January

	def test_message_when_the_timing_changes(self):
		emp = make_employee("2024-01-01")
		configure()
		self.run_on("2026-02-01", emp)
		frappe.local.message_log = []
		configure(accrual_timing=DAILY)
		self.assertTrue(any("counted twice" in str(m) for m in frappe.local.message_log))

	def test_preview_after_a_change_keeps_no_old_rows(self):
		emp = make_employee("2024-05-15")
		configure(mode="Preview")
		self.run_on("2026-03-20", emp)
		configure(mode="Preview", accrual_timing=JOINING)
		self.run_on("2026-03-20", emp)
		self.assertEqual(
			[str(r.period_start) for r in logs(emp.name)], ["2026-01-01", "2026-01-15", "2026-02-15"]
		)

	# ------------------------------------------------------------------ what is earned but not in the balance

	def pending(self, emp, until):
		return engine.unposted_accrual(frappe.get_doc("Employee", emp.name), engine.get_settings(), ANNUAL, until)[0]

	def test_balance_plus_pending_is_the_same_for_every_timing(self):
		"""The settlement and the provision pay balance + pending: exactly what was earned by then."""
		first, joined = date(2026, 1, 1), date(2024, 5, 15)
		for until in (date(2026, 3, 10), date(2026, 3, 20), date(2026, 3, 31)):
			for timing in calc.TIMINGS:
				earned = sum(
					calc.accrue_period(p, joined, through=until).accrued
					for p in calc.uncovered(first, until, [], timing, joined)
				)
				self.assertAlmostEqual(earned, 3.5 + 1.75 * until.day / 31, delta=0.06)
				for as_of in ("2026-03-20", "2026-04-02"):
					emp = make_employee("2024-05-15")
					configure(accrual_timing=timing)
					self.run_on(as_of, emp)
					with self.subTest(until=until, timing=timing, as_of=as_of):
						got = flt(balance(emp.name, until)) + self.pending(emp, until)
						self.assertAlmostEqual(got, earned, places=3)

	def test_month_posted_before_the_leaving_date_is_known(self):
		"""March is in the balance from its last day. An employee who left on the 20th still gets the
		days of 1 to 20 March in the settlement."""
		emp = make_employee("2024-05-15")
		configure()
		self.run_on("2026-04-02", emp)
		emp.reload()
		emp.update({"status": "Left", "relieving_date": "2026-03-20"})
		with on_day("2026-04-03"):
			emp.save(ignore_permissions=True)
		got = flt(balance(emp.name, "2026-03-20")) + self.pending(emp, "2026-03-20")
		self.assertAlmostEqual(got, 3.5 + 1.75 * 20 / 31, places=3)

	def test_explain_follows_the_timing(self):
		emp = make_employee("2024-05-15")
		configure(accrual_timing=JOINING)
		out = engine.explain(emp.name, "2026-03-20")
		self.assertEqual((out["month"], out["accrued"]), ("2026-03-15 : 2026-04-14", 1.75))

	def test_unknown_timing_is_the_end_of_the_month(self):
		configure()
		frappe.db.set_single_value("KSA HR Settings", "accrual_timing", "")
		frappe.clear_document_cache("KSA HR Settings", "KSA HR Settings")
		self.assertEqual(engine.get_settings().timing, END)
