"""Pure arithmetic tests: no database needed."""

import unittest
from datetime import date, timedelta

from ksa_leave_tickets.accrual import calc
from ksa_leave_tickets.accrual.calc import Rules, accrue_month

SENIOR = date(2015, 1, 1)  # more than 5 years of service in 2026
JUNIOR = date(2024, 1, 1)  # less than 5 years


def days(first, count, weight=1.0):
	return {first + timedelta(days=i): weight for i in range(count)}


class TestAccrualCalc(unittest.TestCase):
	def test_regular_months(self):
		self.assertEqual(accrue_month(date(2026, 3, 1), JUNIOR).accrued, 1.75)
		self.assertEqual(accrue_month(date(2026, 3, 1), SENIOR).accrued, 2.5)
		self.assertEqual(accrue_month(date(2026, 2, 1), SENIOR).accrued, 2.5)  # 28-day month: same monthly rate

	def test_full_year_sums_exactly(self):
		for joined, yearly in ((JUNIOR, 21), (SENIOR, 30)):
			total = sum(accrue_month(m, joined).accrued for m in calc.iter_months(date(2026, 1, 1), date(2026, 12, 1)))
			self.assertAlmostEqual(total, yearly, places=6)

	def test_whole_month_unpaid_gives_nothing(self):
		res = accrue_month(date(2026, 3, 1), SENIOR, unpaid=days(date(2026, 3, 1), 31))
		self.assertEqual(res.accrued, 0)
		self.assertEqual(res.unpaid_days, 31)

	def test_ten_unpaid_days(self):
		# 30-day month, 2.5 a month, 10 unpaid days -> 2.5 * 20 / 30
		res = accrue_month(date(2026, 6, 1), SENIOR, unpaid=days(date(2026, 6, 1), 10))
		self.assertAlmostEqual(res.accrued, 1.667, places=3)

	def test_five_year_anniversary_mid_month(self):
		# completes 5 years on 11 June: 10 days at 1.75, 20 days at 2.5 -> 2.25
		res = accrue_month(date(2026, 6, 1), date(2021, 6, 11))
		self.assertEqual(res.accrued, 2.25)
		self.assertEqual(res.rate_change_date, date(2026, 6, 11))
		self.assertEqual(res.service_years, 5)
		self.assertEqual(res.monthly_rate, 2.5)

	def test_joined_mid_month(self):
		# joins on the 16th of a 31-day month: 16 days of 2.5 / 31
		res = accrue_month(date(2026, 3, 1), date(2026, 3, 16), service_start=SENIOR)
		self.assertEqual(res.accrued, 1.29)
		self.assertEqual(res.employed_days, 16)

	def test_relieved_mid_month(self):
		res = accrue_month(date(2026, 3, 1), JUNIOR, relieving_date=date(2026, 3, 15))
		self.assertAlmostEqual(res.accrued, round(1.75 * 15 / 31, 3))

	def test_not_employed(self):
		self.assertEqual(accrue_month(date(2026, 3, 1), date(2026, 4, 1)).accrued, 0)
		self.assertEqual(accrue_month(date(2026, 3, 1), JUNIOR, relieving_date=date(2026, 2, 28)).accrued, 0)

	def test_unpaid_days_outside_employment_are_ignored(self):
		res = accrue_month(date(2026, 3, 1), date(2026, 3, 16), service_start=SENIOR, unpaid=days(date(2026, 3, 1), 15))
		self.assertEqual(res.accrued, 1.29)

	def test_half_day(self):
		res = accrue_month(date(2026, 6, 1), SENIOR, unpaid={date(2026, 6, 3): 0.5})
		self.assertAlmostEqual(res.accrued, round(2.5 - 2.5 / 30 * 0.5, 3))

	def test_leap_day_anniversary(self):
		self.assertEqual(calc.add_years(date(2020, 2, 29), 5), date(2025, 2, 28))
		self.assertEqual(calc.completed_years(date(2020, 2, 29), date(2025, 2, 27)), 4)
		self.assertEqual(calc.completed_years(date(2020, 2, 29), date(2025, 2, 28)), 5)

	def test_whole_month_only_method(self):
		rules = Rules(unpaid_method=calc.WHOLE_MONTH)
		self.assertEqual(accrue_month(date(2026, 6, 1), SENIOR, unpaid=days(date(2026, 6, 1), 29), rules=rules).accrued, 2.5)
		self.assertEqual(accrue_month(date(2026, 6, 1), SENIOR, unpaid=days(date(2026, 6, 1), 30), rules=rules).accrued, 0)

	def test_threshold_method(self):
		rules = Rules(unpaid_method=calc.THRESHOLD, unpaid_threshold_days=5)
		self.assertEqual(accrue_month(date(2026, 6, 1), SENIOR, unpaid=days(date(2026, 6, 1), 5), rules=rules).accrued, 2.5)
		# 10 unpaid days, the first 5 are ignored -> 5 days deducted
		res = accrue_month(date(2026, 6, 1), SENIOR, unpaid=days(date(2026, 6, 1), 10), rules=rules)
		self.assertAlmostEqual(res.accrued, round(2.5 - 2.5 * 5 / 30, 3))

	def test_stop_above_threshold_method(self):
		rules = Rules(unpaid_method=calc.STOP_ABOVE, unpaid_threshold_days=5)
		june = date(2026, 6, 1)
		self.assertEqual(accrue_month(june, SENIOR, unpaid=days(june, 5), rules=rules).accrued, 2.5)
		res = accrue_month(june, SENIOR, unpaid=days(june, 6), rules=rules)
		self.assertEqual((res.accrued, res.deduction), (0, 2.5))
		# a month still running (days added every day): kept until the 6th unpaid day, then stopped
		june_period = calc.period_of(june, calc.EVERY_DAY, SENIOR)
		fifth, sixth = (
			calc.accrue_period(june_period, SENIOR, unpaid=days(june, 6), rules=rules, through=date(2026, 6, day)).accrued
			for day in (5, 6)
		)
		self.assertGreater(fifth, 0)
		self.assertEqual(sixth, 0)

	def test_custom_rates(self):
		rules = Rules(days_before=24, days_after=36, threshold_years=3)
		self.assertEqual(accrue_month(date(2026, 3, 1), date(2025, 1, 1), rules=rules).accrued, 2)
		self.assertEqual(accrue_month(date(2026, 3, 1), date(2020, 1, 1), rules=rules).accrued, 3)

	def test_month_helpers(self):
		self.assertEqual(calc.add_months(date(2026, 1, 31), -1), date(2025, 12, 1))
		self.assertEqual(calc.add_months(date(2026, 11, 5), 2), date(2027, 1, 1))
		self.assertEqual(list(calc.iter_months(date(2025, 11, 20), date(2026, 1, 2))), [date(2025, 11, 1), date(2025, 12, 1), date(2026, 1, 1)])
		self.assertEqual(calc.month_end(date(2028, 2, 10)), date(2028, 2, 29))

	def test_breakdown_is_readable(self):
		res = accrue_month(date(2026, 6, 1), date(2021, 6, 11))
		self.assertEqual(res.breakdown, "10 d × 1.75/30 + 20 d × 2.5/30 = 2.25")

	# ------------------------------------------------------------------ Article 116

	def test_article_116_first_days_of_each_leave_are_excused(self):
		leave = days(date(2026, 6, 1), 30)  # one 30-day unpaid leave
		unpaid, excused = calc.split_article_116(leave, 20)
		self.assertEqual(sum(excused.values()), 20)
		self.assertEqual(sum(unpaid.values()), 10)
		self.assertEqual(min(unpaid), date(2026, 6, 21))  # the days beyond the first 20

		# a short leave is fully excused
		unpaid, excused = calc.split_article_116(days(date(2026, 6, 1), 12), 20)
		self.assertEqual((unpaid, sum(excused.values())), ({}, 12))

	def test_article_116_back_to_back_applications_are_one_leave(self):
		# 15 + 15 days with no gap: one leave of 30, not two leaves of 15
		leave = {**days(date(2026, 6, 1), 15), **days(date(2026, 6, 16), 15)}
		unpaid, _excused = calc.split_article_116(leave, 20)
		self.assertEqual(sum(unpaid.values()), 10)
		# one day between them: two separate leaves, both fully excused
		leave = {**days(date(2026, 6, 1), 15), **days(date(2026, 6, 17), 14)}
		unpaid, excused = calc.split_article_116(leave, 20)
		self.assertEqual((unpaid, sum(excused.values())), ({}, 29))

	def test_article_116_half_days_and_zero_allowance(self):
		leave = {date(2026, 6, 1): 0.5, **days(date(2026, 6, 2), 20)}
		unpaid, excused = calc.split_article_116(leave, 20)
		self.assertEqual(sum(excused.values()), 20)
		self.assertEqual(unpaid, {date(2026, 6, 21): 0.5})  # the last day is half excused
		unpaid, excused = calc.split_article_116(days(date(2026, 6, 1), 5), 0)
		self.assertEqual((sum(unpaid.values()), excused), (5, {}))

	def test_article_116_month_and_breakdown(self):
		rules = Rules(unpaid_method=calc.ARTICLE_116)
		# a 40-day leave from 11 May: May has 21 leave days (20 excused, 1 unpaid), June has 19 unpaid
		unpaid, excused = calc.split_article_116(days(date(2026, 5, 11), 40), 20)
		may = accrue_month(date(2026, 5, 1), SENIOR, unpaid=unpaid, rules=rules, excused=excused)
		june = accrue_month(date(2026, 6, 1), SENIOR, unpaid=unpaid, rules=rules, excused=excused)
		self.assertEqual((may.unpaid_days, may.excused_days), (1, 20))
		self.assertAlmostEqual(may.accrued, round(2.5 - 2.5 / 31, 3))
		self.assertEqual((june.unpaid_days, june.excused_days), (19, 0))
		self.assertAlmostEqual(june.accrued, round(2.5 - 2.5 * 19 / 30, 3))
		self.assertIn("[Article 116: 20 unpaid d still accrue]", may.breakdown)
		self.assertNotIn("Article 116", june.breakdown)


class TestLeaveCategoryTimeline(unittest.TestCase):
	"""Leave categories: dated rows of (days before, days after, threshold years)."""

	THIRTY = calc.Entitlement(date(2000, 1, 1), 30, 30, 0, "Thirty")

	def test_category_from_day_one(self):
		res = accrue_month(date(2026, 3, 1), JUNIOR, timeline=[self.THIRTY])
		self.assertEqual(res.accrued, 2.5)
		self.assertIsNone(res.rate_change_date)

	def test_no_timeline_uses_settings(self):
		self.assertEqual(accrue_month(date(2026, 3, 1), JUNIOR, timeline=[]).accrued, 1.75)

	def test_days_before_first_row_use_settings(self):
		# 21-day default until 16 March, 30-day category from 16 March: (15 × 1.75 + 16 × 2.5) / 31
		row = calc.Entitlement(date(2026, 3, 16), 30, 30, 0, "Thirty")
		res = accrue_month(date(2026, 3, 1), JUNIOR, timeline=[row])
		self.assertAlmostEqual(res.accrued, round((15 * 1.75 + 16 * 2.5) / 31, 3))
		self.assertEqual(res.rate_change_date, date(2026, 3, 16))
		self.assertEqual(res.monthly_rate, 2.5)

	def test_category_with_own_threshold(self):
		# 25 days, 35 after 3 years: joined 2024-01-01, 3 years on 2027-01-01
		row = calc.Entitlement(date(2024, 1, 1), 25, 35, 3, "Managers")
		self.assertAlmostEqual(accrue_month(date(2026, 12, 1), JUNIOR, timeline=[row]).accrued, round(25 / 12, 3))
		self.assertAlmostEqual(accrue_month(date(2027, 1, 1), JUNIOR, timeline=[row]).accrued, round(35 / 12, 3))

	def test_latest_row_wins_and_order_does_not_matter(self):
		first = calc.Entitlement(date(2024, 1, 1), 30, 30, 0, "Thirty")
		later = calc.Entitlement(date(2026, 1, 1), 21, 30, 5, "Standard")
		for timeline in ([first, later], [later, first]):
			self.assertEqual(accrue_month(date(2025, 6, 1), JUNIOR, timeline=timeline).accrued, 2.5)
			self.assertEqual(accrue_month(date(2026, 6, 1), JUNIOR, timeline=timeline).accrued, 1.75)

	def test_full_year_on_category(self):
		total = sum(
			accrue_month(m, JUNIOR, timeline=[self.THIRTY]).accrued for m in calc.iter_months(date(2026, 1, 1), date(2026, 12, 1))
		)
		self.assertAlmostEqual(total, 30, places=6)
