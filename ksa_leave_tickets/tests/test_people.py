import frappe
from frappe.utils import add_days, getdate, today

from ksa_leave_tickets.people import board, presence
from ksa_leave_tickets.tests.utils import (
	COMPANY,
	LWP,
	BaseTestCase,
	as_in_production,
	ensure_basics,
	make_employee,
	make_leave,
)

DAY = getdate("2026-11-11")
PLAIN = "ksa.board.plain@example.com"


class TestPeople(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_people_test")
		self.department = self.make_department("Drivers")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="ksa_people_test")

	def make_department(self, name):
		return frappe.get_doc({"doctype": "Department", "department_name": f"_KSA {name} {frappe.generate_hash(length=5)}", "company": COMPANY}).insert().name

	def person(self, joining="2024-01-01", **values):
		return make_employee(joining, department=self.department, **values).name

	def rows(self, on=DAY, department=None):
		return {r.name: r for r in presence.on_day(on, COMPANY, department or self.department)}

	def state(self, name, on=DAY):
		return self.rows(on)[name].state

	def test_leave_starts_and_ends_on_its_days(self):
		name = self.person()
		make_leave(name, "2026-11-10", "2026-11-12")
		self.assertEqual(
			[self.state(name, x) for x in ("2026-11-09", "2026-11-10", "2026-11-12", "2026-11-13")], ["At Work", "On Leave", "On Leave", "At Work"]
		)
		row = self.rows()[name]
		self.assertEqual((row.back_on, row.days_left), (getdate("2026-11-13"), 2))

	def test_back_after_the_leave_that_continues_it(self):
		name = self.person()
		make_leave(name, "2026-11-10", "2026-11-12")
		make_leave(name, "2026-11-13", "2026-11-20")
		self.assertEqual(self.rows()[name].back_on, getdate("2026-11-21"))

	def test_half_a_day_and_a_leave_nobody_approved(self):
		half, waiting = self.person(), self.person()
		make_leave(half, DAY, DAY, half_day=1, half_day_date=DAY)
		frappe.get_doc({"doctype": "Leave Application", "employee": waiting, "leave_type": LWP, "from_date": DAY, "to_date": DAY, "status": "Open", "company": COMPANY}).insert()
		rows = self.rows()
		self.assertEqual((rows[half].state, rows[half].half_day, rows[waiting].state), ("At Work", 1, "At Work"))
		coming = presence.coming_days([half, waiting], DAY, 5)
		self.assertEqual((coming["approved"][0], coming["waiting"][0], coming["approved"][1]), (1, 1, 0))

	def test_a_holiday_is_a_day_off_and_leave_stays_leave(self):
		name, away = self.person(), self.person()
		make_leave(away, "2026-09-20", "2026-09-25")
		rows = self.rows("2026-09-23")
		self.assertEqual((rows[name].state, rows[name].holiday, rows[away].state), ("Day Off", "National Day", "On Leave"))

	def test_attendance_says_more(self):
		present, absent, quiet = self.person(), self.person(), self.person()
		for name, status in ((present, "Present"), (absent, "Absent")):
			frappe.get_doc({"doctype": "Attendance", "employee": name, "attendance_date": DAY, "status": status, "company": COMPANY}).insert().submit()
		rows = self.rows()
		self.assertEqual([rows[x].state for x in (present, absent, quiet)], ["Checked In", "Absent", "At Work"])
		self.assertTrue(presence.uses_attendance([present], DAY))
		self.assertFalse(presence.uses_attendance([quiet], DAY))
		make_leave(quiet, DAY, DAY)  # writes attendance too, but nobody is marked in this company
		self.assertFalse(presence.uses_attendance([quiet], DAY))

	def test_who_joined_later_or_left_before(self):
		later, left, still = self.person("2026-12-01"), self.person(), self.person()
		frappe.db.set_value("Employee", left, {"status": "Left", "relieving_date": "2026-11-05"})
		frappe.db.set_value("Employee", still, {"status": "Left", "relieving_date": "2026-11-20"})
		rows = self.rows()
		self.assertNotIn(later, rows)
		self.assertNotIn(left, rows)
		self.assertIn(still, rows)

	def test_the_counts_of_a_department(self):
		self.person()
		make_leave(self.person(), DAY, DAY)
		(count,) = presence.by_department(self.rows().values())
		self.assertEqual((count.total, count.at_work, count.on_leave, count.share), (2, 1, 1, 50))
		self.assertEqual(count.department, self.department)

	def test_the_report(self):
		from ksa_leave_tickets.ksa_leave_tickets.report.ksa_presence_by_department.ksa_presence_by_department import (
			execute,
		)

		self.person()
		away = self.person()
		make_leave(away, DAY, DAY)
		filters = {"company": COMPANY, "department": self.department, "date": str(DAY)}
		_columns, rows, _message, chart, summary = execute(filters)
		self.assertEqual((rows[0].total, rows[0].on_leave), (2, 1))
		self.assertEqual(len(chart["data"]["datasets"]), 2)
		self.assertEqual([c["value"] for c in summary[:3]], [2, 1, 1])
		self.assertEqual([r.employee for r in execute({**filters, "show": "People on Leave"})[1]], [away])
		self.assertEqual(len(execute({**filters, "show": "Everybody"})[1]), 2)

	def test_the_board_answers_in_one_call(self):
		name = self.person(ksa_nationality_group="Non-Saudi", ksa_iqama_expiry=add_days(today(), 5))
		make_leave(name, DAY, add_days(DAY, 2))
		out = board.get(str(DAY), COMPANY, fresh=1)
		for part in ("presence", "residency", "insurance", "tickets"):
			self.assertIsNotNone(out[part], part)
		mine = [x for x in out["presence"]["away"] if x["employee"] == name]
		self.assertEqual((mine[0]["days"], mine[0]["done"]), (3, 1))
		self.assertIn(name, [x["employee"] for x in out["residency"]["rows"]])
		self.assertEqual(len(out["presence"]["coming"]["days"]), 30)
		frappe.as_json(out)

	def test_one_broken_part_does_not_hide_the_rest(self):
		before = board.tickets
		board.tickets = lambda company: 1 / 0
		try:
			out = board.get(company=COMPANY)
		finally:
			board.tickets = before
		self.assertIsNone(out["tickets"])
		self.assertIsNotNone(out["presence"])

	def test_the_board_is_for_hr(self):
		if not frappe.db.exists("User", PLAIN):
			frappe.get_doc({"doctype": "User", "email": PLAIN, "first_name": "Plain", "send_welcome_email": 0, "roles": [{"role": "Employee"}]}).insert(ignore_permissions=True)
		frappe.set_user(PLAIN)
		with as_in_production():
			self.assertRaises(frappe.PermissionError, board.get)
