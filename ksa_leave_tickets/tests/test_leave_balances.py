"""The report with every employee's leave balance: its figures against HRMS and the accrual, the days of a
date ahead, and who needs attention."""

import json
import os
from unittest.mock import patch

import frappe
from frappe.utils import add_days, flt, getdate
from hrms.hr.doctype.leave_application import leave_application
from hrms.hr.doctype.leave_application.leave_application import (
	InsufficientLeaveBalanceError,
	get_leave_balance_on,
)

from ksa_leave_tickets.accrual import balance as module
from ksa_leave_tickets.accrual import calc, engine
from ksa_leave_tickets.guide import demos
from ksa_leave_tickets.ksa_end_of_service import calculation
from ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_leave_settlement.ksa_leave_settlement import balance_on
from ksa_leave_tickets.ksa_leave_tickets.report.ksa_leave_balances import ksa_leave_balances as report
from ksa_leave_tickets.ksa_leave_tickets.report.ksa_leave_liability.ksa_leave_liability import (
	get_data as liability_rows,
)
from ksa_leave_tickets.leaves import HAJJ, KIND, MARRIAGE
from ksa_leave_tickets.tests.leaves import SICK_TYPE, LeavesCase, allocate
from ksa_leave_tickets.tests.utils import (
	ANNUAL,
	COMPANY,
	balance,
	ensure_leave_type,
	make_employee,
	make_leave,
)

MARRIAGE_TYPE, HAJJ_TYPE = "_KSA Marriage", "_KSA Hajj"


def accrue(as_of, *employees):
	return engine.run_accrual(as_of=as_of, employees=[e.name for e in employees], commit=False)


class BalancesCase(LeavesCase):
	def open(self, on, today=None, **filters):
		"""{employee: row}, on a screen opened on ``today``."""
		today = getdate(today or on)
		with patch.object(module, "today", return_value=str(today)), patch.object(report, "today", return_value=str(today)):
			self.columns, rows, _m, self.chart, cards = report.execute(frappe._dict({"company": COMPANY, "as_on": on} | filters))
		self.cards = {c["label"]: c["value"] for c in cards}
		self.fields = {c["fieldname"]: c for c in self.columns}
		return {r.employee: r for r in rows}

	def request(self, employee, start, end, leave_type=ANNUAL):
		"""A request nobody has answered yet."""
		return frappe.get_doc(
			{
				"doctype": "Leave Application", "employee": employee, "leave_type": leave_type, "from_date": start, "to_date": end,
				"posting_date": start, "company": COMPANY, "status": "Open",
			}
		).insert(ignore_permissions=True)


class TestTheFigures(BalancesCase):
	def test_every_figure_of_the_annual_leave(self):
		from hrms.hr.doctype.leave_application.leave_application import get_leave_details

		emp = make_employee("2015-01-01")  # 30 days a year
		self.settings(start_month="2025-10-01")
		accrue("2026-01-02", emp)  # October to December 2025, carried to 2026
		accrue("2026-07-01", emp)
		make_leave(emp.name, "2026-03-01", "2026-03-04", leave_type=ANNUAL)
		make_leave(emp.name, "2026-06-28", "2026-07-07", leave_type=ANNUAL)  # goes on after the date
		make_leave(emp.name, "2026-11-01", "2026-11-05", leave_type=ANNUAL)
		self.request(emp.name, "2026-12-01", "2026-12-02")

		row = self.open("2026-07-01")[emp.name]
		self.assertEqual((row.yearly, row.carried, row.added), (30, 7.5, 15))
		self.assertEqual((row.taken, row.balance), (4 + 4, 14.5))
		self.assertEqual((row.booked, row.available, row.waiting), (6 + 5, 3.5, 2))
		self.assertEqual((str(row.last_leave), str(row.next_leave)), ("2026-07-07", "2026-11-01"))
		self.assertEqual(row.balance, balance(emp.name, "2026-07-01"))
		self.assertEqual(row.available, get_leave_details(emp.name, "2026-07-01")["leave_allocation"][ANNUAL]["remaining_leaves"])
		self.assertEqual(row.carried + row.added - row.taken - row.lapsed, row.balance)
		self.assertNotIn("expected", self.fields)

		# the provision, the liability and the settlement of that date, made after the year has ended
		with patch.object(leave_application, "nowdate", return_value="2027-01-05"):
			self.assertEqual(get_leave_balance_on(emp.name, ANNUAL, "2026-07-01"), 3.5)  # HRMS takes the later leaves off too
			self.assertEqual(calculation.get_leave_balances([emp.name], [ANNUAL], getdate("2026-07-01"))[emp.name][0], 14.5)
			self.assertEqual(balance_on(emp.name, ANNUAL, getdate("2026-07-01"))[0], 14.5)
			owed = {r["employee"]: r["balance"] for r in liability_rows(frappe._dict(company=COMPANY, as_on="2026-07-01"), ANNUAL)}
			self.assertEqual(owed[emp.name], 14.5)
		self.assertNotIn("lapsed", self.fields)
		self.assertEqual(self.open("2026-02-28")[emp.name].balance, balance(emp.name, "2026-02-28"))  # a day in the past

	def test_other_leaves_are_the_balance_of_hrms(self):
		"""One column for each type that somebody has, and nothing for a leave that can't be taken."""
		self.settings()
		ensure_leave_type(MARRIAGE_TYPE, **{KIND: MARRIAGE})
		ensure_leave_type(HAJJ_TYPE, **{KIND: HAJJ})
		ensure_leave_type("_KSA Own Type")
		old, new = make_employee("2020-01-01"), make_employee("2026-01-01")
		for emp in (old, new):
			for leave_type, days in ((MARRIAGE_TYPE, 5), (HAJJ_TYPE, 10), ("_KSA Own Type", 3)):
				allocate(emp.name, leave_type, days)
		make_leave(old.name, "2026-02-01", "2026-02-02", leave_type="_KSA Own Type")
		rows = self.open("2026-04-01", other_leaves=1)
		names = {c["label"]: c["fieldname"] for c in self.columns if c["fieldname"].startswith("leave_") and c["fieldtype"] == "Float"}
		self.assertEqual([x for x in names if x.startswith("_KSA")], [MARRIAGE_TYPE, HAJJ_TYPE, "_KSA Own Type"])  # the law first
		for emp in (old, new):
			for leave_type in (MARRIAGE_TYPE, "_KSA Own Type"):
				self.assertEqual(rows[emp.name][names[leave_type]], balance(emp.name, "2026-04-01", leave_type), leave_type)
		self.assertEqual(rows[old.name][names["_KSA Own Type"]], 1)
		self.assertEqual(rows[old.name][names[HAJJ_TYPE]], 10)
		self.assertIsNone(rows[new.name].get(names[HAJJ_TYPE]))  # two years of service first
		self.open("2026-04-01")
		self.assertNotIn(MARRIAGE_TYPE, [c["label"] for c in self.columns])

	def test_sick_days_and_the_pay_of_the_next_one(self):
		self.settings()
		emp, well = make_employee("2024-01-01"), make_employee("2024-01-01")
		make_leave(emp.name, "2025-12-01", "2026-01-09", leave_type=SICK_TYPE)  # 40 days
		rows = self.open("2025-12-20")
		self.assertEqual((rows[emp.name].sick_used, rows[emp.name].sick_pay), (20, 100))
		rows = self.open("2026-06-01")
		self.assertEqual((rows[emp.name].sick_used, rows[emp.name].sick_pay), (40, 75))
		self.assertEqual((rows[well.name].sick_used, rows[well.name].sick_pay), (0, None))
		rows = self.open("2026-12-01")  # a year after the first sick day
		self.assertEqual((rows[emp.name].sick_used, rows[emp.name].sick_pay), (0, None))

	def test_who_is_in_it(self):
		self.settings()
		here, gone, later = make_employee("2024-01-01"), make_employee("2024-01-01"), make_employee("2026-08-01")
		frappe.db.set_value("Employee", gone.name, {"status": "Left", "relieving_date": "2026-05-31"})
		rows = self.open("2026-05-01")
		self.assertTrue({here.name, gone.name} <= set(rows))
		self.assertNotIn(later.name, rows)
		self.assertNotIn(gone.name, self.open("2026-06-01"))
		self.assertEqual(list(self.open("2026-06-01", employee=here.name)), [here.name])
		self.assertEqual(self.cards["Employees"], 1)

	def test_hr_sees_only_the_employees_they_may_see(self):
		self.settings()
		mine, other = make_employee("2024-01-01"), make_employee("2024-01-01")
		user = frappe.get_doc(
			{"doctype": "User", "email": "ksa-balances@example.com", "first_name": "HR", "send_welcome_email": 0, "roles": [{"role": "HR User"}]}
		).insert(ignore_permissions=True)
		frappe.get_doc({"doctype": "User Permission", "user": user.name, "allow": "Employee", "for_value": mine.name}).insert(ignore_permissions=True)
		frappe.set_user(user.name)
		self.assertEqual(list(self.open("2026-06-01", other_leaves=1)), [mine.name])
		frappe.set_user("Administrator")
		self.assertIn(other.name, self.open("2026-06-01"))

	def test_another_leave_type_in_detail(self):
		self.settings()
		emp = make_employee("2024-01-01")
		allocate(emp.name, SICK_TYPE, 120)
		make_leave(emp.name, "2026-02-01", "2026-02-05", leave_type=SICK_TYPE)
		row = self.open("2026-04-01", leave_type=SICK_TYPE)[emp.name]
		self.assertEqual((row.added, row.taken, row.balance), (120, 5, 115))
		self.assertNotIn("sick_used", self.fields)


class TestADateAhead(BalancesCase):
	def check(self, emp, today, on, **filters):
		"""What the report expects, against what the accrual really gives on that day."""
		row = self.open(on, today=today, **filters)[emp.name]
		accrue(on, emp)
		self.assertAlmostEqual(row.expected, balance(emp.name, on), places=2)
		self.assertAlmostEqual(row.balance + row.to_earn - row.to_lapse, row.expected, places=2)
		return row

	def test_later_this_year(self):
		for timing in calc.TIMINGS:
			with self.subTest(timing=timing):
				emp = make_employee("2021-10-10")  # 21 days a year, and 30 from 10 October 2026
				self.settings(accrual_timing=timing)
				accrue("2026-04-05", emp)
				make_leave(emp.name, "2026-04-20", "2026-04-22", leave_type=ANNUAL)
				make_leave(emp.name, "2026-12-01", "2026-12-01", leave_type=ANNUAL)
				row = self.check(emp, "2026-04-05", "2026-11-15")
				self.assertEqual((row.taken, row.booked, row.available), (3, 1, flt(row.expected - 1, 3)))
				self.assertGreater(row.to_earn, 12)
				self.assertIn("expected", self.fields)

	def test_after_the_new_year(self):
		"""What is left is carried over, as much as the leave type allows."""
		for timing in calc.TIMINGS:
			for most in (0, 5):
				with self.subTest(timing=timing, most=most):
					ensure_leave_type(ANNUAL, is_carry_forward=1, maximum_carry_forwarded_leaves=most)
					emp = make_employee("2015-05-20")
					self.settings(accrual_timing=timing)
					accrue("2026-04-05", emp)
					row = self.open("2027-03-10", today="2026-04-05")[emp.name]
					accrue("2026-12-31", emp)
					accrue("2027-01-01", emp)
					accrue("2027-03-10", emp)
					self.assertAlmostEqual(row.expected, balance(emp.name, "2027-03-10"), places=2)
					self.assertEqual(bool(row.to_lapse), bool(most))
		ensure_leave_type(ANNUAL, is_carry_forward=1, maximum_carry_forwarded_leaves=0)

	def test_a_leave_that_is_not_carried_over_starts_again(self):
		ensure_leave_type(ANNUAL, is_carry_forward=0)
		emp = make_employee("2015-05-20")
		self.settings()
		accrue("2026-04-05", emp)
		row = self.open("2027-03-10", today="2026-04-05")[emp.name]
		self.assertEqual((row.expected, row.to_lapse), (5, 30))
		ensure_leave_type(ANNUAL, is_carry_forward=1, expire_carry_forwarded_leaves_after_days=60)
		self.assertEqual(self.open("2027-02-01", today="2026-04-05")[emp.name].expected, 32.5)
		self.assertEqual(self.open("2027-03-10", today="2026-04-05")[emp.name].expected, 5)
		ensure_leave_type(ANNUAL, is_carry_forward=1, expire_carry_forwarded_leaves_after_days=0)

	def test_without_the_accrual_nobody_knows_next_year(self):
		self.settings(mode="Preview")
		emp = make_employee("2024-01-01")
		allocate(emp.name, ANNUAL, 21)
		self.assertEqual(self.open("2026-10-01", today="2026-04-05")[emp.name].expected, 21)
		row = self.open("2027-02-01", today="2026-04-05")[emp.name]
		self.assertEqual((row.balance, row.expected, row.available), (21, None, None))

	def test_the_animation_of_the_guide(self):
		"""The four employees of the animation, and the days Ahmed wants in August."""
		ensure_leave_type(ANNUAL, is_carry_forward=1, allow_negative=1)
		self.settings(start_month="2027-01-01")
		since = {"khaled": "2015-01-01"}  # 30 days a year
		staff = {who: make_employee(since.get(who, "2024-01-01")) for who in demos.BALANCES}
		for who, (carried, _added, _taken, _booked) in demos.BALANCES.items():
			if carried:
				allocate(staff[who].name, ANNUAL, carried, "2026-01-01", "2026-12-31")
		accrue(demos.BALANCES_ON, *staff.values())
		for who, (_carried, _added, taken, booked) in demos.BALANCES.items():
			for start, days in (("2027-04-05", taken), ("2027-06-07", booked)):
				if days:
					make_leave(staff[who].name, start, str(getdate(add_days(start, days - 1))), leave_type=ANNUAL)
		ensure_leave_type(ANNUAL, is_carry_forward=1, allow_negative=0)

		rows = self.open(demos.BALANCES_ON)
		for who, (carried, added, taken, booked) in demos.BALANCES.items():
			row = rows[staff[who].name]
			self.assertEqual((row.carried, row.added, row.taken, row.booked), (carried, added, taken, booked), who)
			self.assertEqual((row.balance, row.available), demos.left_of(who), who)
		screens = {lang: next(d for d in demos.for_topic("board", lang, str) if "report" in d["screens"])["screens"]["report"] for lang in ("ar", "en")}
		for lang, screen in screens.items():  # what is said about each one is the sentence of the report
			with patch.object(frappe.local, "lang", lang):
				rows = self.open(demos.BALANCES_ON)
			shown = {row["id"]: row["cells"][3]["value"] for row in screen["blocks"][2]["rows"]}
			self.assertEqual(shown, {who: rows[emp.name].attention for who, emp in staff.items()})

		ahmed = staff["ahmed"].name
		row = self.open(demos.AHEAD_ON, today=demos.BALANCES_ON)[ahmed]
		self.assertEqual((row.to_earn, row.expected), (demos.TO_COME, demos.left_of("ahmed")[0] + demos.TO_COME))
		self.assertGreaterEqual(row.available, demos.WANTED)
		# HRMS takes the request once the days are there
		august = ("2027-08-08", str(getdate(add_days("2027-08-08", demos.WANTED - 1))))
		accrue("2027-06-01", staff["ahmed"])
		frappe.db.savepoint("ksa_too_early")
		self.assertRaises(InsufficientLeaveBalanceError, self.request, ahmed, *august)
		frappe.db.rollback(save_point="ksa_too_early")
		accrue("2027-07-01", staff["ahmed"])
		self.assertEqual(self.request(ahmed, *august).total_leave_days, demos.WANTED)

	def test_too_far_ahead(self):
		self.settings()
		with self.assertRaisesRegex(frappe.ValidationError, "next two years"):
			self.open("2029-01-01", today="2026-04-05")


class TestWhoNeedsAttention(BalancesCase):
	def flags(self, emp, on, **filters):
		row = self.open(on, **filters)[emp.name]
		return list(row.flags), row.attention

	def test_below_zero_and_asked_for_too_much(self):
		ensure_leave_type(ANNUAL, is_carry_forward=1, allow_negative=1)
		self.settings()
		below, wants = make_employee("2024-01-01"), make_employee("2024-01-01")
		accrue("2026-04-05", below, wants)  # 5.25 days each
		make_leave(below.name, "2026-04-10", "2026-04-17", leave_type=ANNUAL)
		self.request(wants.name, "2026-05-01", "2026-05-07")
		self.assertEqual(self.flags(below, "2026-04-05"), ([report.NEGATIVE], "2.75 days below zero"))
		self.assertEqual(self.flags(wants, "2026-04-05"), ([report.TOO_MANY], "Asked for 7 days, and 5.25 are left"))
		self.assertEqual(list(self.open("2026-04-05", show="Below Zero")), [below.name])
		self.assertEqual(list(self.open("2026-04-05", show="Waiting for Approval")), [wants.name])
		self.assertEqual(self.cards["Waiting for Approval (Days)"], 7)
		ensure_leave_type(ANNUAL, is_carry_forward=1, allow_negative=0)

	def test_more_than_a_year_and_nothing_taken(self):
		self.settings(start_month="2025-01-01")
		rests, saves, books = (make_employee("2019-01-01") for _i in range(3))
		accrue("2025-12-01", rests)
		make_leave(rests.name, "2025-12-01", "2025-12-20", leave_type=ANNUAL)
		accrue("2026-04-05", rests, saves, books)  # 15 months: 37.5 days
		make_leave(books.name, "2026-08-01", "2026-08-05", leave_type=ANNUAL)
		self.assertEqual(self.flags(rests, "2026-04-05")[0], [])
		self.assertEqual(self.flags(saves, "2026-04-05"), ([report.OLD, report.NOT_TAKEN], "More than a year's days | No leave for a year"))
		self.assertEqual(self.flags(books, "2026-04-05")[0], [report.OLD])

	def test_a_new_system_does_not_say_that_nobody_took_a_leave(self):
		"""The leaves before the app was installed are not on the system."""
		self.settings(accept_existing_allocations=1)
		emp = make_employee("2015-01-01")
		allocate(emp.name, ANNUAL, 12)  # the opening balance
		self.assertEqual(self.flags(emp, "2026-04-05")[0], [])

	def test_the_days_of_a_policy_are_given_in_advance(self):
		"""21 days on 1 January and 5 from last year are not more than a year's days; in December they are."""
		self.settings()
		emp = make_employee("2024-01-01")
		ensure_leave_type(ANNUAL, is_carry_forward=1)
		allocate(emp.name, ANNUAL, 5, "2025-01-01", "2025-12-31")
		doc = frappe.get_doc(
			{
				"doctype": "Leave Allocation", "employee": emp.name, "leave_type": ANNUAL, "from_date": "2026-01-01", "to_date": "2026-12-31",
				"new_leaves_allocated": 21, "carry_forward": 1,
			}
		).insert()
		doc.submit()
		frappe.db.set_value("Leave Allocation", doc.name, "leave_policy_assignment", "KSA-TEST-LPA")
		self.assertNotIn(report.OLD, self.flags(emp, "2026-01-05")[0])
		self.assertIn(report.OLD, self.flags(emp, "2026-12-20")[0])

	def test_days_that_end_soon(self):
		self.settings()
		emp = make_employee("2019-01-01")
		accrue("2026-11-01", emp)  # 25 days
		self.assertNotIn(report.LOST, self.flags(emp, "2026-11-01")[0])  # they are carried over
		ensure_leave_type(ANNUAL, is_carry_forward=1, maximum_carry_forwarded_leaves=10)
		self.assertNotIn(report.LOST, self.flags(emp, "2026-08-31")[0])  # too early
		kinds, text = self.flags(emp, "2026-11-01")
		self.assertIn(report.LOST, kinds)
		self.assertIn(f"15 days end after {frappe.format('2026-12-31', 'Date')}", text)

		ensure_leave_type(ANNUAL, is_carry_forward=1, maximum_carry_forwarded_leaves=0, expire_carry_forwarded_leaves_after_days=60)
		accrue("2027-01-02", emp)  # 30 days carried until 1 March
		make_leave(emp.name, "2027-01-10", "2027-01-13", leave_type=ANNUAL)
		self.assertIn(f"26 days end after {frappe.format('2027-03-01', 'Date')}", self.flags(emp, "2027-01-20")[1])
		accrue("2027-02-01", emp)
		make_leave(emp.name, "2027-03-20", "2027-03-21", leave_type=ANNUAL)
		for on, lapsed, left in (("2027-03-01", 0, 28.5), ("2027-03-05", 26, 2.5)):
			row = self.open(on)[emp.name]
			self.assertEqual((row.lapsed, row.balance, row.booked, row.available), (lapsed, left, 2, left - 2))
		self.assertIn("lapsed", self.fields)
		ensure_leave_type(ANNUAL, is_carry_forward=1, expire_carry_forwarded_leaves_after_days=0)

	def test_without_a_balance(self):
		self.settings(mode="Preview")
		old, new, out = make_employee("2024-01-01"), make_employee("2026-03-20"), make_employee("2024-01-01", ksa_exclude_from_accrual=1)
		self.assertEqual(self.flags(old, "2026-04-05"), ([report.NO_BALANCE], "No balance on this date"))
		self.assertEqual(self.flags(new, "2026-04-05")[0], [])  # the first month is not over
		self.assertEqual(self.flags(out, "2026-04-05")[0], [])  # HR took them out of the accrual

	def test_the_chart_and_the_cards(self):
		self.settings()
		a, b = make_employee("2015-01-01"), make_employee("2024-01-01")
		accrue("2026-11-01", a, b)  # 25 and 17.5 days
		rows = self.open("2026-11-01")
		counts = dict(zip(self.chart["data"]["labels"], self.chart["data"]["datasets"][0]["values"], strict=True))
		self.assertEqual(sum(counts.values()), len(rows))
		self.assertGreaterEqual(min(counts["20 to 30 days"], counts["10 to 20 days"]), 1)
		self.assertAlmostEqual(self.cards["Leave Balance (Days)"], sum(r.balance for r in rows.values()), places=2)

	def test_every_choice_of_show_is_known(self):
		path = os.path.join(os.path.dirname(report.__file__), "ksa_leave_balances.js")
		text = open(path).read()
		options = [x.strip().rstrip(",") for x in text[text.index("options: [") + 10 : text.index("].map")].splitlines() if x.strip()]
		self.assertEqual(
			[json.loads(x) for x in options],
			[
				report.EVERYONE, report.ATTENTION, report.WAITING, report.NEGATIVE, report.TOO_MANY, report.LOST, report.OLD,
				report.NOT_TAKEN, report.NO_BALANCE,
			],
		)
