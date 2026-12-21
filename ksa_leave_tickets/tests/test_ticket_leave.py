"""Proof of leave: a ticket (or its cash) goes with an annual leave the employee takes."""

import frappe

from ksa_leave_tickets.tests.test_tickets import ENT, REQ, act, ents, new_request
from ksa_leave_tickets.tests.utils import (
	ANNUAL,
	COMPANY,
	LWP,
	BaseTestCase,
	configure,
	ensure_basics,
	ensure_structure,
	ensure_ticket_policy,
	make_leave,
	make_ticket_employee,
)
from ksa_leave_tickets.tickets import entitlements
from ksa_leave_tickets.tickets.leave import get_for_leave

# new_request() sends: request 2026-12-20, departure 2027-01-10, return 2027-01-30


def allocate(employee, days=40):
	doc = frappe.get_doc(
		{
			"doctype": "Leave Allocation",
			"employee": employee,
			"leave_type": ANNUAL,
			"from_date": "2027-01-01",
			"to_date": "2027-12-31",
			"new_leaves_allocated": days,
		}
	).insert()
	doc.submit()


def open_leave(employee, from_date, to_date, leave_type=ANNUAL):
	return frappe.get_doc(
		{
			"doctype": "Leave Application",
			"employee": employee,
			"leave_type": leave_type,
			"from_date": from_date,
			"to_date": to_date,
			"posting_date": "2026-12-15",
			"company": COMPANY,
			"status": "Open",
		}
	).insert()


class TestTicketLeave(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()
		ensure_structure()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_ticket_leave_test")
		configure(enabled=0)  # tickets go with the settings' annual leave type
		self.policy = ensure_ticket_policy(requires_leave=1, leave_margin_days=2)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="ksa_ticket_leave_test")

	def employee(self):
		emp = make_ticket_employee("2024-03-10")
		entitlements.generate(as_of="2026-12-20", employees=[emp.name])
		allocate(emp.name)
		return emp

	def available(self, emp):
		return next(r.name for r in ents(emp.name) if r.status == "Available")

	# ------------------------------------------------------------------ linking

	def test_no_ticket_without_an_annual_leave(self):
		emp = self.employee()
		with self.assertRaisesRegex(frappe.ValidationError, "Apply for the annual leave first"):
			new_request(emp.name, None)

	def test_server_picks_the_leave_that_covers_the_departure(self):
		emp = self.employee()
		other = make_leave(emp.name, "2027-03-01", "2027-03-05", leave_type=ANNUAL)
		leave = make_leave(emp.name, "2027-01-09", "2027-01-31", leave_type=ANNUAL)
		req = new_request(emp.name, None)  # what the mobile app sends: no entitlement, no leave
		self.assertEqual(req.leave_application, leave.name)
		self.assertNotEqual(req.leave_application, other.name)
		self.assertEqual((str(req.leave_from_date), str(req.leave_to_date)), ("2027-01-09", "2027-01-31"))
		req = act(act(req, "Send for Approval"), "Approve")
		self.assertEqual((req.status, req.docstatus), ("Approved", 1))

	def test_without_dates_the_upcoming_leave_gives_them(self):
		emp = self.employee()
		leave = make_leave(emp.name, "2027-02-01", "2027-02-20", leave_type=ANNUAL)
		req = new_request(emp.name, None, travel_date=None, return_date=None)
		self.assertEqual(req.leave_application, leave.name)
		self.assertEqual((str(req.travel_date), str(req.return_date)), ("2027-02-01", "2027-02-20"))

	def test_the_request_waits_for_the_leave_approval(self):
		emp = self.employee()
		leave = open_leave(emp.name, "2027-01-10", "2027-01-30")
		req = act(new_request(emp.name, None), "Send for Approval")
		self.assertEqual((req.leave_application, req.status), (leave.name, "Pending Approval"))
		with self.assertRaisesRegex(frappe.ValidationError, "must be approved and submitted first"):
			act(req, "Approve")
		self.assertEqual(frappe.db.get_value(REQ, req.name, "docstatus"), 0)

		leave.reload()
		leave.status = "Approved"
		leave.submit()
		req = act(frappe.get_doc(REQ, req.name), "Approve")
		self.assertEqual(req.status, "Approved")

	# ------------------------------------------------------------------ checks

	def test_only_the_annual_leave_counts(self):
		emp = self.employee()
		unpaid = make_leave(emp.name, "2027-01-09", "2027-01-31", leave_type=LWP)
		with self.assertRaisesRegex(frappe.ValidationError, "Apply for the annual leave first"):
			new_request(emp.name, None)
		with self.assertRaisesRegex(frappe.ValidationError, "Tickets are given with the annual leave"):
			new_request(emp.name, None, leave_application=unpaid.name)

	def test_leave_of_another_employee(self):
		emp, other = self.employee(), self.employee()
		leave = make_leave(other.name, "2027-01-09", "2027-01-31", leave_type=ANNUAL)
		with self.assertRaisesRegex(frappe.ValidationError, "belongs to another employee"):
			new_request(emp.name, None, leave_application=leave.name)

	def test_travel_dates_must_fit_the_leave(self):
		emp = self.employee()
		leave = make_leave(emp.name, "2027-01-12", "2027-01-28", leave_type=ANNUAL)
		with self.assertRaisesRegex(frappe.ValidationError, "outside the leave"):  # 4 days before, margin is 2
			new_request(emp.name, None, leave_application=leave.name, travel_date="2027-01-08")
		with self.assertRaisesRegex(frappe.ValidationError, "after the leave ends"):  # 3 days after
			new_request(emp.name, None, leave_application=leave.name, return_date="2027-01-31")
		# the weekend before and after the leave is within the margin
		req = new_request(emp.name, None, travel_date="2027-01-10", return_date="2027-01-30")
		self.assertEqual(req.leave_application, leave.name)

	def test_minimum_leave_length(self):
		self.policy.min_leave_days = 15
		self.policy.save()
		emp = self.employee()
		make_leave(emp.name, "2027-01-10", "2027-01-19", leave_type=ANNUAL)  # 10 days
		with self.assertRaisesRegex(frappe.ValidationError, "at least 15"):
			new_request(emp.name, None, return_date="2027-01-19")

	def test_one_ticket_per_leave(self):
		self.policy.validity_months = 36  # two open entitlements
		self.policy.save()
		emp = self.employee()
		self.assertEqual(len([r for r in ents(emp.name) if r.status == "Available"]), 2)
		leave = make_leave(emp.name, "2027-01-09", "2027-01-31", leave_type=ANNUAL)
		first = new_request(emp.name, None)
		with self.assertRaisesRegex(frappe.ValidationError, f"already has ticket request {first.name}"):
			new_request(emp.name, None, leave_application=leave.name)
		with self.assertRaisesRegex(frappe.ValidationError, "Apply for the annual leave first"):
			new_request(emp.name, None)  # the only leave is taken

	def test_old_leave_cannot_claim_a_new_entitlement(self):
		emp = self.employee()
		ent = frappe.get_doc(ENT, self.available(emp))  # due 2026-03-10
		allocation = frappe.get_doc(
			{
				"doctype": "Leave Allocation",
				"employee": emp.name,
				"leave_type": ANNUAL,
				"from_date": "2026-01-01",
				"to_date": "2026-12-31",
				"new_leaves_allocated": 21,
			}
		).insert()
		allocation.submit()
		old = make_leave(emp.name, "2026-02-01", "2026-02-10", leave_type=ANNUAL)
		with self.assertRaisesRegex(frappe.ValidationError, f"ended before entitlement {ent.name} fell due"):
			new_request(emp.name, ent.name, leave_application=old.name, travel_date="2026-02-01", return_date="2026-02-10")

	# ------------------------------------------------------------------ leave changes

	def test_amended_leave_takes_the_ticket_along(self):
		emp = self.employee()
		leave = make_leave(emp.name, "2027-01-09", "2027-01-31", leave_type=ANNUAL)
		req = act(act(new_request(emp.name, None), "Send for Approval"), "Approve")

		leave.reload()
		leave.cancel()  # a submitted ticket links to it: allowed, so the leave can be amended
		self.assertTrue(
			frappe.db.exists("Comment", {"reference_doctype": REQ, "reference_name": req.name, "content": ("like", "%was cancelled%")})
		)
		amended = frappe.copy_doc(leave)  # what the Amend button does
		amended.docstatus = 0
		amended.amended_from = leave.name
		amended.to_date = "2027-02-05"
		amended.status = "Approved"
		amended.insert()
		amended.submit()

		req.reload()
		self.assertEqual(req.leave_application, amended.name)
		self.assertEqual(str(req.leave_to_date), "2027-02-05")
		self.assertTrue(
			frappe.db.exists("Comment", {"reference_doctype": REQ, "reference_name": req.name, "content": ("like", "%Moved from%")})
		)

	def test_hr_relinks_after_approval(self):
		emp = self.employee()
		leave = make_leave(emp.name, "2027-01-09", "2027-01-31", leave_type=ANNUAL)
		req = act(act(new_request(emp.name, None), "Send for Approval"), "Approve")
		leave.reload()
		leave.cancel()
		new = make_leave(emp.name, "2027-01-10", "2027-01-30", leave_type=ANNUAL)
		req.reload()
		req.leave_application = new.name
		req.save()
		self.assertEqual(frappe.db.get_value(REQ, req.name, "leave_application"), new.name)
		req.leave_application = None
		with self.assertRaisesRegex(frappe.ValidationError, "requires an annual leave"):
			req.save()

	# ------------------------------------------------------------------ exceptions and the form

	def test_hr_exception_without_leave(self):
		emp = self.employee()
		with self.assertRaises(frappe.ValidationError):  # the reason is required
			new_request(emp.name, None, leave_exception=1)
		req = new_request(emp.name, None, leave_exception=1, exception_reason="Leave postponed by the company")
		self.assertFalse(req.leave_application)
		req = act(act(req, "Send for Approval"), "Approve")
		self.assertEqual(req.status, "Approved")

	def test_employee_cannot_grant_an_exception(self):
		emp = self.employee()
		user = frappe.get_doc(
			{"doctype": "User", "email": f"ksa-l-{frappe.generate_hash(length=6)}@example.com", "first_name": "L", "send_welcome_email": 0}
		).insert(ignore_permissions=True)
		emp.reload()
		emp.user_id = user.name
		emp.create_user_permission = 0
		emp.save()

		frappe.set_user(user.name)
		with self.assertRaisesRegex(frappe.ValidationError, "Apply for the annual leave first"):
			new_request(emp.name, None, leave_exception=1, exception_reason="I want it")  # HR-only field: dropped
		frappe.set_user("Administrator")
		leave = make_leave(emp.name, "2027-01-09", "2027-01-31", leave_type=ANNUAL)
		frappe.set_user(user.name)
		req = new_request(emp.name, None)  # the employee's own leave is found for them
		self.assertEqual((req.leave_application, req.leave_exception), (leave.name, 0))

	def test_policy_without_the_rule(self):
		self.policy.requires_leave = 0
		self.policy.save()
		emp = self.employee()
		req = new_request(emp.name, None)
		self.assertFalse(req.leave_application)

	def test_leave_form_offers_the_ticket(self):
		emp = self.employee()
		leave = make_leave(emp.name, "2027-01-09", "2027-01-31", leave_type=ANNUAL)
		data = get_for_leave(leave.name)
		self.assertEqual((data["requests"], data["entitlement"]), ([], self.available(emp)))
		req = new_request(emp.name, None)
		data = get_for_leave(leave.name)
		self.assertEqual([r.name for r in data["requests"]], [req.name])
		self.assertIsNone(data["entitlement"])  # one ticket per leave
