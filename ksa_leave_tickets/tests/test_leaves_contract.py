"""The Leave Policy of a contract: given with the contract, again every year, and taken back with it."""

from unittest.mock import patch

import frappe

from ksa_leave_tickets.contracts import CONTRACT, daily, plan
from ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_employment_contract import (
	ksa_employment_contract as screen,
)
from ksa_leave_tickets.leaves import LEAVES, policy
from ksa_leave_tickets.tests.leaves import SICK_TYPE, OneClickCase, allocate, on_day, policy_type
from ksa_leave_tickets.tests.utils import (
	ANNUAL,
	COMPANY,
	allocations,
	ensure_leave_type,
	make_employee,
	make_leave,
)


class TestContractLeaves(OneClickCase):
	def setUp(self):
		super().setUp()
		self.one_click()

	def contract(self, employee, submit=True, **values):
		doc = frappe.get_doc(
			{
				"doctype": CONTRACT, "employee": employee, "contract_type": "Open-Ended", "start_date": "2026-03-01",
				"leave_policy": self.leave_policy_men, **values,
			}
		).insert()
		if submit:
			doc.submit()
		return doc

	def given(self, employee):
		return [
			(policy.title(r.leave_policy).split("(")[-1].strip(")"), str(r.effective_from), str(r.effective_to))
			for r in policy.assignments(employee)
		]

	def balances(self, employee, year="2026"):
		return {
			(r.leave_type, str(r.from_date), r.total_leaves_allocated)
			for kind in LEAVES
			for r in allocations(employee, policy_type(kind))
			if str(r.to_date).startswith(year)
		}

	def test_the_policy_starts_with_the_contract(self):
		emp = make_employee("2026-03-01").name
		self.said()
		with on_day("2026-03-01"):
			doc = self.contract(emp)
			self.assertNotIn("Leave Allocation", self.said())  # HRMS has a line for each of them
			self.assertEqual(self.given(emp), [("Men", "2026-03-01", "2026-12-31")])
			self.assertEqual(
				{(t, s) for t, s, _days in self.balances(emp)}, {(r.leave_type, "2026-03-01") for r in policy.rows_of(self.leave_policy_men)}
			)
			self.assertIn((SICK_TYPE, "2026-03-01", 120), self.balances(emp))  # the whole 120 days in a short first year
			row = next(r for r in doc.changes if r.part == "policy")
			self.assertEqual((row.result, row.reference_doctype, str(row.from_date)), ("Done", policy.ASSIGNMENT, "2026-03-01"))

			doc.reload()
			doc.cancel()
		self.assertEqual((self.given(emp), self.balances(emp)), ([], set()))
		self.assertEqual({r.result for r in doc.changes if r.part == "policy"}, {"Undone"})

	def test_an_old_contract_starts_with_this_leave_year(self):
		"""The company types the contracts that are running now: no balances for the years that passed."""
		emp = make_employee("2019-05-01").name
		with on_day("2026-08-10"):
			self.contract(emp, start_date="2024-05-01")
		self.assertEqual(self.given(emp), [("Men", "2026-01-01", "2026-12-31")])

	def test_a_leave_that_was_taken_stays(self):
		emp = make_employee("2026-03-01").name
		with on_day("2026-03-01"):
			doc = self.contract(emp)
			make_leave(emp, "2026-04-01", "2026-04-03", SICK_TYPE)
			doc.reload()
			self.said()
			doc.cancel()
		self.assertIn("stay as they are", self.said())
		self.assertEqual(self.given(emp), [("Men", "2026-03-01", "2026-12-31")])
		self.assertEqual({r.result for r in doc.changes if r.part == "policy"}, {"Left As Is"})

	def test_the_screen_fills_the_policy(self):
		man, woman = make_employee("2026-03-01").name, make_employee("2026-03-01", gender="Female").name
		with on_day("2026-03-01"):
			self.assertEqual(screen.prefill(man)["leave_policy"], self.leave_policy_men)
			self.assertEqual(screen.prefill(woman)["leave_policy"], self.leave_policy_women)
			own = self.make_policy("Own", {SICK_TYPE: 120})
			policy.assign(man, COMPANY, own, "2026-03-01", "2026-12-31")
			self.assertEqual(screen.prefill(man)["leave_policy"], own)  # what the employee has
			with_annual = self.make_policy("With annual", {ANNUAL: 21})
			policy.assign(woman, COMPANY, with_annual, "2026-03-01", "2026-12-31")
			self.assertEqual(screen.prefill(woman)["leave_policy"], self.leave_policy_women)  # the accrual adds the annual leave
		shown = screen.leaves_in(self.leave_policy_women)
		self.assertIn({"leave": SICK_TYPE, "days": 120, "pay": "30 in full, 60 at 75%, 30 unpaid"}, shown)
		self.assertIn("Full pay", {r["pay"] for r in shown})

	def make_policy(self, title, leaves, submit=True):
		doc = frappe.get_doc(
			{
				"doctype": "Leave Policy", "title": title,
				"leave_policy_details": [{"leave_type": t, "annual_allocation": n} for t, n in leaves.items()],
			}
		).insert()
		if submit:
			doc.submit()
		return doc.name

	def test_it_waits_for_what_is_running(self):
		emp = make_employee("2020-01-01").name
		with on_day("2026-03-01"):
			policy.assign(emp, COMPANY, self.make_policy("Old policy", {"_KSA Annual": 1}), "2026-01-01", "2026-06-30")
			by_hand = allocate(emp, SICK_TYPE, 30, "2026-05-01", "2026-09-30")
			doc = self.contract(emp, submit=False)
			found = plan.build(doc)
			self.assertEqual(found.problems, [])
			self.assertIn(by_hand.name, " ".join(found.notes))
			row = next(r for r in found.rows if r.part == "policy")
			self.assertEqual((str(row.from_date), row.do["end"]), ("2026-10-01", "2026-12-31"))
			self.assertIn("Old policy", row.old)
			doc.submit()
		self.assertEqual(self.given(emp)[-1], ("Men", "2026-10-01", "2026-12-31"))

	def test_the_same_policy_is_not_given_twice(self):
		emp = make_employee("2026-03-01").name
		with on_day("2026-03-01"):
			first = self.contract(emp)
		with on_day("2026-06-10"):
			change = frappe.get_doc({"doctype": CONTRACT, "employee": emp, **self.typed(screen.prefill(emp, "Change of Terms")), "notice_days": 60}).insert()
			self.assertEqual((change.leave_policy, change.previous_contract), (self.leave_policy_men, first.name))
			self.assertEqual([r.action for r in plan.build(change).rows if r.part == "policy"], [""])
			change.submit()
		self.assertEqual(len(self.given(emp)), 1)

	def typed(self, values):
		return {k: v for k, v in values.items() if not k.startswith("__")}

	def test_what_stops_the_submission(self):
		emp = make_employee("2026-03-01").name
		problems = lambda **v: " ".join(plan.build(self.contract(emp, submit=False, **v)).problems)  # noqa: E731
		with on_day("2026-03-01"):
			self.assertIn("is not submitted", problems(leave_policy=self.make_policy("Draft", {SICK_TYPE: 5}, submit=False)))
			self.assertIn("also gives <strong>_KSA Annual", problems(leave_policy=self.make_policy("Annual", {ANNUAL: 21})))
			frappe.db.set_value("Employee", emp, "ksa_exclude_from_accrual", 1)
			self.assertEqual(problems(leave_policy=self.make_policy("Annual for one", {ANNUAL: 21})), "")
			ensure_leave_type("_KSA Strict", allow_over_allocation=0)
			strict = self.make_policy("Strict", {"_KSA Strict": 320})
			self.assertIn("320 days are more than the days left", problems(leave_policy=strict))
			self.settings(allocation_period="Leave Period", leave_policy_men=self.leave_policy_men, leave_policy_women=self.leave_policy_women)
			frappe.db.delete("Leave Period", {"company": COMPANY})
			self.assertIn("No active Leave Period", problems())

	def test_what_the_policy_misses(self):
		emp = make_employee("2026-03-01").name
		notes = lambda name: " ".join(plan.build(self.contract(emp, submit=False, leave_policy=name)).notes)  # noqa: E731
		with on_day("2026-03-01"):
			self.assertIn("women only", notes(self.leave_policy_women))
			self.assertIn("_KSA Sick: 30 days, and the law gives 120", notes(self.make_policy("Short", {SICK_TYPE: 30})))
			self.assertNotIn("Labor Law", notes(self.leave_policy_men))

	def test_a_contract_that_ends_first(self):
		emp = make_employee("2020-01-01").name
		with on_day("2026-03-01"):
			allocate(emp, SICK_TYPE, 30)
			doc = self.contract(emp, contract_type="Fixed Term", end_date="2026-08-31")
		self.assertEqual(self.given(emp), [])
		self.assertNotIn("policy", {r.part for r in doc.changes})

	# ------------------------------------------------------------------------------- every year

	def test_the_next_year(self):
		emp = make_employee("2026-03-01").name
		with on_day("2026-03-01"):
			doc = self.contract(emp)
		with on_day("2026-11-30"):
			daily.renew_leaves()
			self.assertEqual(len(self.given(emp)), 1)  # not yet
		with on_day("2026-12-02"):
			daily.renew_leaves()
			daily.renew_leaves()
			self.assertEqual(self.given(emp)[1:], [("Men", "2027-01-01", "2027-12-31")])
			self.assertIn((SICK_TYPE, "2027-01-01", 120), self.balances(emp, "2027"))
			doc.reload()
			self.assertEqual([r.result for r in doc.changes if r.part == "policy"], ["Done", "Done"])
			doc.cancel()
		self.assertEqual(self.given(emp), [])

	def test_a_late_job_still_adds_the_year(self):
		emp = make_employee("2026-03-01").name
		with on_day("2026-03-01"):
			self.contract(emp)
		with on_day("2027-01-20"):
			daily.renew_leaves()
		self.assertEqual(self.given(emp)[1:], [("Men", "2027-01-01", "2027-12-31")])

	def test_only_while_a_contract_runs(self):
		ends, left, no_contract = (make_employee("2026-03-01").name for _ in range(3))
		with on_day("2026-03-01"):
			self.contract(ends, contract_type="Fixed Term", end_date="2026-12-31")
			self.contract(left)
			policy.assign(no_contract, COMPANY, self.leave_policy_men, "2026-03-01", "2026-12-31")
		frappe.db.set_value("Employee", left, "relieving_date", "2026-12-20")
		with on_day("2026-12-10"):
			daily.renew_leaves()
		self.assertEqual([len(self.given(e)) for e in (ends, left, no_contract)], [1, 1, 1])
		with on_day("2026-12-20"):  # the renewed contract gives them, and its part may be left empty
			renewal = self.typed(screen.prefill(ends, "Renewal"))
			self.assertEqual((str(renewal["start_date"]), renewal["leave_policy"]), ("2027-01-01", self.leave_policy_men))
			frappe.get_doc({"doctype": CONTRACT, "employee": ends, **renewal, "leave_policy": None}).insert().submit()
			self.assertEqual(len(self.given(ends)), 1)
			daily.renew_leaves()
		self.assertEqual(self.given(ends)[1:], [("Men", "2027-01-01", "2027-12-31")])

	def test_what_hr_does_by_hand_stays(self):
		cancelled, changed = (make_employee("2026-03-01").name for _ in range(2))
		with on_day("2026-03-01"):
			self.contract(cancelled)
			self.contract(changed)
		with on_day("2026-12-05"):
			daily.renew_leaves()
			self.assertTrue(policy.withdraw(policy.assignments(cancelled)[-1].name))
			policy.withdraw(policy.assignments(changed)[-1].name)
			policy.withdraw(policy.assignments(changed)[-1].name)
			policy.assign(changed, COMPANY, self.make_policy("By hand (Own)", {SICK_TYPE: 120}), "2026-06-01", "2026-12-31")
			daily.renew_leaves()
		self.assertEqual(self.given(cancelled), [("Men", "2026-03-01", "2026-12-31")])
		self.assertEqual(self.given(changed), [("Own", "2026-06-01", "2026-12-31")])

	def test_hr_is_told_once_a_week(self):
		emp = make_employee("2026-03-01").name
		with on_day("2026-03-01"):
			doc = self.contract(emp)
		allocate(emp, SICK_TYPE, 30, "2027-01-01", "2027-03-31")  # it stands in the way of the new year
		told = []
		with patch.object(daily, "add_log", side_effect=lambda user, subject, doc=None, link=None: told.append(subject)):
			with patch.object(daily, "hr_managers", return_value=["Administrator"]):
				for day in ("2026-12-05", "2026-12-24", "2026-12-25", "2026-12-26", "2027-01-01"):
					with on_day(day):
						daily.renew_leaves()
		self.assertEqual(len(told), 2)  # a week before, and a week later
		self.assertIn("_KSA Sick", told[0])
		self.assertEqual(str(frappe.db.get_value(CONTRACT, doc.name, "leaves_alert_on")), "2027-01-01")
		self.assertEqual(len(self.given(emp)), 1)

	def test_a_leave_period(self):
		"""The leave year of the settings can be the company's Leave Period."""
		self.settings(allocation_period="Leave Period", leave_policy_men=self.leave_policy_men, leave_policy_women=self.leave_policy_women)
		frappe.db.delete("Leave Period", {"company": COMPANY})
		for start, end in (("2026-01-01", "2026-06-30"), ("2026-07-01", "2027-06-30")):
			frappe.get_doc(
				{"doctype": "Leave Period", "company": COMPANY, "from_date": start, "to_date": end, "is_active": 1}
			).insert()
		emp = make_employee("2026-03-01").name
		with on_day("2026-03-01"):
			self.contract(emp)
		self.assertEqual(self.given(emp), [("Men", "2026-03-01", "2026-06-30")])
		with on_day("2026-06-10"):
			daily.renew_leaves()
		self.assertEqual(self.given(emp)[1:], [("Men", "2026-07-01", "2027-06-30")])
