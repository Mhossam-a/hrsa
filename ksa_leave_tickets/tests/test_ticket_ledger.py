"""The ticket ledger, and the tickets shown on the form of a leave. Dates: due 10 March of 2025 and 2026, each
valid for 12 months, for the employee, his wife and one child."""

from unittest.mock import patch

import frappe
from frappe.utils import getdate

from ksa_leave_tickets.guide import demos
from ksa_leave_tickets.tests.test_reports import report, summary
from ksa_leave_tickets.tests.test_ticket_leave import allocate, open_leave
from ksa_leave_tickets.tests.test_tickets import ENT, act, ents, new_request
from ksa_leave_tickets.tests.utils import (
	ANNUAL,
	COMPANY,
	LWP,
	TICKET_ALLOWANCE,
	BaseTestCase,
	assign_salary,
	configure,
	ensure_basics,
	ensure_structure,
	ensure_ticket_policy,
	make_leave,
	make_ticket_employee,
)
from ksa_leave_tickets.tickets import entitlements
from ksa_leave_tickets.tickets import ledger as book

NOW = "2026-12-20"
LEDGER = "KSA Ticket Ledger"


class TestTicketLedger(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()
		ensure_structure()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_ticket_ledger")
		configure(enabled=0)
		self.clocks = [patch.object(module, "today", lambda: NOW) for module in (book, entitlements)]
		for clock in self.clocks:
			clock.start()

	def tearDown(self):
		for clock in self.clocks:
			clock.stop()
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="ksa_ticket_ledger")

	def ready(self, joining="2024-03-10", policy=None, **employee):
		ensure_ticket_policy(**{"requires_leave": 1, "leave_margin_days": 2, **(policy or {})})
		emp = make_ticket_employee(joining, **employee)
		entitlements.generate(as_of=NOW, employees=[emp.name])
		allocate(emp.name)
		return emp

	def approve(self, req):
		return act(act(req, "Send for Approval"), "Approve")

	def moves(self, emp, **filters):
		rows = report(LEDGER, employee=emp.name, **{"to_date": NOW, **filters})[1]
		return [(str(r.date), r.get("kind"), r.get("tickets"), r.balance) for r in rows]

	def on_form(self, emp, from_date="2027-01-09", to_date="2027-01-31", leave_type=ANNUAL, **values):
		return book.for_leave(emp.name, leave_type, from_date, to_date, **values)

	# ------------------------------------------------------------------ the ledger

	def test_due_expired_then_used(self):
		emp = self.ready()
		start = [("2025-03-10", "Due", 3, 3), ("2026-03-10", "Expired", -3, 0), ("2026-03-10", "Due", 3, 3)]
		self.assertEqual(self.moves(emp), start)
		make_leave(emp.name, "2027-01-09", "2027-01-31", leave_type=ANNUAL)
		req = new_request(emp.name, None)
		self.assertEqual(self.moves(emp), start)  # a draft takes nothing yet
		cards = summary(LEDGER, employee=emp.name, to_date=NOW)
		self.assertEqual((cards["Tickets Left"], cards["Asked for, Not Approved Yet"]), (3, 3))

		req = self.approve(req)
		self.assertEqual(self.moves(emp), [*start, (NOW, "Used", -3, 0)])
		last = report(LEDGER, employee=emp.name, to_date=NOW)[1][-1]
		self.assertEqual((last.ticket_request, last.leave_application, last.amount), (req.name, req.leave_application, 5500))
		cards = summary(LEDGER, employee=emp.name, to_date=NOW)
		self.assertEqual([cards[k] for k in ("Tickets Due", "Used", "Expired or Lost", "Tickets Left")], [6, 3, 3, 0])

		req.reload()
		req.cancel()  # the tickets are back
		self.assertEqual(self.moves(emp), start)

	def test_the_days_asked_for(self):
		emp = self.ready()
		self.assertEqual(self.moves(emp, to_date="2025-12-31"), [("2025-03-10", "Due", 3, 3)])
		self.assertEqual(self.moves(emp, from_date="2025-06-01", to_date="2025-12-31"), [("2025-06-01", "Balance Before", None, 3)])
		self.assertEqual(
			self.moves(emp, from_date="2026-01-01"),
			[("2026-01-01", "Balance Before", None, 3), ("2026-03-10", "Expired", -3, 0), ("2026-03-10", "Due", 3, 3)],
		)
		cards = summary(LEDGER, employee=emp.name, from_date="2026-01-01", to_date=NOW)
		self.assertEqual((cards["Tickets Due"], cards["Expired or Lost"], cards["Tickets Left"]), (3, 3, 3))

	def test_paid_in_cash(self):
		emp = self.ready("2025-03-10", {"allow_cash_in_lieu": 1, "cash_component": TICKET_ALLOWANCE})
		assign_salary(emp.name, from_date="2025-04-01")
		make_leave(emp.name, "2027-01-09", "2027-01-31", leave_type=ANNUAL)
		self.approve(new_request(emp.name, None, settlement="Cash in Lieu"))
		self.assertEqual(self.moves(emp), [("2026-03-10", "Due", 3, 3), (NOW, "Cashed", -3, 0)])

	def test_the_family_together_or_separately(self):
		emp = self.ready("2025-03-10")
		make_leave(emp.name, "2027-01-09", "2027-01-31", leave_type=ANNUAL)
		req = self.approve(new_request(emp.name, None, travelling="Employee Only"))
		due = ("2026-03-10", "Due", 3, 3)
		self.assertEqual(self.moves(emp), [due, (NOW, "Used", -1, 2), (NOW, "Not Taken With the Request", -2, 0)])
		self.assertEqual(report(LEDGER, employee=emp.name, to_date=NOW)[1][-1].ticket_request, req.name)

		emp = self.ready("2025-03-10", {"family_separately": 1})
		make_leave(emp.name, "2027-01-09", "2027-01-31", leave_type=ANNUAL)
		self.approve(new_request(emp.name, None, travelling="Employee Only"))
		self.assertEqual(self.moves(emp), [due, (NOW, "Used", -1, 2)])
		row = self.on_form(emp)["rows"][0]
		self.assertEqual((row["due"], row["used"], row["waiting"], row["available"]), (3, 1, 0, 2))
		new_request(emp.name, ents(emp.name)[0].name, travelling="Family Only")
		row = self.on_form(emp)["rows"][0]
		self.assertEqual((row["due"], row["used"], row["waiting"], row["available"]), (3, 1, 2, 0))
		self.assertEqual(self.moves(emp)[-1][-1], 2)

		# nobody asked for the family's tickets while they were valid
		emp = self.ready("2025-03-10", {"family_separately": 1})
		make_leave(emp.name, "2027-01-09", "2027-01-31", leave_type=ANNUAL)
		self.approve(new_request(emp.name, None, travelling="Employee Only"))
		with patch.object(book, "today", lambda: "2027-03-10"), patch.object(entitlements, "today", lambda: "2027-03-10"):
			entitlements.generate(as_of="2027-03-10", employees=[emp.name])
			self.assertEqual(
				self.moves(emp, to_date="2027-03-10")[1:],
				[(NOW, "Used", -1, 2), ("2027-03-10", "Expired", -2, 0), ("2027-03-10", "Due", 3, 3)],
			)

	def test_withdrawn_by_hr(self):
		emp = self.ready("2025-03-10")
		ent = frappe.get_doc(ENT, ents(emp.name)[0].name)
		ent.cancelled = 1
		ent.save()
		# the clock of the database is not ours
		ent.db_set("modified", "2026-12-19 10:00:00", update_modified=False)
		self.assertEqual(self.moves(emp), [("2026-03-10", "Due", 3, 3), ("2026-12-19", "Cancelled by HR", -3, 0)])
		self.assertEqual(self.on_form(emp)["rows"], [])

	def test_the_balance_is_that_of_the_entitlements(self):
		"""Every employee of the company: the last balance = the tickets of the entitlements still open."""
		for joining in ("2024-03-10", "2025-03-10", "2023-06-01"):
			self.ready(joining)
		rows, totals = book.ledger(company=COMPANY, to_date=NOW)
		left = {}
		for r in rows:
			left[r.employee] = r.balance
		still_open = frappe.get_all(ENT, {"company": COMPANY, "status": ("in", ("Available", "Requested")), "due_date": ("<=", NOW)}, ["people"])
		self.assertEqual(sum(left.values()), sum(e.people for e in still_open))
		self.assertEqual(totals["balance"], sum(left.values()))
		self.assertEqual(sum(r.tickets for r in rows), totals["balance"])

	def test_an_employee_sees_his_own(self):
		emp, other = self.ready(), self.ready()
		user = frappe.get_doc(
			{"doctype": "User", "email": "ksa-ledger@example.com", "first_name": "Ledger", "send_welcome_email": 0, "roles": [{"role": "Employee"}]}
		).insert(ignore_permissions=True)
		doc = frappe.get_doc("Employee", emp.name)
		doc.user_id, doc.create_user_permission = user.name, 1  # what HRMS does
		doc.save()
		frappe.set_user(user.name)
		self.assertEqual({r.employee for r in book.ledger()[0]}, {emp.name})
		self.assertEqual(self.on_form(emp)["available"], 3)  # on a new request, before anything is saved
		self.assertIsNone(self.on_form(other))

	def test_the_animation_shows_what_the_report_does(self):
		"""Khaled in the guide: the same dates, with the same family."""
		emp = self.ready("2025-03-10")
		with patch.object(book, "today", lambda: "2027-06-01"), patch.object(entitlements, "today", lambda: "2027-06-01"):
			entitlements.generate(as_of="2027-06-01", employees=[emp.name])
			leave = make_leave(emp.name, "2027-06-15", "2027-07-05", leave_type=ANNUAL)
			row = self.on_form(emp, "2027-06-15", "2027-07-05", name=leave.name)["rows"][0]
			self.assertEqual((getdate(row["due_date"]), row["due"], row["available"]), (demos.NEXT_TICKETS, demos.FAMILY_TICKETS, demos.FAMILY_TICKETS))
			self.approve(new_request(emp.name, None, posting_date=demos.TICKETS_ASKED, travel_date=None, return_date=None))
			rows = report(LEDGER, employee=emp.name, to_date="2027-06-01")[1]
			self.assertEqual([(getdate(r.date), r.kind, r.tickets, r.balance) for r in rows], demos.LEDGER)
			data = self.on_form(emp, "2027-06-15", "2027-07-05", name=leave.name)
			self.assertEqual((data["available"], str(data["next_due"])), (0, "2028-03-10"))
			self.assertIn("10-03-2028", str(demos.DEMOS["tickets"]))

	# ------------------------------------------------------------------ on the leave

	def test_a_new_leave_shows_the_tickets(self):
		emp = self.ready()
		data = self.on_form(emp)
		self.assertEqual((data["available"], data["requests"], data["entitlement"]), (3, [], None))  # nothing to link to yet
		row = data["rows"][0]
		self.assertEqual((str(row["due_date"]), str(row["expiry_date"]), row["due"], row["used"], row["waiting"]), ("2026-03-10", "2027-03-09", 3, 0, 0))
		self.assertEqual(len(data["rows"]), 1)  # the tickets of 2025 ended before this leave
		self.assertIsNone(self.on_form(emp, leave_type=LWP))
		self.assertIsNone(self.on_form(emp, leave_type=None))
		self.assertEqual(self.on_form(emp, None, None)["available"], 3)  # the dates are still empty

	def test_the_request_of_the_leave(self):
		emp = self.ready()
		leave = open_leave(emp.name, "2027-01-09", "2027-01-31")
		data = self.on_form(emp, name=leave.name)
		self.assertEqual(data["entitlement"], ents(emp.name)[1].name)
		req = new_request(emp.name, None)
		data = self.on_form(emp, name=leave.name)
		self.assertEqual([(r.name, r.tickets, r.total_amount) for r in data["requests"]], [(req.name, 3, 5500)])
		self.assertEqual((data["available"], data["rows"][0]["waiting"], data["entitlement"]), (0, 3, None))  # one request per leave
		self.assertIsNone(data["next_due"])  # they are waiting, so nobody asks when the next ones come

	def test_nothing_left_says_when_the_next_ones_come(self):
		emp = self.ready()
		make_leave(emp.name, "2027-01-09", "2027-01-31", leave_type=ANNUAL)
		self.approve(new_request(emp.name, None))
		data = self.on_form(emp, "2027-02-10", "2027-02-20")
		self.assertEqual((data["available"], str(data["next_due"])), (0, "2027-03-10"))
		self.assertEqual((data["rows"][0]["used"], data["rows"][0]["lost"]), (3, 0))

		data = self.on_form(emp, "2027-04-01", "2027-04-20")  # due before that leave, and not made yet
		self.assertEqual((data["rows"], str(data["next_due"])), ([], "2027-03-10"))

		new = self.ready("2026-06-01")  # the first year
		data = self.on_form(new)
		self.assertEqual((data["rows"], str(data["next_due"])), ([], "2027-06-01"))
		frappe.db.set_value("Employee", new.name, "ksa_ticket_policy", None)
		self.assertIsNone(self.on_form(new))  # nobody promised a ticket: nothing to show

	def test_a_short_leave_says_why(self):
		emp = self.ready(policy={"min_leave_days": 14})
		leave = open_leave(emp.name, "2027-01-09", "2027-01-15")
		data = self.on_form(emp, "2027-01-09", "2027-01-15", days=7, name=leave.name)
		self.assertIn("at least 14 days", data["why"])
		self.assertIsNone(data["entitlement"])
		with self.assertRaisesRegex(frappe.ValidationError, "at least 14 days"):  # what the request itself says
			new_request(emp.name, None, leave_application=leave.name, travel_date=None, return_date=None)
		self.assertIsNone(self.on_form(emp, days=23)["why"])

	def test_the_next_day_is_the_one_the_job_makes(self):
		emp = self.ready("2020-06-15", {"cycle_years": 2})
		due = book.next_due(emp.name, NOW)
		self.assertEqual(str(due), "2028-06-15")
		entitlements.generate(as_of=due, employees=[emp.name])
		self.assertIn(getdate(due), [getdate(e.due_date) for e in ents(emp.name)])
		frappe.db.set_value("Employee", emp.name, "status", "Left")
		self.assertIsNone(book.next_due(emp.name, NOW))
