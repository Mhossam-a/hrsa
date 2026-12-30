"""The other leaves of the Labor Law: one click for the types and the policies, and what the law says
about each request."""

from unittest.mock import patch

import frappe

from ksa_leave_tickets import ksa_law
from ksa_leave_tickets.ksa_mobile_app.api import leave as mobile
from ksa_leave_tickets.ksa_my_page import api as my_page
from ksa_leave_tickets.leaves import (
	CLOSE_FAMILY,
	EXAM,
	HAJJ,
	IDDAH,
	KIND,
	LEAVES,
	MARRIAGE,
	MATERNITY,
	PATERNITY,
	SIBLING,
	SICK,
	policy,
	rules,
	setup,
	sick,
)
from ksa_leave_tickets.patches import close_family_leave
from ksa_leave_tickets.tests.leaves import SICK_TYPE, OneClickCase, allocate, on_day, policy_type
from ksa_leave_tickets.tests.utils import ANNUAL, COMPANY, LWP, ensure_leave_type, make_employee, make_leave


class TestOneClick(OneClickCase):
	def test_types_and_policies(self):
		self.assertEqual(setup.overview()["missing"], len(LEAVES) - 1)
		self.one_click()
		both = {SICK: 120, MARRIAGE: 5, CLOSE_FAMILY: 5, "Bereavement Leave (Brother or Sister)": 3, HAJJ: 15}
		self.assertEqual(self.days(self.leave_policy_men), both | {PATERNITY: 3})
		self.assertEqual(self.days(self.leave_policy_women), both | {MATERNITY: 84})
		self.assertEqual([frappe.db.get_value("Leave Policy", p, "docstatus") for p in (self.leave_policy_men, self.leave_policy_women)], [1, 1])
		for kind in LEAVES:
			name = policy_type(kind)
			about = frappe.get_doc("Leave Type", name)
			self.assertEqual((about.is_lwp, about.is_ppl, about.is_carry_forward, about.allow_over_allocation), (0, 0, 0, 1), kind)
		self.assertEqual(policy_type(SICK), SICK_TYPE)  # the one that was marked before
		seen = setup.overview()
		self.assertEqual((seen["missing"], [r["men"] for r in seen["rows"] if r["kind"] == SICK]), (0, [120]))
		self.assertFalse(any(r["less"] for r in seen["rows"]))

		again = self.one_click()
		self.assertEqual((again["new"], again["policies"], len(again["existing"])), ([], [], len(LEAVES)))

	def test_a_leave_type_of_hrms_is_used(self):
		"""Sick Leave comes with HRMS: it is marked, and not made a second time."""
		frappe.db.set_value("Leave Type", SICK_TYPE, KIND, None)
		ensure_leave_type("Sick Leave", allow_negative=0)
		row = next(r for r in setup.proposal() if r["kind"] == SICK)
		self.assertEqual(row["leave_type"], "Sick Leave")
		self.one_click()
		self.assertEqual(frappe.db.get_value("Leave Type", "Sick Leave", [KIND, "allow_negative", "allow_over_allocation"]), (SICK, 1, 1))

	def old_types(self):
		"""The rows of the dialog for a sick leave of 30 days and a maternity leave of 70, as companies had them."""
		frappe.db.set_value("Leave Type", SICK_TYPE, KIND, None)
		ensure_leave_type("_KSA Old Sick", max_leaves_allowed=30, max_continuous_days_allowed=30)
		ensure_leave_type("_KSA Old Maternity", max_leaves_allowed=70, is_optional_leave=1)
		return {SICK: {"leave_type": "_KSA Old Sick"}, MATERNITY: {"leave_type": "_KSA Old Maternity"}}

	def limits(self, name):
		return frappe.db.get_value("Leave Type", name, ["max_leaves_allowed", "max_continuous_days_allowed", "is_optional_leave"])

	def test_the_limits_of_an_old_leave_type_are_raised(self):
		"""HRMS refuses a policy above the maximum of the leave type, a request above its consecutive days, and an
		optional leave without a list of optional holidays."""
		self.one_click(**self.old_types())
		self.assertEqual(self.limits("_KSA Old Sick"), (120, 120, 0))
		self.assertEqual(self.limits("_KSA Old Maternity"), (84, 0, 0))  # 0 is no limit, and it stays
		self.assertEqual((self.days(self.leave_policy_men)[SICK], self.days(self.leave_policy_women)[MATERNITY]), (120, 84))
		woman = make_employee("2020-01-01", gender="Female").name
		make_leave(woman, "2026-01-01", "2026-02-09", "_KSA Old Sick")
		make_leave(woman, "2026-03-01", "2026-05-23", "_KSA Old Maternity")

	def test_a_limit_is_never_lowered(self):
		kept = {MARRIAGE: ensure_leave_type("_KSA Old Marriage", max_leaves_allowed=10, max_continuous_days_allowed=3)}
		kept[EXAM] = ensure_leave_type("_KSA Old Exams", max_leaves_allowed=5)  # for as long as the exams take
		frappe.db.set_value("Leave Type", SICK_TYPE, {"max_leaves_allowed": 30, "allow_negative": 0})  # marked by HR before
		self.one_click(**{kind: {"leave_type": doc.name} for kind, doc in kept.items()} | {SICK: {"days": 120.5, "leave_type": SICK_TYPE}})
		self.assertEqual(self.limits("_KSA Old Marriage"), (10, 5, 0))
		self.assertEqual(self.limits("_KSA Old Exams"), (5, 0, 0))
		self.assertEqual(self.limits(SICK_TYPE), (121, 0, 0))
		self.assertEqual(frappe.db.get_value("Leave Type", SICK_TYPE, "allow_negative"), 0)

	def test_the_dialog_says_what_will_change(self):
		"""Every limit is in the dialog before Add, and nothing changes until then."""
		old = self.old_types()
		rows = [row | old.get(row["kind"], {}) for row in setup.proposal()]
		most, in_a_row = "Maximum Leave Allocation Allowed per Leave Period", "Maximum Consecutive Leaves Allowed"
		*raised, unticked = setup.changes(rows)
		self.assertEqual(
			raised,
			[
				f"_KSA Old Sick: {most} goes up from 30 to 120",
				f"_KSA Old Sick: {in_a_row} goes up from 30 to 120",
				f"_KSA Old Maternity: {most} goes up from 70 to 84",
			],
		)
		self.assertRegex(unticked, "^_KSA Old Maternity: .*(?i:optional).* is unticked$")  # HRMS 16 has another name for it
		self.assertEqual((self.limits("_KSA Old Sick"), self.limits("_KSA Old Maternity")), ((30, 30, 0), (70, 0, 1)))
		self.assertEqual(setup.changes([row | {"add": 0} for row in rows]), [])
		self.assertEqual(setup.changes([row | {"days": 20} for row in rows if row["kind"] == SICK]), [])
		setup.create(rows)
		self.assertEqual(setup.changes(rows), [])

	def test_what_cannot_be_used(self):
		for name, says in ((LWP, "another kind of leave"), (ANNUAL, "is the annual leave")):
			with self.assertRaisesRegex(frappe.ValidationError, says):
				self.one_click(**{HAJJ: {"leave_type": name}})
		with self.assertRaisesRegex(frappe.ValidationError, "chosen for two leaves"):
			ensure_leave_type("_KSA Family")
			self.one_click(**{HAJJ: {"leave_type": "_KSA Family"}, EXAM: {"leave_type": "_KSA Family"}})
		with self.assertRaisesRegex(frappe.ValidationError, "enter the number of days"):
			self.one_click(**{MARRIAGE: {"days": 0}})

	def test_only_what_is_ticked(self):
		self.one_click(**{kind: {"add": 0} for kind in LEAVES if kind not in (SICK, MARRIAGE)} | {MARRIAGE: {"days": 3}})
		self.assertEqual(self.days(self.leave_policy_men), {SICK: 120, MARRIAGE: 3})
		row = next(r for r in setup.overview()["rows"] if r["kind"] == MARRIAGE)
		self.assertEqual((row["men"], row["less"]), (3, True))

	def test_names_in_the_language_of_the_site(self):
		frappe.db.set_single_value("System Settings", "language", "ar")
		frappe.db.set_value("Leave Type", SICK_TYPE, KIND, None)
		self.one_click(**{SICK: {"leave_type": SICK_TYPE}})
		self.assertEqual(policy_type(MARRIAGE), frappe._(MARRIAGE, lang="ar"))
		self.assertNotEqual(policy_type(MARRIAGE), MARRIAGE)
		self.assertIn("رجال", policy.title(self.leave_policy_men))

	def test_leave_types_marked_before_the_name_changed(self):
		"""Article 113: the spouse, the ascendants and the descendants. A type keeps its own name."""
		old = close_family_leave.BEFORE
		mine, other = ensure_leave_type(old).name, ensure_leave_type("_KSA Sibling", **{KIND: SIBLING}).name
		frappe.db.set_value("Leave Type", mine, KIND, old)
		close_family_leave.execute()
		self.assertEqual([frappe.db.get_value("Leave Type", name, KIND) for name in (mine, other)], [CLOSE_FAMILY, SIBLING])
		row = next(r for r in setup.overview()["rows"] if r["kind"] == CLOSE_FAMILY)
		self.assertEqual(row["types"], [old])
		for word in ("spouse", "ascendant", "grandparents", "descendant", "grandchildren"):
			self.assertIn(word, row["law"])
		self.assertEqual(frappe._(old, lang="ar"), frappe._(CLOSE_FAMILY, lang="ar"))  # an Arabic desk reads both

	def test_the_settings_check_the_policies(self):
		self.one_click()
		draft = frappe.get_doc(
			{"doctype": "Leave Policy", "title": "Draft", "leave_policy_details": [{"leave_type": SICK_TYPE, "annual_allocation": 5}]}
		).insert()
		with self.assertRaisesRegex(frappe.ValidationError, "is not submitted"):
			self.settings(leave_policy_men=draft.name)
		draft.append("leave_policy_details", {"leave_type": ANNUAL, "annual_allocation": 21})
		draft.submit()
		with self.assertRaisesRegex(frappe.ValidationError, "also gives <strong>_KSA Annual"):
			self.settings(leave_policy_men=draft.name)


class TestRules(OneClickCase):
	def setUp(self):
		super().setUp()
		self.one_click()
		self.plain = patch.object(rules, "can_override", return_value=False)

	def ask(self, employee, kind, start, end):
		return frappe.get_doc(
			{
				"doctype": "Leave Application", "employee": employee, "leave_type": policy_type(kind), "from_date": start, "to_date": end,
				"posting_date": start, "company": COMPANY, "status": "Open",
			}
		).insert()

	def test_hajj_once_after_two_years(self):
		emp = make_employee("2024-07-01").name
		allocate(emp, policy_type(HAJJ), 15)
		with self.plain:
			with self.assertRaisesRegex(frappe.ValidationError, "after two years of service"):
				self.ask(emp, HAJJ, "2026-05-20", "2026-06-01")
			first = self.ask(emp, HAJJ, "2026-07-01", "2026-07-10")
			with self.assertRaisesRegex(frappe.ValidationError, f"once in the whole service.*{first.name}"):
				self.ask(emp, HAJJ, "2026-08-01", "2026-08-03")
			self.assertEqual(rules.not_for(emp), {policy_type(HAJJ)})
			first.status = "Rejected"
			first.save()
			self.ask(emp, HAJJ, "2026-08-01", "2026-08-10")
		self.assertEqual(rules.not_for(make_employee("2020-01-01").name), set())
		self.assertEqual(rules.not_for(make_employee("2025-06-01", ksa_service_start_date="2019-01-01").name), set())

	def test_men_and_women(self):
		man, woman = make_employee("2020-01-01").name, make_employee("2020-01-01", gender="Female").name
		other = make_employee("2020-01-01", gender=self.gender("Prefer not to say")).name
		with self.plain:
			with self.assertRaisesRegex(frappe.ValidationError, "women only"):
				self.ask(man, MATERNITY, "2026-03-01", "2026-03-30")
			with self.assertRaisesRegex(frappe.ValidationError, "men only"):
				self.ask(woman, PATERNITY, "2026-03-01", "2026-03-02")
			self.ask(woman, MATERNITY, "2026-03-01", "2026-05-23")
			self.ask(woman, IDDAH, "2026-07-01", "2026-11-07")
			self.ask(other, PATERNITY, "2026-03-01", "2026-03-02")  # nobody is refused for what is not known

	def gender(self, name):
		if not frappe.db.exists("Gender", name):
			frappe.get_doc({"doctype": "Gender", "gender": name}).insert()
		return name

	def test_the_days_of_one_event(self):
		emp = make_employee("2020-01-01").name
		allocate(emp, policy_type(MARRIAGE), 5)
		with self.plain:
			with self.assertRaisesRegex(frappe.ValidationError, "at most 5, and this one has 6"):
				self.ask(emp, MARRIAGE, "2026-03-01", "2026-03-06")
			self.ask(emp, MARRIAGE, "2026-03-01", "2026-03-05")
			self.ask(emp, MARRIAGE, "2026-10-01", "2026-10-05")  # another one in the same year is not refused
			allocate(emp, policy_type(PATERNITY), 10)  # the company gives more than the law
			self.ask(emp, PATERNITY, "2026-04-01", "2026-04-10")

	def test_an_hr_manager_can_save_an_exception(self):
		emp = make_employee("2025-07-01").name
		allocate(emp, policy_type(HAJJ), 15)
		self.said()
		leave = self.ask(emp, HAJJ, "2026-05-20", "2026-05-25")
		self.assertIn("exception", self.said())
		with self.plain:  # and the approver, who is not one, approves it
			leave.status = "Approved"
			leave.submit()

	def test_other_types_are_left_alone(self):
		emp = make_employee("2026-01-01").name
		with self.plain:
			make_leave(emp, "2026-03-01", "2026-05-30", LWP)
			make_leave(emp, "2026-06-01", "2026-06-30", SICK_TYPE)

	def test_an_arabic_site(self):
		for name in ("ذكر", "أنثى"):
			self.gender(name)
		self.assertEqual(rules.gender_of(make_employee("2020-01-01", gender="ذكر").name), ksa_law.MEN)
		self.assertEqual(rules.gender_of(make_employee("2020-01-01", gender="أنثى").name), ksa_law.WOMEN)


class TestEmployeePages(OneClickCase):
	"""The mobile app, My Page and the request form: what an employee sees of these leaves."""

	def setUp(self):
		super().setUp()
		self.one_click()
		self.settings(leave_policy_men=self.leave_policy_men, leave_policy_women=self.leave_policy_women)
		user = frappe.get_doc(
			{"doctype": "User", "email": "leaves.me@example.com", "first_name": "Me", "send_welcome_email": 0, "user_type": "System User"}
		).insert()
		user.add_roles("Employee")
		self.me = make_employee("2025-06-01", user_id=user.name)
		for leave_type, days in ((policy_type(MARRIAGE), 5), (policy_type(HAJJ), 15), (SICK_TYPE, 120), (ANNUAL, 21)):
			allocate(self.me.name, leave_type, days)
		self.other = make_employee("2020-01-01").name
		frappe.set_user(user.name)

	def test_the_leaves_to_choose_from(self):
		"""The annual leave first, and no Hajj leave before two years of service."""
		for day, hajj in (("2026-03-01", False), ("2027-06-01", True)):
			with on_day(day), patch.object(mobile, "nowdate", return_value="2026-03-01"):
				seen = mobile.overview()
				card = my_page.leave_card(self.me)
			names = [x["name"] for x in seen["leave_types"]]
			self.assertEqual((names[:3], policy_type(HAJJ) in names), ([ANNUAL, SICK_TYPE, policy_type(MARRIAGE)], hajj))
			for rows in (seen["balances"], card["balances"]):
				self.assertEqual((rows[0]["leave_type"], policy_type(HAJJ) in [r["leave_type"] for r in rows]), (ANNUAL, hajj))
				self.assertIn((SICK_TYPE, 120), [(r["leave_type"], r["remaining"]) for r in rows])

	def test_the_pay_and_the_rules_before_sending(self):
		sick_leave = mobile.preview(SICK_TYPE, "2026-03-01", "2026-04-10")
		self.assertIn("30 in full, 11 at 75%", sick_leave["pay"])
		self.assertEqual((sick_leave["days"], sick_leave["problem"], sick_leave["sufficient"]), (41, None, True))
		marriage = mobile.preview(policy_type(MARRIAGE), "2026-03-01", "2026-03-06")
		self.assertIn("at most 5", marriage["problem"])
		self.assertIsNone(marriage["pay"])
		with on_day("2026-03-01"):
			self.assertIn("after two years of service", mobile.preview(policy_type(HAJJ), "2026-05-20", "2026-05-30")["problem"])
		self.assertIn("30 بأجر كامل", mobile.preview(SICK_TYPE, "2026-03-01", "2026-04-10", lang="ar")["pay"])

	def test_the_note_is_for_who_may_see_it(self):
		self.assertIn("5 in full", sick.explain(self.me.name, SICK_TYPE, "2026-03-01", "2026-03-05"))
		self.assertIsNone(sick.explain(self.other, SICK_TYPE, "2026-03-01", "2026-03-05"))
