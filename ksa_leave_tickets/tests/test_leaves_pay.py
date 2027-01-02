"""The sick pay of Article 117: 30 days in full, 60 at three quarters and 30 without pay, on the salary
slip and on the request."""

import os
from datetime import timedelta

import frappe

from ksa_leave_tickets import ksa_law
from ksa_leave_tickets.guide import GUIDE_DIR
from ksa_leave_tickets.guide.demos import WAGE, amount
from ksa_leave_tickets.leaves import KIND, SICK, sick
from ksa_leave_tickets.tests.leaves import SETTINGS, SICK_TYPE, LeavesCase
from ksa_leave_tickets.tests.utils import (
	COMPANY,
	LWP,
	STRUCTURE,
	assign_salary,
	d,
	ensure_leave_type,
	make_employee,
	make_leave,
)

LAW = list(ksa_law.SICK_PAY)


class TestSickPay(LeavesCase):
	def shares(self, *spans, steps=LAW):
		"""{share: days} for sick spans of (first day, last day)."""
		days = []
		for start, end in spans:
			n = (d(end) - d(start)).days + 1
			days += [(d(start) + timedelta(days=i), 1.0) for i in range(n)]
		return {percent: number for number, percent in sick.by_share(sick.follow(days, steps))}

	def test_the_steps_of_the_law(self):
		self.assertEqual(self.shares(("2026-01-01", "2026-01-30")), {100: 30})
		self.assertEqual(self.shares(("2026-01-01", "2026-04-30")), {100: 30, 75: 60, 0: 30})
		self.assertEqual(self.shares(("2026-01-01", "2026-05-10")), {100: 30, 75: 60, 0: 40})  # nothing is paid after them
		self.assertEqual(self.shares(("2026-01-01", "2026-01-20"), ("2026-06-01", "2026-06-20")), {100: 30, 75: 10})

	def test_the_year_starts_with_the_first_sick_day(self):
		spans = [("2026-03-10", "2026-04-08"), ("2027-03-01", "2027-03-05"), ("2027-04-01", "2027-04-05")]
		self.assertEqual(self.shares(*spans[:2]), {100: 30, 75: 5})
		self.assertEqual(self.shares(*spans), {100: 35, 75: 5})  # April 2027 opens a new year
		days = sick.follow([(d("2026-03-10"), 1), (d("2027-03-10"), 1), (d("2027-03-11"), 1)], LAW)
		self.assertEqual([(str(x.year), x.used) for x in days], [("2026-03-10", 1), ("2027-03-10", 1), ("2027-03-10", 2)])

	def test_half_days(self):
		self.assertEqual(sick.pay_share(29.5, 1, LAW), 0.875)  # half of the day is still in the first 30
		self.assertEqual(sick.pay_share(29.5, 0.5, LAW), 1)
		self.assertEqual(sick.pay_share(30, 0.5, LAW), 0.75)

	def test_the_steps_are_a_setting(self):
		self.assertEqual(self.shares(("2026-01-01", "2026-04-30"), steps=[(120, 100)]), {100: 120})
		for steps, state in (
			(LAW, ksa_law.LAW),
			([(20, 100), (10, 100), (60, 75)], ksa_law.LAW),  # written another way
			([(120, 100)], ksa_law.BETTER),
			([(30, 100), (60, 50), (30, 0)], ksa_law.LESS),
			([(29, 100), (91, 100)], ksa_law.BETTER),
			([(29, 100), (61, 75)], ksa_law.LESS),
		):
			self.assertEqual(ksa_law.sick_state(steps), state, steps)
		row = next(r for r in ksa_law.compare(frappe.get_single(SETTINGS)) if "117" in r["rule"])
		self.assertEqual((row["state"], row["now"]), (ksa_law.LAW, "30 in full, 60 at 75%, 30 unpaid"))
		for bad in ({"days": 0, "pay_percent": 50}, {"days": 5, "pay_percent": 101}):
			with self.assertRaisesRegex(frappe.ValidationError, "Sick Leave Pay, row 1"):
				self.settings(sick_pay_steps=[bad])


class TestSalarySlip(LeavesCase):
	def setUp(self):
		super().setUp()
		self.emp = make_employee("2024-01-01").name
		assign_salary(self.emp, WAGE)

	def slip(self, start, end, employee=None):
		return frappe.get_doc(
			{
				"doctype": "Salary Slip", "employee": employee or self.emp, "company": COMPANY, "salary_structure": STRUCTURE,
				"start_date": start, "end_date": end, "posting_date": end, "payroll_frequency": "Monthly", "currency": "SAR",
				"exchange_rate": 1,
			}
		).insert()

	def figures(self, slip):
		return (slip.leave_without_pay, slip.payment_days, slip.ksa_sick_unpaid_days, slip.gross_pay)

	def test_the_example_of_the_guide(self):
		"""120 sick days from 2 May. The guide has these figures as a table (guide/*/sick.md)."""
		make_leave(self.emp, "2026-05-02", "2026-08-29", SICK_TYPE)
		guide = [open(os.path.join(GUIDE_DIR, lang, "sick.md"), encoding="utf-8").read() for lang in ("ar", "en")]
		for month, days, unpaid, pay in ((5, 31, 0, 9000), (6, 30, 7.5, 6750), (7, 31, 8.5, 6532.26), (8, 31, 29, 580.65)):
			slip = self.slip(f"2026-{month:02}-01", f"2026-{month:02}-{days}")
			self.assertEqual(self.figures(slip), (unpaid, days - unpaid, unpaid, pay), month)
			for text in guide:
				self.assertRegex(text, rf"\| {days - unpaid:g} \w+ {days} \| {amount(pay)} \|")
			if month == 6:
				self.assertEqual(slip.net_pay, pay)
				self.assertIn("30 at 75%", slip.ksa_sick_note)
				self.assertIn(f"{frappe.utils.formatdate('2026-05-02')}: 60", slip.ksa_sick_note)  # as this site writes dates
		september = self.slip("2026-09-01", "2026-09-30")
		self.assertEqual((self.figures(september), september.ksa_sick_note), ((0, 30, 0, 9000), None))

	def test_the_example_of_the_animation(self):
		"""40 sick days from 2 May on a salary of 9,000 (guide/demos.py)."""
		make_leave(self.emp, "2026-05-02", "2026-06-10", SICK_TYPE)
		self.assertEqual(self.figures(self.slip("2026-05-01", "2026-05-31")), (0, 31, 0, WAGE))
		self.assertEqual(self.figures(self.slip("2026-06-01", "2026-06-30")), (2.5, 27.5, 2.5, 8250))

	def test_saving_again_changes_nothing(self):
		make_leave(self.emp, "2026-03-01", "2026-04-15", SICK_TYPE)
		make_leave(self.emp, "2026-04-20", "2026-04-21", LWP)
		slip = self.slip("2026-04-01", "2026-04-30")
		self.assertEqual(self.figures(slip), (5.75, 24.25, 3.75, 7275))
		frappe.local.message_log = []
		for _again in range(2):
			slip = frappe.get_doc("Salary Slip", slip.name)
			slip.save()
			self.assertEqual(self.figures(slip), (5.75, 24.25, 3.75, 7275))
		self.assertNotIn("does not match", self.said())

		# the leave is cancelled before the slip is submitted
		frappe.get_doc("Leave Application", {"employee": self.emp, "leave_type": SICK_TYPE}).cancel()
		slip.save()
		self.assertEqual((self.figures(slip), slip.ksa_sick_note), ((2, 28, 0, 8400), None))

	def test_other_dates_on_the_form(self):
		"""The form asks HRMS for the new month before the slip is saved."""
		make_leave(self.emp, "2026-03-01", "2026-04-15", SICK_TYPE)
		make_leave(self.emp, "2026-05-01", "2026-05-10", LWP)
		make_leave(self.emp, "2026-05-20", "2026-05-23", SICK_TYPE)
		slip = self.slip("2026-04-01", "2026-04-30")
		self.assertEqual(self.figures(slip), (3.75, 26.25, 3.75, 7875))
		slip.update({"start_date": "2026-05-01", "end_date": "2026-05-31", "posting_date": "2026-05-31"})
		slip.run_method("get_emp_and_working_day_details")
		may = (11, 20, 1, 5806.45)
		self.assertEqual(self.figures(slip), may)
		self.said()
		slip.save()
		self.assertEqual(self.figures(slip), may)
		self.assertNotIn("does not match", self.said())

	def test_an_exception_pays_in_full(self):
		make_leave(self.emp, "2026-03-01", "2026-04-30", SICK_TYPE)
		slip = self.slip("2026-04-01", "2026-04-30")
		self.assertEqual(slip.gross_pay, 6750)
		slip.ksa_sick_in_full = 1
		slip.save()
		self.assertEqual(self.figures(slip), (0, 30, 0, 9000))
		self.assertIn("30 at 75%", slip.ksa_sick_note)
		slip.ksa_sick_in_full = 0
		slip.save()
		self.assertEqual(slip.gross_pay, 6750)

	def test_an_amended_slip(self):
		make_leave(self.emp, "2026-03-01", "2026-04-30", SICK_TYPE)
		slip = self.slip("2026-04-01", "2026-04-30")
		frappe.db.set_value("Salary Slip", slip.name, "docstatus", 2)  # the accounts are not the point here
		copy = frappe.copy_doc(frappe.get_doc("Salary Slip", slip.name))
		copy.amended_from, copy.docstatus = slip.name, 0
		copy.insert()
		self.assertEqual(self.figures(copy), (7.5, 22.5, 7.5, 6750))

	def test_payroll_from_the_attendance(self):
		"""The approved leave marks the days On Leave; the pay is the same as with payroll based on Leave."""
		frappe.db.set_single_value("Payroll Settings", "payroll_based_on", "Attendance")
		make_leave(self.emp, "2026-03-01", "2026-04-20", SICK_TYPE)
		slip = self.slip("2026-04-01", "2026-04-30")
		self.assertEqual(self.figures(slip), (5, 25, 5, 7500))
		slip.save()
		self.assertEqual(self.figures(slip), (5, 25, 5, 7500))

	def test_official_holidays_are_paid(self):
		"""National Day falls in the unpaid part (Article 24 of the regulations)."""
		make_leave(self.emp, "2026-06-12", "2026-09-30", SICK_TYPE)  # from 10 September without pay
		self.assertEqual(self.figures(self.slip("2026-09-01", "2026-09-30")), (22.25, 7.75, 22.25, 2325))

	def test_salary_without_the_holidays(self):
		"""Payroll Settings can leave the holidays out of the working days: a sick day on one takes nothing off."""
		frappe.db.set_single_value("Payroll Settings", "include_holidays_in_total_working_days", 0)
		make_leave(self.emp, "2026-06-12", "2026-09-30", SICK_TYPE)
		slip = self.slip("2026-09-01", "2026-09-30")
		self.assertEqual((slip.total_working_days, self.figures(slip)[:3]), (29, (22.25, 6.75, 22.25)))

	def test_half_a_day(self):
		make_leave(self.emp, "2026-03-01", "2026-03-30", SICK_TYPE)
		make_leave(self.emp, "2026-04-06", "2026-04-07", SICK_TYPE, half_day=1, half_day_date="2026-04-07")
		self.assertEqual(self.slip("2026-04-01", "2026-04-30").ksa_sick_unpaid_days, 0.375)  # a quarter of 1.5 days

	def test_joining_and_leaving_in_the_month(self):
		emp = make_employee("2026-03-10").name
		assign_salary(emp, 9000, "2026-03-10")
		make_leave(emp, "2026-03-10", "2026-04-30", SICK_TYPE)
		frappe.db.set_value("Employee", emp, "relieving_date", "2026-04-20")
		slip = self.slip("2026-04-01", "2026-04-30", emp)
		self.assertEqual((slip.ksa_sick_unpaid_days, slip.payment_days), (3, 17))  # 12 days at 75%, from 9 April

	def test_a_site_without_a_sick_type(self):
		make_leave(self.emp, "2026-03-01", "2026-04-30", SICK_TYPE)
		frappe.db.set_value("Leave Type", SICK_TYPE, KIND, None)
		frappe.clear_document_cache("Leave Type", SICK_TYPE)
		slip = self.slip("2026-04-01", "2026-04-30")
		self.assertEqual((self.figures(slip), slip.ksa_sick_note), ((0, 30, 0, 9000), None))

	def test_the_type_cannot_take_the_days_off_twice(self):
		for field in ("is_lwp", "is_ppl"):
			with self.assertRaisesRegex(frappe.ValidationError, "worked out from the days"):
				ensure_leave_type(SICK_TYPE, **{KIND: SICK, field: 1, "fraction_of_daily_salary_per_leave": 0.75})

	def test_the_request_says_how_it_is_paid(self):
		make_leave(self.emp, "2026-03-01", "2026-03-25", SICK_TYPE)
		text = sick.explain(self.emp, SICK_TYPE, "2026-05-01", "2026-05-10")
		self.assertIn("5 in full, 5 at 75%", text)
		self.assertIn("35", text)
		self.assertIsNone(sick.explain(self.emp, LWP, "2026-05-01", "2026-05-10"))
		self.assertIsNone(sick.explain(self.emp, SICK_TYPE, "2026-05-10", "2026-05-01"))
		# an approved leave doesn't count itself twice
		leave = make_leave(self.emp, "2026-05-01", "2026-05-10", SICK_TYPE)
		self.assertEqual(sick.explain(self.emp, SICK_TYPE, "2026-05-01", "2026-05-10", name=leave.name), text)
		frappe.set_user("Guest")
		self.assertIsNone(sick.explain(self.emp, SICK_TYPE, "2026-05-01", "2026-05-10", name=leave.name))
