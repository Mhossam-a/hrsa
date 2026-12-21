import frappe
from frappe.model.workflow import WorkflowTransitionError, apply_workflow

from ksa_leave_tickets.tickets import entitlements
from ksa_leave_tickets.tests.utils import (
	DESTINATION,
	TICKET_ALLOWANCE,
	BaseTestCase,
	assign_salary,
	ensure_basics,
	ensure_structure,
	ensure_ticket_policy,
	make_ticket_employee,
)

ENT = "KSA Ticket Entitlement"
REQ = "KSA Ticket Request"


def ents(employee):
	return frappe.get_all(ENT, filters={"employee": employee}, fields=["*"], order_by="due_date")


def new_request(employee, entitlement, **values):
	data = {
		"doctype": REQ,
		"employee": employee,
		"entitlement": entitlement,
		"posting_date": "2026-12-20",
		"travel_date": "2027-01-10",
		"return_date": "2027-01-30",
	}
	data.update(values)
	return frappe.get_doc(data).insert()


def act(doc, action):
	return apply_workflow(doc.as_dict(), action)


class TestTickets(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()
		ensure_structure()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_ticket_test")
		self.policy = ensure_ticket_policy()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="ksa_ticket_test")

	# ------------------------------------------------------------------ generation

	def test_entitlements_from_joining_date(self):
		emp = make_ticket_employee("2024-03-10")
		entitlements.generate(as_of="2026-12-20", employees=[emp.name])
		entitlements.generate(as_of="2026-12-20", employees=[emp.name])  # no duplicates
		rows = ents(emp.name)
		self.assertEqual([str(r.due_date) for r in rows], ["2025-03-10", "2026-03-10"])
		self.assertEqual([str(r.expiry_date) for r in rows], ["2026-03-09", "2027-03-09"])
		self.assertEqual([r.status for r in rows], ["Expired", "Available"])
		# employee 2000 + spouse 2000 + one child under 18 (1500); the 21-year-old is not covered
		self.assertEqual(rows[1].estimated_amount, 5500)
		self.assertEqual(rows[1].travellers_summary, "Employee + 1 spouse + 1 child")

	def test_two_year_cycle_and_generate_from(self):
		ensure_ticket_policy("_KSA Two Years", cycle_years=2, generate_from="2024-01-01")
		emp = make_ticket_employee("2020-06-01", policy="_KSA Two Years")
		entitlements.generate(as_of="2026-12-20", employees=[emp.name])
		self.assertEqual([str(r.due_date) for r in ents(emp.name)], ["2024-06-01", "2026-06-01"])

	def test_missing_destination_is_reported(self):
		emp = make_ticket_employee("2024-03-10")
		frappe.db.set_value("Employee", emp.name, "ksa_ticket_destination", None)
		summary = entitlements.generate(as_of="2026-12-20", employees=[emp.name])
		self.assertEqual(summary.missing_destination, 2)
		self.assertEqual(ents(emp.name)[1].estimated_amount, 0)

	def test_policy_refuses_duplicate_fares(self):
		with self.assertRaises(frappe.ValidationError):
			ensure_ticket_policy(
				"_KSA Dup",
				fares=[
					{"destination": DESTINATION, "traveller_type": "Employee", "travel_class": "Economy", "fare": 1},
					{"destination": DESTINATION, "traveller_type": "Employee", "travel_class": "Economy", "fare": 2},
				],
			)

	# ------------------------------------------------------------------ requests

	def available(self, emp):
		entitlements.generate(as_of="2026-12-20", employees=[emp.name])
		return next(r.name for r in ents(emp.name) if r.status == "Available")

	def test_company_booking_through_the_workflow(self):
		emp = make_ticket_employee()
		ent = self.available(emp)
		req = new_request(emp.name, ent)
		self.assertEqual([t.traveller_name for t in req.travellers], [emp.employee_name, "Sara", "Omar"])
		self.assertEqual(req.total_amount, 5500)
		self.assertEqual(req.status, "Draft")
		self.assertEqual(frappe.db.get_value(ENT, ent, "status"), "Requested")

		req = act(req, "Send for Approval")
		self.assertEqual(req.status, "Pending Approval")
		req = act(req, "Approve")
		self.assertEqual((req.status, req.docstatus), ("Approved", 1))
		self.assertEqual(frappe.db.get_value(ENT, ent, ["status", "ticket_request"]), ("Used", req.name))

		req = act(req, "Mark Issued")
		self.assertEqual(req.status, "Issued")

		req.reload()
		req.cancel()
		self.assertEqual(frappe.db.get_value(REQ, req.name, "status"), "Cancelled")
		self.assertEqual(frappe.db.get_value(ENT, ent, "status"), "Available")

	def test_one_request_per_entitlement(self):
		emp = make_ticket_employee()
		ent = self.available(emp)
		new_request(emp.name, ent)
		with self.assertRaises(frappe.ValidationError):
			new_request(emp.name, ent)

	def test_rejection_frees_the_entitlement(self):
		emp = make_ticket_employee()
		ent = self.available(emp)
		req = act(new_request(emp.name, ent), "Send for Approval")
		req = act(req, "Reject")
		self.assertEqual(req.status, "Rejected")
		self.assertEqual(frappe.db.get_value(ENT, ent, "status"), "Available")
		new_request(emp.name, ent)  # allowed again

	def test_deleting_a_draft_frees_the_entitlement(self):
		emp = make_ticket_employee()
		ent = self.available(emp)
		req = new_request(emp.name, ent)
		frappe.delete_doc(REQ, req.name)
		self.assertEqual(frappe.db.get_value(ENT, ent, "status"), "Available")

	def test_only_registered_dependents_travel(self):
		emp = make_ticket_employee()
		ent = self.available(emp)
		with self.assertRaises(frappe.ValidationError):
			new_request(
				emp.name,
				ent,
				travellers=[
					{"traveller_type": "Employee", "traveller_name": emp.employee_name},
					{"traveller_type": "Spouse", "traveller_name": "Someone Else"},
				],
			)
		with self.assertRaises(frappe.ValidationError):  # registered, but 21 years old
			new_request(
				emp.name,
				ent,
				travellers=[
					{"traveller_type": "Employee", "traveller_name": emp.employee_name},
					{"traveller_type": "Child", "traveller_name": "Adam", "date_of_birth": "2005-01-01"},
				],
			)

	def test_expired_entitlement_cannot_be_requested(self):
		emp = make_ticket_employee()
		entitlements.generate(as_of="2026-12-20", employees=[emp.name])
		expired = ents(emp.name)[0]
		self.assertEqual(expired.status, "Expired")
		with self.assertRaises(frappe.ValidationError):
			new_request(emp.name, expired.name)

	def test_mobile_request_fills_entitlement_and_destination(self):
		# the mobile app sends only the employee and dates: the server picks the rest
		emp = make_ticket_employee()
		ent = self.available(emp)
		req = new_request(emp.name, None, posting_date=None)
		self.assertEqual(req.entitlement, ent)
		self.assertEqual(req.destination, DESTINATION)
		self.assertEqual(str(req.posting_date), frappe.utils.today())
		self.assertEqual(req.total_amount, 5500)
		# nothing left to request: a clear message, not a missing-field error
		with self.assertRaises(frappe.ValidationError) as ctx:
			new_request(emp.name, None)
		self.assertIn("no available ticket entitlement", str(ctx.exception))

	def test_cash_needs_the_policy_to_allow_it(self):
		emp = make_ticket_employee()
		ent = self.available(emp)
		with self.assertRaises(frappe.ValidationError):
			new_request(emp.name, ent, settlement="Cash in Lieu", payroll_date="2027-01-01")

	def test_cash_in_lieu_goes_through_payroll(self):
		self.policy.allow_cash_in_lieu = 1
		self.policy.cash_component = TICKET_ALLOWANCE
		self.policy.save()
		emp = make_ticket_employee()
		assign_salary(emp.name, from_date="2025-01-01")
		ent = self.available(emp)
		req = new_request(emp.name, ent, settlement="Cash in Lieu", payroll_date="2027-01-25", travel_date=None)
		req = act(act(req, "Send for Approval"), "Approve")
		self.assertTrue(req.additional_salary)
		add = frappe.get_doc("Additional Salary", req.additional_salary)
		self.assertEqual((add.docstatus, add.amount, add.salary_component, str(add.payroll_date)), (1, 5500, TICKET_ALLOWANCE, "2027-01-25"))
		self.assertEqual((add.ref_doctype, add.ref_docname), (REQ, req.name))
		self.assertEqual(frappe.db.get_value(ENT, ent, "status"), "Cashed")

		req.reload()
		req.cancel()
		self.assertEqual(frappe.db.get_value("Additional Salary", add.name, "docstatus"), 2)
		self.assertEqual(frappe.db.get_value(ENT, ent, "status"), "Available")

	def test_hr_can_withdraw_an_entitlement(self):
		emp = make_ticket_employee()
		ent = frappe.get_doc(ENT, self.available(emp))
		ent.cancelled = 1
		ent.save()
		self.assertEqual(ent.status, "Cancelled")
		with self.assertRaises(frappe.ValidationError):
			new_request(emp.name, ent.name)

	def test_employee_sees_and_creates_only_own(self):
		mine, other = make_ticket_employee(), make_ticket_employee()
		ent_mine, ent_other = self.available(mine), self.available(other)
		new_request(other.name, ent_other)
		user = frappe.get_doc(
			{"doctype": "User", "email": f"ksa-t-{frappe.generate_hash(length=6)}@example.com", "first_name": "T", "send_welcome_email": 0}
		).insert(ignore_permissions=True)
		mine.reload()
		mine.user_id = user.name
		mine.create_user_permission = 0
		mine.save()

		frappe.set_user(user.name)
		own = new_request(mine.name, ent_mine)
		self.assertEqual(set(frappe.get_list(REQ, pluck="employee")), {mine.name})
		self.assertEqual(set(frappe.get_list(ENT, pluck="employee")), {mine.name})
		with self.assertRaises(frappe.PermissionError):
			new_request(other.name, ent_other)
		sent = act(own, "Send for Approval")
		self.assertEqual(sent.status, "Pending Approval")
		with self.assertRaises(WorkflowTransitionError):
			act(sent, "Approve")  # only HR approves
		self.assertEqual(frappe.db.get_value(REQ, own.name, ["status", "docstatus"]), ("Pending Approval", 0))

	# ------------------------------------------------------------------ reports

	def test_reports(self):
		from ksa_leave_tickets.tests.test_reports import report
		from ksa_leave_tickets.tests.utils import COMPANY

		emp = make_ticket_employee("2024-03-10")
		entitlements.generate(as_of="2026-12-20", employees=[emp.name])
		_c, rows = report("KSA Ticket Entitlements", employee=emp.name)
		self.assertEqual([r.status for r in rows], ["Expired", "Available"])

		module = frappe.get_module("ksa_leave_tickets.ksa_leave_tickets.report.ksa_ticket_cost_forecast.ksa_ticket_cost_forecast")
		_c, rows, _m, chart = module.execute(frappe._dict(company=COMPANY, from_date="2026-12-20", to_date="2027-12-31"))[:4]
		mine = [r for r in rows if r["employee"] == emp.name]
		self.assertEqual([(str(r["due_date"]), r["source"], r["amount"]) for r in mine], [("2026-03-10", "Available", 5500), ("2027-03-10", "Projected", 5500)])
		self.assertTrue(chart)
