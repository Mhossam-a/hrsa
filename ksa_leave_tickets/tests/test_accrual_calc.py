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
