"""Who travels: the employee alone, with the family, or the family alone."""

import frappe

from ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_ticket_request.ksa_ticket_request import (
	left_out,
	travellers_for,
)
from ksa_leave_tickets.tests.test_tickets import ENT, REQ, act, ents, new_request
from ksa_leave_tickets.tests.utils import (
	BaseTestCase,
	ensure_basics,
	ensure_ticket_policy,
	make_ticket_employee,
)
from ksa_leave_tickets.tickets import entitlements

ALONE, FAMILY, FAMILY_ONLY = "Employee Only", "Employee and Family", "Family Only"


class TestTicketFamily(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_ticket_family")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="ksa_ticket_family")

	def ready(self, separately=0, policy=None, **employee):
		self.policy = ensure_ticket_policy(family_separately=separately, **(policy or {}))
		emp = make_ticket_employee(**employee)
		entitlements.generate(as_of="2026-12-20", employees=[emp.name])
		return emp, next(r.name for r in ents(emp.name) if r.status == "Available")

	def ent(self, name):
		return frappe.db.get_value(ENT, name, ["status", "people", "travellers_summary", "estimated_amount", "partly_used"], as_dict=True)

	def approve(self, req):
		return act(act(req, "Send for Approval"), "Approve")

	def names(self, req):
		return [t.traveller_type for t in req.travellers]

	def test_the_choice_fills_the_table_and_the_cost(self):
		emp, ent = self.ready()
		self.assertEqual((self.ent(ent).people, self.ent(ent).estimated_amount), (3, 5500))
		req = new_request(emp.name, ent, travelling=ALONE)
		self.assertEqual((self.names(req), req.total_amount), (["Employee"], 2000))
		req.travelling = FAMILY
		req.save()
		self.assertEqual((self.names(req), req.total_amount), (["Employee", "Spouse", "Child"], 5500))
		req.travelling = ALONE
		req.save()
		self.assertEqual((self.names(req), req.total_amount), (["Employee"], 2000))

	def test_empty_means_everybody(self):
		emp, ent = self.ready()
		self.assertEqual(new_request(emp.name, ent).travelling, FAMILY)
		single, own = self.ready(dependents=[])
		req = new_request(single.name, own, travelling=FAMILY)
		self.assertEqual((req.travelling, self.names(req)), (ALONE, ["Employee"]))
		self.assertEqual((self.ent(own).people, self.ent(own).travellers_summary), (1, "Employee Only"))

	def test_a_member_removed_by_hand_stays_removed(self):
		emp, ent = self.ready()
		req = new_request(emp.name, ent)
		req.set("travellers", [t for t in req.travellers if t.traveller_type != "Child"])
		req.save()
		req.save()
		self.assertEqual(self.names(req), ["Employee", "Spouse"])
		self.assertEqual(left_out(req), {"names": ["Omar"], "kept_until": None})

	def test_together_only_one_request_uses_the_whole_entitlement(self):
		emp, ent = self.ready()
		self.approve(new_request(emp.name, ent, travelling=ALONE))
		self.assertEqual(self.ent(ent).status, "Used")
		self.assertRaises(frappe.ValidationError, new_request, emp.name, ent, travelling=FAMILY)
		other, own = self.ready()
		self.assertRaises(frappe.ValidationError, new_request, other.name, own, travelling=FAMILY_ONLY)

	def test_separately_the_family_travels_later(self):
		emp, ent = self.ready(separately=1)
		first = self.approve(new_request(emp.name, ent, travelling=ALONE))
		left = self.ent(ent)
		self.assertEqual((left.status, left.people, left.estimated_amount, left.partly_used), ("Available", 2, 3500, 1))
		self.assertEqual(left.travellers_summary, "1 spouse + 1 child")
		self.assertEqual(left_out(first)["names"], ["Sara", "Omar"])
		self.assertTrue(left_out(first)["kept_until"])

		second = new_request(emp.name, ent)  # nobody has to say it is the family's turn
		self.assertEqual((second.travelling, self.names(second), second.total_amount), (FAMILY_ONLY, ["Spouse", "Child"], 3500))
		self.assertEqual(self.ent(ent).status, "Requested")
		second = self.approve(second)
		self.assertEqual((self.ent(ent).status, self.ent(ent).partly_used), ("Used", 0))
		self.assertIsNone(left_out(second))

		second.reload()
		second.cancel()  # their tickets are waiting again
		self.assertEqual((self.ent(ent).status, self.ent(ent).people), ("Available", 2))
		first = frappe.get_doc(REQ, first.name)
		first.cancel()
		self.assertEqual((self.ent(ent).status, self.ent(ent).people, self.ent(ent).estimated_amount), ("Available", 3, 5500))

	def test_nobody_gets_two_tickets(self):
		emp, ent = self.ready(separately=1)
		new_request(emp.name, ent, travelling=ALONE)
		self.assertRaises(frappe.ValidationError, new_request, emp.name, ent, travelling=ALONE)
		both = [{"traveller_type": "Employee", "traveller_name": emp.employee_name}, {"traveller_type": "Spouse", "traveller_name": "Sara"}]
		self.assertRaises(frappe.ValidationError, new_request, emp.name, ent, travellers=both)

	def test_the_family_needs_no_leave_and_the_employee_does(self):
		emp, ent = self.ready(separately=1, policy={"requires_leave": 1})
		self.assertRaises(frappe.ValidationError, new_request, emp.name, ent, travelling=ALONE)
		req = new_request(emp.name, ent, travelling=FAMILY_ONLY)
		self.assertIsNone(req.leave_application)
		self.assertEqual(self.names(req), ["Spouse", "Child"])

	def test_changing_the_policy_settles_the_family(self):
		emp, ent = self.ready()
		self.approve(new_request(emp.name, ent, travelling=ALONE))
		self.assertEqual(self.ent(ent).status, "Used")
		self.policy.reload()
		self.policy.family_separately = 1
		self.policy.save()
		self.assertEqual((self.ent(ent).status, self.ent(ent).people), ("Available", 2))
		self.policy.family_separately = 0
		self.policy.save()
		self.assertEqual(self.ent(ent).status, "Used")

	def test_the_form_offers_only_what_is_possible(self):
		emp, ent = self.ready()
		self.assertEqual(travellers_for(emp.name, ent)["choices"], [FAMILY, ALONE])
		emp, ent = self.ready(separately=1)
		self.assertEqual(travellers_for(emp.name, ent)["choices"], [FAMILY, ALONE, FAMILY_ONLY])
		self.assertEqual([r["traveller_type"] for r in travellers_for(emp.name, ent, FAMILY_ONLY)["rows"]], ["Spouse", "Child"])
		new_request(emp.name, ent, travelling=ALONE)
		self.assertEqual(travellers_for(emp.name, ent)["choices"], [FAMILY_ONLY])

	def test_the_reports_tell_alone_from_family(self):
		from ksa_leave_tickets.tests.test_reports import report, summary

		emp, ent = self.ready()
		_c, rows = report("KSA Ticket Entitlements", employee=emp.name, tickets_for="With Family")
		self.assertIn(ent, [r.name for r in rows])
		_c, rows = report("KSA Ticket Entitlements", employee=emp.name, tickets_for="Employee Only")
		self.assertEqual(rows, [])
		req = new_request(emp.name, ent, travelling=ALONE)
		_c, rows = report("KSA Ticket Register", employee=emp.name)
		self.assertEqual([(r.name, r.travelling, r.travellers) for r in rows], [(req.name, ALONE, 1)])
		cards = summary("KSA Ticket Register", employee=emp.name)
		self.assertEqual((cards["Travelling Alone"], cards["With Family"]), (1, 0))

	def test_old_documents_are_filled(self):
		from ksa_leave_tickets.patches.ticket_people import execute

		emp, ent = self.ready()
		req = new_request(emp.name, ent)
		frappe.db.set_value(REQ, req.name, "travelling", None)
		frappe.db.set_value(ENT, ent, "people", 0)
		execute()
		self.assertEqual(frappe.db.get_value(REQ, req.name, "travelling"), FAMILY)
		self.assertEqual(self.ent(ent).people, 3)
