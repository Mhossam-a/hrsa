"""The employment contract: one submission sets the salary, leave category, tickets, shift and
holiday list; a cancellation puts everything back."""

import json

import frappe
from frappe.utils import add_days, add_months, get_first_day, getdate, today

from ksa_leave_tickets.contracts import CONTRACT, current, daily, plan
from ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_employment_contract import (
	ksa_employment_contract as screen,
)
from ksa_leave_tickets.ksa_leave_tickets.report.ksa_employment_contracts.ksa_employment_contracts import (
	execute,
)
from ksa_leave_tickets.tests.utils import (
	COMPANY,
	DESTINATION,
	HOLIDAYS,
	STRUCTURE,
	BaseTestCase,
	assign_salary,
	ensure_basics,
	ensure_structure,
	ensure_ticket_policy,
	make_employee,
)

SSA = "Salary Structure Assignment"
TODAY = getdate(today())
MONTH = getdate(get_first_day(TODAY))  # the first of this month: never "in the middle of a month"
POLICY = "_KSA Contract Tickets"
FAMILY = [
	{"dependent_name": "Sara", "relation": "Spouse", "date_of_birth": "1992-05-01", "ticket_eligible": 1},
	{"dependent_name": "Omar", "relation": "Child", "date_of_birth": "2021-02-01", "ticket_eligible": 1},
]
V16 = bool(frappe.db and frappe.db.exists("DocType", "Holiday List Assignment"))


def ensure_shift(name, start, end):
	if not frappe.db.exists("Shift Type", name):
		frappe.get_doc({"doctype": "Shift Type", "name": name, "__newname": name, "start_time": start, "end_time": end}).insert()
	return name


def ensure_category(name, before, after=None):
	if not frappe.db.exists("KSA Leave Category", name):
		frappe.get_doc(
			{
				"doctype": "KSA Leave Category",
				"category_name": name,
				"same_days_every_year": 0 if after else 1,
				"days_before_threshold": before,
				"days_after_threshold": after or before,
				"threshold_years": 5 if after else 0,
			}
		).insert()
	return name


def ensure_holidays(name, first, last):
	if not frappe.db.exists("Holiday List", name):
		frappe.get_doc({"doctype": "Holiday List", "holiday_list_name": name, "from_date": first, "to_date": last}).insert()
	return name


def make_contract(employee, submit=True, **values):
	start = values.pop("start_date", MONTH)
	doc = frappe.get_doc(
		{
			"doctype": CONTRACT,
			"employee": employee,
			"contract_type": "Fixed Term",
			"start_date": start,
			"end_date": add_days(add_months(start, 12), -1),
			**values,
		}
	).insert()
	if submit:
		doc.submit()
	return doc


def renew(employee, action="Renewal", submit=True, **values):
	"""What the Renew and Change Terms buttons do."""
	data = screen.prefill(employee, action)
	data.pop("__keep_today")
	doc = frappe.get_doc({"doctype": CONTRACT, "employee": employee, **data, **values}).insert()
	if submit:
		doc.submit()
	return doc


def salaries(employee):
	return frappe.get_all(
		SSA, {"employee": employee, "docstatus": 1}, ["name", "salary_structure", "base", "from_date"], order_by="from_date"
	)


def shifts(employee, docstatus=1):
	return frappe.get_all(
		"Shift Assignment",
		{"employee": employee, "docstatus": docstatus},
		["name", "shift_type", "start_date", "end_date", "status"],
		order_by="start_date",
	)


def own_holidays(employee, on=None):
	return current.holiday_list_on(employee, on or TODAY)[0]


class TestContracts(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		ensure_basics()
		ensure_structure()
		cls.morning = ensure_shift("_KSA Morning", "08:00:00", "16:00:00")
		cls.evening = ensure_shift("_KSA Evening", "16:00:00", "23:00:00")
		cls.thirty = ensure_category("_KSA 30 Days", 30)
		cls.law = ensure_category("_KSA By Law", 21, 30)
		cls.other_list = ensure_holidays("_KSA Other Holidays", "2024-01-01", "2030-12-31")
		frappe.db.set_single_value("HR Settings", "allow_multiple_shift_assignments", 0)

	def setUp(self):
		frappe.set_user("Administrator")
		ensure_ticket_policy(POLICY)

	def full(self, employee, **values):
		data = {
			"salary_structure": STRUCTURE,
			"base": 8000,
			"leave_category": self.thirty,
			"tickets_for": "Employee and Family",
			"ticket_policy": POLICY,
			"ticket_destination": DESTINATION,
			"family": [dict(r) for r in FAMILY],
			"shift_type": self.morning,
			"holiday_list": self.other_list,
			"probation_days": 90,
			"notice_days": 60,
		}
		return make_contract(employee, **{**data, **values})

	# ------------------------------------------------------------------------- one submission

	def test_new_employee_gets_everything(self):
		emp = make_employee(MONTH, holiday_list=None)
		doc = self.full(emp.name)
		self.assertEqual([(s.salary_structure, s.base, getdate(s.from_date)) for s in salaries(emp.name)], [(STRUCTURE, 8000, MONTH)])
		self.assertEqual([(s.shift_type, getdate(s.start_date), s.end_date) for s in shifts(emp.name)], [(self.morning, MONTH, None)])
		self.assertEqual(own_holidays(emp.name), self.other_list)
		emp.reload()
		self.assertEqual([(r.leave_category, getdate(r.from_date)) for r in emp.ksa_leave_categories], [(self.thirty, MONTH)])
		self.assertEqual((emp.ksa_ticket_policy, emp.ksa_ticket_destination), (POLICY, DESTINATION))
		self.assertEqual([(r.dependent_name, r.ticket_eligible) for r in emp.ksa_dependents], [("Sara", 1), ("Omar", 1)])
		self.assertEqual(getdate(emp.contract_end_date), getdate(doc.end_date))
		self.assertEqual(emp.notice_number_of_days, 60)
		self.assertEqual(getdate(emp.final_confirmation_date), getdate(add_days(MONTH, 90)))
		self.assertEqual(getdate(doc.probation_end), getdate(add_days(MONTH, 89)))
		self.assertEqual(doc.status, "Active")
		self.assertEqual({r.result for r in doc.changes}, {"Done"})
		self.assertEqual(len(doc.changes), 8)

	def test_cancel_puts_everything_back(self):
		emp = make_employee(MONTH, holiday_list=None, notice_number_of_days=15)
		before = emp.as_dict()
		doc = self.full(emp.name)
		doc.reload()
		doc.cancel()
		self.assertEqual((salaries(emp.name), shifts(emp.name), own_holidays(emp.name)), ([], [], None))
		emp.reload()
		for field in ("contract_end_date", "notice_number_of_days", "final_confirmation_date", "ksa_ticket_policy", "ksa_ticket_destination"):
			self.assertEqual(emp.get(field), before.get(field), field)
		self.assertEqual((emp.ksa_leave_categories, emp.ksa_dependents), ([], []))
		doc.reload()
		self.assertEqual((doc.status, {r.result for r in doc.changes}), ("Cancelled", {"Undone"}))
		# an amended copy starts clean and can be submitted again
		again = frappe.copy_doc(doc)
		again.amended_from, again.docstatus = doc.name, 0
		again.insert()
		self.assertEqual((again.status, again.changes), ("Draft", []))
		again.submit()
		self.assertEqual(len(salaries(emp.name)), 1)

	def test_the_id_and_the_iqama_are_written_on_the_employee(self):
		emp = make_employee("2024-01-01").name
		card = lambda: frappe.db.get_value("Employee", emp, ["ksa_id_number", "ksa_iqama_expiry", "ksa_nationality_group"])  # noqa: E731
		soon, later = add_days(getdate(today()), 3), add_days(getdate(today()), 400)
		doc = make_contract(emp, id_number=" 2098765437 ", iqama_expiry=soon)
		self.assertEqual(card(), ("2098765437", soon, "Non-Saudi"))
		self.assertEqual([(r.part, r.result) for r in doc.changes if r.part == "identity"], [("identity", "Done")] * 2)
		self.assertIn("3 days left", " ".join(plan.build(doc).notes))
		doc.cancel()
		self.assertEqual(card()[:2], (None, None))

		# a new contract shows them, and one filled in before a renewal doesn't bring the old date back
		frappe.db.set_value("Employee", emp, {"ksa_id_number": "2098765437", "ksa_iqama_expiry": soon})
		self.assertEqual([str(screen.prefill(emp)[f]) for f in ("id_number", "iqama_expiry")], ["2098765437", str(soon)])
		draft = make_contract(emp, submit=False, id_number="2098765437", iqama_expiry=soon)
		self.assertEqual([r.action for r in plan.build(draft).rows if r.part == "identity"], ["", ""])
		frappe.db.set_value("Employee", emp, "ksa_iqama_expiry", later)
		self.assertIn("later Iqama expiry", " ".join(plan.build(draft).notes))
		draft.submit()
		self.assertEqual(card()[1], later)

	def test_a_saudi_contract_keeps_no_iqama(self):
		doc = make_contract(make_employee("2024-01-01").name, submit=False, id_number="1012345672", iqama_expiry=add_days(today(), 90))
		self.assertEqual((doc.id_number, doc.iqama_expiry), ("1012345672", None))
		self.assertRaisesRegex(frappe.ValidationError, "Hijri", make_contract, make_employee("2024-01-01").name, iqama_expiry="1448-07-20")

	def test_empty_parts_are_not_touched(self):
		emp = make_employee(MONTH, ksa_ticket_policy=POLICY, ksa_dependents=[dict(r) for r in FAMILY])
		assign_salary(emp.name, 5000, MONTH)
		doc = make_contract(emp.name)
		self.assertEqual([r.part for r in doc.changes], ["dates"])
		emp.reload()
		self.assertEqual((emp.ksa_ticket_policy, len(emp.ksa_dependents), len(salaries(emp.name))), (POLICY, 2, 1))

	def test_same_terms_create_nothing(self):
		emp = make_employee("2024-01-01", holiday_list=None)
		first = self.full(emp.name)
		data = screen.prefill(emp.name, "Change of Terms")
		self.assertEqual((data["salary_structure"], data["base"], data["leave_category"]), (STRUCTURE, 8000, self.thirty))
		self.assertEqual((data["tickets_for"], data["shift_type"], data["holiday_list"]), ("Employee and Family", self.morning, self.other_list))
		change = renew(emp.name, "Change of Terms")
		self.assertEqual(change.changes, [])
		self.assertEqual((change.previous_contract, change.start_date), (first.name, getdate(first.start_date)))
		self.assertEqual((len(salaries(emp.name)), len(shifts(emp.name))), (1, 1))

	def test_one_error_leaves_nothing_behind(self):
		emp = make_employee(MONTH, holiday_list=None)
		doc = self.full(emp.name, submit=False)
		frappe.db.savepoint("before_submit")
		original = frappe.get_doc("Employee", emp.name)
		broken = lambda *a, **k: frappe.throw("no shift today")  # noqa: E731
		from ksa_leave_tickets.contracts import apply

		kept = apply.DO["shift"]
		apply.DO["shift"] = broken
		try:
			self.assertRaises(frappe.ValidationError, doc.submit)
		finally:
			apply.DO["shift"] = kept
			frappe.db.rollback(save_point="before_submit")  # as the request does
		self.assertEqual(salaries(emp.name), [])
		self.assertEqual(frappe.get_doc("Employee", emp.name).modified, original.modified)

	# -------------------------------------------------------------------------- change, renewal

	def test_change_of_terms(self):
		emp = make_employee("2024-01-01", holiday_list=None)
		first = self.full(emp.name, start_date=add_months(MONTH, -2))
		change = renew(
			emp.name, "Change of Terms", effective_from=MONTH, base=9500, shift_type=self.evening, leave_category=self.law,
			tickets_for="Employee Only",
		)
		self.assertEqual([s.base for s in salaries(emp.name)], [8000, 9500])
		self.assertEqual(
			[(s.shift_type, s.end_date and getdate(s.end_date)) for s in shifts(emp.name)],
			[(self.morning, getdate(add_days(MONTH, -1))), (self.evening, None)],
		)
		emp.reload()
		self.assertEqual([r.leave_category for r in emp.ksa_leave_categories], [self.thirty, self.law])
		# the family stays on the record, without tickets
		self.assertEqual([(r.dependent_name, r.ticket_eligible) for r in emp.ksa_dependents], [("Sara", 0), ("Omar", 0)])
		self.assertEqual((change.renewal_no, frappe.db.get_value(CONTRACT, first.name, "status")), (0, "Replaced"))

		self.assertRaises(frappe.ValidationError, frappe.get_doc(CONTRACT, first.name).cancel)  # the newer one first
		change.reload()
		change.cancel()
		self.assertEqual([s.base for s in salaries(emp.name)], [8000])
		self.assertEqual([(s.shift_type, s.end_date, s.status) for s in shifts(emp.name)], [(self.morning, None, "Active")])
		emp.reload()
		self.assertEqual([r.ticket_eligible for r in emp.ksa_dependents], [1, 1])
		self.assertEqual(frappe.db.get_value(CONTRACT, first.name, "status"), "Active")

	def test_renewal_dates_and_count(self):
		emp = make_employee("2024-01-01")
		first = make_contract(emp.name, start_date=getdate("2025-07-01"), end_date="2026-06-30")
		self.assertEqual(first.status, "Ended" if TODAY > getdate("2026-06-30") else "Active")
		second = renew(emp.name)
		self.assertEqual((second.start_date, second.end_date), (getdate("2026-07-01"), getdate("2027-06-30")))
		self.assertEqual((second.contract_action, second.previous_contract, second.renewal_no), ("Renewal", first.name, 1))
		self.assertEqual(getdate(second.first_contract_start), getdate("2025-07-01"))

	def test_same_length(self):
		length = screen.same_length_after
		self.assertEqual(length("2025-01-01", "2026-12-31", "2027-01-01"), getdate("2028-12-31"))
		self.assertEqual(length("2026-02-15", "2026-08-14", "2026-08-15"), getdate("2027-02-14"))
		self.assertEqual(length("2024-03-01", "2025-02-28", "2025-03-01"), getdate("2026-02-28"))
		self.assertEqual(length("2026-01-01", "2026-01-10", "2026-01-11"), getdate("2026-01-20"))

	def test_future_renewal_waits_for_its_date(self):
		"""Dated records are made at once; the Employee's own fields wait."""
		emp = make_employee("2024-01-01", holiday_list=None)
		self.full(emp.name, start_date=add_months(MONTH, -11), end_date=add_days(add_months(MONTH, 1), -1), tickets_for="No Tickets")
		doc = renew(
			emp.name, base=9000, tickets_for="Employee and Family", ticket_policy=POLICY, ticket_destination=DESTINATION,
			family=[dict(r) for r in FAMILY],
		)
		start = getdate(doc.start_date)
		self.assertEqual((start, doc.status), (getdate(add_months(MONTH, 1)), "Not Started"))
		self.assertEqual(getdate(salaries(emp.name)[-1].from_date), start)
		self.assertIsNone(frappe.db.get_value("Employee", emp.name, "ksa_ticket_policy"))
		self.assertEqual({r.part: r.result for r in doc.changes}["tickets"], "Waiting")
		self.assertEqual(getdate(doc.waiting_from), start)
		self.assertEqual(getdate(frappe.db.get_value("Employee", emp.name, "contract_end_date")), getdate(doc.end_date))

		daily.apply_due()  # not yet
		self.assertIsNone(frappe.db.get_value("Employee", emp.name, "ksa_ticket_policy"))
		frappe.db.set_value(CONTRACT, doc.name, "waiting_from", TODAY)
		daily.apply_due()
		doc.reload()
		self.assertIsNone(doc.waiting_from)
		self.assertEqual({r.part: r.result for r in doc.changes}["tickets"], "Done")
		emp.reload()
		self.assertEqual((emp.ksa_ticket_policy, len(emp.ksa_dependents)), (POLICY, 2))
		doc.cancel()
		self.assertIsNone(frappe.db.get_value("Employee", emp.name, "ksa_ticket_policy"))

	def test_waiting_part_cancelled_before_its_date(self):
		emp = make_employee("2024-01-01")
		doc = make_contract(
			emp.name, start_date=add_months(MONTH, 1), tickets_for="Employee Only", ticket_policy=POLICY, ticket_destination=DESTINATION
		)
		self.assertEqual({r.part: r.result for r in doc.changes}["tickets"], "Waiting")
		doc.cancel()
		self.assertEqual((doc.waiting_from, {r.part: r.result for r in doc.changes}["tickets"]), (None, "Undone"))
		daily.apply_due()
		self.assertIsNone(frappe.db.get_value("Employee", emp.name, "ksa_ticket_policy"))

	# --------------------------------------------------------------------- what stops a submission

	def problems(self, doc):
		return " ".join(plan.build(doc).problems)

	def test_second_new_contract_is_refused(self):
		emp = make_employee("2024-01-01")
		first = make_contract(emp.name)
		doc = make_contract(emp.name, submit=False, start_date=add_months(MONTH, 1))
		self.assertIn(first.name, self.problems(doc))
		self.assertRaises(frappe.ValidationError, doc.submit)

	def test_renewal_needs_an_ended_fixed_term(self):
		emp = make_employee("2024-01-01")
		doc = make_contract(emp.name, submit=False, contract_action="Renewal")
		self.assertIn("New Contract", self.problems(doc))
		first = make_contract(emp.name)
		overlap = make_contract(emp.name, submit=False, contract_action="Renewal", start_date=add_months(MONTH, 2))
		self.assertIn(first.name, self.problems(overlap))
		self.assertEqual(overlap.previous_contract, first.name)
		first.cancel()
		make_contract(emp.name, contract_type="Open-Ended")
		self.assertEqual(screen.prefill(emp.name, "Renewal")["contract_action"], "Change of Terms")

	def test_dates_are_checked(self):
		emp = make_employee(MONTH)
		self.assertRaises(frappe.ValidationError, make_contract, emp.name, end_date=add_days(MONTH, -1))
		self.assertRaises(frappe.ValidationError, make_contract, emp.name, effective_from=add_days(MONTH, -1))
		self.assertRaises(frappe.ValidationError, make_contract, emp.name, effective_from=add_months(MONTH, 13))
		self.assertRaises(frappe.ValidationError, make_contract, emp.name, end_date=None)
		early = make_contract(emp.name, submit=False, start_date=add_months(MONTH, -1))
		self.assertRaises(frappe.ValidationError, early.submit)

	def test_salary_problems(self):
		emp = make_employee("2024-01-01")
		assign_salary(emp.name, 5000, MONTH)
		doc = make_contract(emp.name, submit=False, salary_structure=STRUCTURE, base=6000)
		self.assertIn("already starts on", self.problems(doc))
		self.assertRaises(frappe.ValidationError, doc.submit)
		doc.base = 5000
		self.assertEqual(self.problems(doc), "")
		doc.effective_from, doc.base = add_days(MONTH, 14), 6000
		self.assertIn("inside a month", " ".join(plan.build(doc).notes))

	def test_shift_on_the_same_day_is_refused(self):
		emp = make_employee("2024-01-01")
		self.shift(emp.name, self.morning, MONTH)
		doc = make_contract(emp.name, submit=False, shift_type=self.evening)
		self.assertIn("already starts on", self.problems(doc))
		doc.shift_type = self.morning
		self.assertEqual(self.problems(doc), "")

	def shift(self, employee, shift_type, start, end=None):
		doc = frappe.get_doc(
			{"doctype": "Shift Assignment", "employee": employee, "company": COMPANY, "shift_type": shift_type, "start_date": start, "end_date": end}
		).insert()
		doc.submit()
		return doc

	def test_shift_stops_before_a_later_one(self):
		emp = make_employee("2024-01-01")
		later = getdate(add_months(MONTH, 2))
		self.shift(emp.name, self.evening, later)
		doc = make_contract(emp.name, shift_type=self.morning)
		self.assertEqual(getdate(shifts(emp.name)[0].end_date), getdate(add_days(later, -1)))
		doc.cancel()
		self.assertEqual([s.shift_type for s in shifts(emp.name)], [self.evening])

	def test_default_shift_needs_no_assignment(self):
		emp = make_employee("2024-01-01", default_shift=self.morning)
		self.assertEqual(screen.prefill(emp.name)["shift_type"], self.morning)
		make_contract(emp.name, shift_type=self.morning)
		self.assertEqual(shifts(emp.name), [])

	def test_ticket_problems(self):
		alone = "_KSA Employee Only Tickets"
		ensure_ticket_policy(alone, covers_spouse=0, covers_children=0)
		emp = make_employee("2024-01-01")
		doc = make_contract(emp.name, submit=False, tickets_for="Employee and Family", ticket_policy=alone, family=[dict(FAMILY[0])])
		self.assertIn("covers the employee only", self.problems(doc))
		doc.ticket_policy = POLICY
		self.assertEqual(self.problems(doc), "")
		doc.set("family", [])
		self.assertIn("Add the family", self.problems(doc))
		doc.ticket_policy = None
		self.assertIn("Choose the Ticket Policy", self.problems(doc))

	def test_family_member_outside_the_policy_is_named(self):
		emp = make_employee("2024-01-01")
		family = [*FAMILY, {"dependent_name": "Adam", "relation": "Child", "date_of_birth": "2000-01-01", "ticket_eligible": 1}]
		doc = make_contract(
			emp.name, submit=False, tickets_for="Employee and Family", ticket_policy=POLICY, ticket_destination=DESTINATION,
			family=[dict(r) for r in family],
		)
		self.assertIn("Adam", " ".join(plan.build(doc).notes))

	def test_family_is_merged_not_deleted(self):
		emp = make_employee(
			"2024-01-01", ksa_ticket_policy=POLICY,
			ksa_dependents=[dict(FAMILY[0]), {"dependent_name": "Newborn", "relation": "Child", "date_of_birth": "2026-01-01", "ticket_eligible": 1}],
		)
		doc = make_contract(
			emp.name, tickets_for="Employee and Family", ticket_policy=POLICY, ticket_destination=DESTINATION, family=[dict(r) for r in FAMILY]
		)
		emp.reload()
		self.assertEqual([(r.dependent_name, r.ticket_eligible) for r in emp.ksa_dependents], [("Sara", 1), ("Newborn", 0), ("Omar", 1)])
		doc.cancel()
		emp.reload()
		self.assertEqual([(r.dependent_name, r.ticket_eligible) for r in emp.ksa_dependents], [("Sara", 1), ("Newborn", 1)])

	def test_company_holiday_list_is_enough(self):
		emp = make_employee("2024-01-01", holiday_list=None)
		self.assertIsNone(screen.prefill(emp.name)["holiday_list"])
		doc = make_contract(emp.name, holiday_list=HOLIDAYS)
		self.assertNotIn("holidays", [r.part for r in doc.changes])

	def test_holiday_list_of_another_year(self):
		if not V16:
			return  # on v15 the list is one field of the Employee, without dates
		emp = make_employee("2024-01-01", holiday_list=None)
		old = ensure_holidays("_KSA Holidays 2024", "2024-01-01", "2024-12-31")
		doc = make_contract(emp.name, submit=False, holiday_list=old)
		self.assertIn("ended on", self.problems(doc))
		first = getdate(add_months(MONTH, 1))
		coming = ensure_holidays("_KSA Coming Holidays", first, add_days(add_months(first, 12), -1))
		doc.holiday_list = coming
		doc.submit()
		self.assertEqual((own_holidays(emp.name), own_holidays(emp.name, first)), (None, coming))

	# ---------------------------------------------------------------------- cancel when it is used

	def test_cancel_is_refused_after_a_salary_slip(self):
		emp = make_employee("2024-01-01")
		doc = make_contract(emp.name, salary_structure=STRUCTURE, base=8000)
		slip = frappe.get_doc(
			{"doctype": "Salary Slip", "employee": emp.name, "company": COMPANY, "posting_date": MONTH, "start_date": MONTH, "payroll_frequency": "Monthly"}
		)
		slip.insert()
		frappe.db.set_value("Salary Slip", slip.name, "docstatus", 1)  # the accounts are not the point here
		with self.assertRaises(frappe.ValidationError) as e:
			doc.cancel()
		self.assertIn(slip.name, str(e.exception))

	def test_cancel_is_refused_after_attendance(self):
		emp = make_employee("2024-01-01")
		doc = make_contract(emp.name, shift_type=self.morning)
		attendance = frappe.get_doc(
			{"doctype": "Attendance", "employee": emp.name, "company": COMPANY, "attendance_date": MONTH, "status": "Present", "shift": self.morning}
		).insert()
		attendance.submit()
		with self.assertRaises(frappe.ValidationError) as e:
			doc.cancel()
		self.assertIn(attendance.name, str(e.exception))

	def test_the_documents_of_the_family_survive_a_contract(self):
		"""Also when the contract was submitted before the dates became fields of the family."""
		documents = {"iqama_expiry": "2027-05-01", "passport_number": "A1", "passport_expiry": "2030-05-01"}
		emp = make_employee("2024-01-01", ksa_ticket_policy=POLICY, ksa_dependents=[FAMILY[0] | documents])
		doc = make_contract(
			emp.name, tickets_for="Employee and Family", ticket_policy=POLICY, ticket_destination=DESTINATION, family=[dict(r) for r in FAMILY]
		)
		kept_of = lambda: [[str(r.get(f) or "") for f in documents] for r in frappe.get_doc("Employee", emp.name).ksa_dependents]  # noqa: E731
		self.assertEqual(kept_of(), [[*documents.values()], ["", "", ""]])
		doc.reload()
		for row in doc.changes:
			kept = json.loads(row.undo or "{}")
			for side in ("new", "old"):
				if "ksa_dependents" in (kept.get(side) or {}):
					kept[side]["ksa_dependents"] = [r[:5] for r in kept[side]["ksa_dependents"]]
					row.db_set("undo", json.dumps(kept))
		doc.reload()
		doc.cancel()
		self.assertEqual(kept_of(), [[*documents.values()]])

	def test_undo_leaves_later_edits_alone(self):
		emp = make_employee("2024-01-01", holiday_list=None)
		doc = make_contract(
			emp.name, notice_days=60, salary_structure=STRUCTURE, base=8000, tickets_for="Employee Only", ticket_policy=POLICY,
			ticket_destination=DESTINATION,
		)
		frappe.get_doc(SSA, salaries(emp.name)[0].name).cancel()
		emp.reload()
		emp.notice_number_of_days = 45
		emp.save()
		doc.reload()
		doc.cancel()
		emp.reload()
		self.assertEqual((emp.notice_number_of_days, emp.ksa_ticket_policy, emp.contract_end_date), (45, None, None))
		results = {r.item: r.result for r in doc.changes}
		self.assertEqual((results["Salary"], results["Travel Tickets"]), ("Left As Is", "Undone"))

	# --------------------------------------------------------------------------------- prefill

	def test_prefill_for_someone_hired_long_ago(self):
		emp = make_employee("2020-01-01", contract_end_date="2030-01-01")
		assign_salary(emp.name, 7000)
		data = screen.prefill(emp.name)
		self.assertEqual((data["contract_action"], data["start_date"], data["effective_from"]), ("New Contract", None, TODAY))
		self.assertEqual((data["salary_structure"], data["base"], data["__keep_today"]), (STRUCTURE, 7000, 1))
		doc = make_contract(emp.name, submit=False, start_date=add_months(TODAY, -6), effective_from=TODAY, salary_structure=STRUCTURE, base=7000)
		self.assertEqual([r.part for r in plan.build(doc).rows if r.action], ["dates"])

	def test_prefill_from_the_grade(self):
		grade = "_KSA Grade A"
		if not frappe.db.exists("Employee Grade", grade):
			frappe.get_doc({"doctype": "Employee Grade", "__newname": grade, "name": grade, "default_salary_structure": STRUCTURE, "default_base_pay": 6500}).insert()
		emp = make_employee(TODAY, grade=grade)
		data = screen.prefill(emp.name)
		self.assertEqual((data["salary_structure"], data["base"], data["start_date"], data["effective_from"]), (STRUCTURE, 6500, TODAY, TODAY))
		self.assertEqual(data["end_date"], getdate(add_days(add_months(TODAY, 12), -1)))

	def test_preview_writes_nothing(self):
		emp = make_employee("2024-01-01")
		rows = screen.preview(
			{"employee": emp.name, "contract_type": "Fixed Term", "start_date": str(MONTH), "end_date": str(add_months(MONTH, 12)), "salary_structure": STRUCTURE, "base": 8000}
		)["rows"]
		self.assertEqual([bool(r["action"]) for r in rows], [True, True])
		self.assertEqual((salaries(emp.name), frappe.db.count(CONTRACT, {"employee": emp.name})), ([], 0))

	# ------------------------------------------------------------------------------ the Labor Law

	def test_article_55(self):
		state = lambda **v: plan.open_ended_state(frappe._dict(v))  # noqa: E731
		base = {"first_contract_start": "2024-01-01", "start_date": "2025-01-01", "end_date": "2025-12-31"}
		self.assertIsNone(state(**base, renewal_no=1))
		self.assertEqual(state(**base, renewal_no=3), "after")
		self.assertEqual(state(**base, renewal_no=4), "now")
		four = {"first_contract_start": "2024-01-01", "start_date": "2026-01-01", "end_date": "2027-12-31"}
		self.assertEqual(state(**four, renewal_no=1), "after")
		self.assertEqual(state(**(four | {"start_date": "2028-01-01", "end_date": "2028-12-31"}), renewal_no=2), "now")

	def test_probation_and_notice_notes(self):
		emp = make_employee("2024-01-01")
		doc = make_contract(emp.name, submit=False, probation_days=200, contract_type="Open-Ended", notice_days=30)
		notes = " ".join(plan.build(doc).notes)
		self.assertIn("Article 53", notes)
		self.assertIn("Article 75", notes)
		doc.submit()  # reminders, not a wall
		self.assertIsNone(frappe.db.get_value("Employee", emp.name, "contract_end_date"))

	# --------------------------------------------------------------------------- status and alerts

	def test_status_follows_the_dates(self):
		emp = make_employee("2024-01-01")
		doc = make_contract(emp.name)
		row = lambda **v: frappe._dict(doc.as_dict() | v)  # noqa: E731
		self.assertEqual(daily.status_of(row(), add_days(doc.end_date, 0)), "Active")
		self.assertEqual(daily.status_of(row(), add_days(doc.end_date, 1)), "Ended")
		self.assertEqual(daily.status_of(row(contract_type="Open-Ended"), add_days(doc.end_date, 1)), "Active")
		frappe.db.set_value(CONTRACT, doc.name, "status", "Not Started")
		daily.update_statuses()
		self.assertEqual(frappe.db.get_value(CONTRACT, doc.name, "status"), "Active")
		frappe.db.set_value("Employee", emp.name, "relieving_date", add_days(TODAY, -1))
		self.assertEqual(daily.status_of(row()), "Ended")

	def alerts(self, name, user):
		return frappe.get_all("Notification Log", {"document_type": CONTRACT, "document_name": name, "for_user": user}, pluck="subject")

	def test_one_alert_before_the_end(self):
		user = frappe.get_all("Has Role", {"role": "HR Manager", "parenttype": "User", "parent": ("not in", ["Administrator", "Guest"])}, pluck="parent")
		if not user:
			doc = frappe.get_doc({"doctype": "User", "email": "ksa.contracts@example.com", "first_name": "HR", "send_welcome_email": 0, "roles": [{"role": "HR Manager"}]}).insert()
			user = [doc.name]
		user = next(u for u in user if frappe.db.get_value("User", u, "enabled"))
		frappe.db.set_single_value("KSA HR Settings", {"contract_alert_days": 60, "probation_alert_days": 14, "contract_alert_email": 0})
		emp = make_employee("2024-01-01")
		start = getdate(add_months(MONTH, -11))
		doc = make_contract(emp.name, start_date=start, end_date=add_days(TODAY, 30), probation_days=(TODAY - start).days + 5)
		daily.send_alerts()
		self.assertEqual(len(self.alerts(doc.name, user)), 2)  # the contract and the probation
		daily.send_alerts()
		self.assertEqual(len(self.alerts(doc.name, user)), 2)  # once each

		renewed = make_employee("2024-01-01")
		old = make_contract(renewed.name, start_date=start, end_date=add_days(TODAY, 30))
		renew(renewed.name)
		frappe.db.set_single_value("KSA HR Settings", "contract_alert_days", 90)
		daily.send_alerts()
		self.assertEqual(self.alerts(old.name, user), [])

	def test_report(self):
		names = lambda show, **f: {r.employee for r in execute({"show": show, "company": COMPANY, **f})[1]}  # noqa: E731
		start = getdate(add_months(MONTH, -13))
		soon, ended, long, none = (make_employee("2024-01-01").name for _ in range(4))
		make_contract(soon, start_date=start, end_date=add_days(TODAY, 20))
		make_contract(ended, start_date=start, end_date=add_days(TODAY, -3))
		make_contract(long, contract_type="Open-Ended")
		self.assertTrue(soon in names("Ending Soon") and soon not in names("Ending Soon", days=10))
		self.assertIn(ended, names("Ended, Not Renewed"))
		self.assertTrue({soon, long} <= names("All Running") and ended not in names("All Running"))
		self.assertTrue(none in names("Employees Without a Contract") and long not in names("Employees Without a Contract"))
		renew(ended)
		self.assertNotIn(ended, names("Ended, Not Renewed"))
		from ksa_leave_tickets.dashboard import contracts_ending

		self.assertIn("value", contracts_ending())

	# ------------------------------------------------------------------------------- permissions

	def test_hr_user_can_choose_a_holiday_list(self):
		"""ERPNext 15 gives HR User no access to Holiday List."""
		from frappe.desk.search import search_link

		from ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_employment_contract import (
			ksa_employment_contract as screen,
		)

		user = "_ksa_contract_user@example.com"
		if not frappe.db.exists("User", user):
			frappe.get_doc(
				{"doctype": "User", "email": user, "first_name": "Prepares", "send_welcome_email": 0, "roles": [{"role": "HR User"}]}
			).insert(ignore_permissions=True)
		name = frappe.get_all("Holiday List", limit=1, pluck="name")[0]
		frappe.set_user(user)
		found = search_link("Holiday List", name, query=f"{screen.__name__}.holiday_lists")
		self.assertIn(name, [row["value"] for row in found])
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			screen.holiday_lists("Holiday List", "", "name", 0, 20, {})

	def test_only_hr_sees_contracts(self):
		meta = frappe.get_meta(CONTRACT)
		can = {p.role: p for p in meta.permissions}
		self.assertEqual(set(can), {"System Manager", "HR Manager", "HR User"})
		self.assertTrue(can["HR User"].create and not can["HR User"].submit and not can["HR User"].cancel)
		user = "ksa.plain@example.com"
		if not frappe.db.exists("User", user):
			frappe.get_doc({"doctype": "User", "email": user, "first_name": "Plain", "send_welcome_email": 0, "roles": [{"role": "Employee"}]}).insert()
		emp = make_employee("2024-01-01")
		frappe.set_user(user)
		try:
			self.assertRaises(frappe.PermissionError, screen.prefill, emp.name)
			self.assertRaises(frappe.PermissionError, screen.preview, {"employee": emp.name, "start_date": str(MONTH)})
			self.assertRaises(frappe.PermissionError, screen.open_for, emp.name)
		finally:
			frappe.set_user("Administrator")
