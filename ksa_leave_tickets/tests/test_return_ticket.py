import frappe

from ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_return_ticket_decision.ksa_return_ticket_decision import (
	who_pays,
)
from ksa_leave_tickets.tests.utils import (
	DESTINATION,
	BaseTestCase,
	ensure_basics,
	ensure_ticket_policy,
	make_ticket_employee,
)

DEC = "KSA Return Ticket Decision"
REASON = "KSA Ticket Leaving Reason"


def ensure_reason(name, initiated_by, legitimate=0):
	if frappe.db.exists(REASON, name):
		frappe.db.set_value(
			REASON, name, {"initiated_by": initiated_by, "legitimate": legitimate, "disabled": 0}
		)
	else:
		frappe.get_doc(
			{"doctype": REASON, "reason": name, "initiated_by": initiated_by, "legitimate": legitimate}
		).insert(ignore_permissions=True)
	return name


def leaving_employee(relieving="2027-03-31", nationality="Non-Saudi", **kwargs):
	emp = make_ticket_employee(**kwargs).name
	frappe.db.set_value("Employee", emp, {"relieving_date": relieving, "ksa_nationality_group": nationality})
	return emp


def new_decision(employee, reason, **values):
	data = {
		"doctype": DEC,
		"employee": employee,
		"leaving_reason": reason,
		"hr_note": "Checked with the manager",
	}
	data.update(values)
	return frappe.get_doc(data).insert()


class TestWhoPays(BaseTestCase):
	def test_rules(self):
		cases = [
			# initiated_by, legitimate, unfit, leaves_kingdom -> paid_by
			(("Contract End", 0, 0, 1), "Company"),
			(("Employer", 0, 0, 1), "Company"),
			(("Employee", 1, 0, 1), "Company"),
			(("Employee", 0, 0, 1), "Employee"),
			(("Employer", 0, 1, 1), "Employee"),  # unfit for work, whoever ended it
			(("Employee", 0, 0, 0), "No Ticket"),  # stays in the Kingdom
		]
		for args, expected in cases:
			self.assertEqual(who_pays(*args)[0], expected, args)

	def test_saudi_gets_no_return_ticket(self):
		# Article 40 covers non-Saudi workers only, whatever the reason
		for args in [("Employer", 0, 0, 1), ("Employee", 0, 0, 1), ("Employer", 0, 1, 1)]:
			self.assertEqual(who_pays(*args, "Saudi")[0], "No Ticket", args)


class TestReturnTicketDecision(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_return_test")
		self.policy = ensure_ticket_policy()
		self.end = ensure_reason("_KSA End of Contract", "Contract End")
		self.resign = ensure_reason("_KSA Resignation", "Employee", 0)
		self.breach = ensure_reason("_KSA Resignation Art 81", "Employee", 1)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="ksa_return_test")

	def test_needs_relieving_date(self):
		emp = make_ticket_employee().name
		with self.assertRaises(frappe.ValidationError):
			new_decision(emp, self.end)

	def test_needs_hr_note(self):
		emp = leaving_employee()
		with self.assertRaises(frappe.ValidationError):
			new_decision(emp, self.end, hr_note=" ")

	def test_company_pays_employee_only(self):
		emp = leaving_employee()
		doc = new_decision(emp, self.end)
		self.assertEqual(doc.paid_by, "Company")
		self.assertEqual(str(doc.relieving_date), "2027-03-31")
		self.assertEqual(doc.destination, DESTINATION)
		self.assertEqual([r.traveller_type for r in doc.travellers], ["Employee"])
		self.assertEqual(doc.total_amount, 2000)
		doc.submit()
		self.assertEqual(doc.status, "Company Pays")

	def test_dependents_only_when_ticked(self):
		emp = leaving_employee()
		doc = new_decision(emp, self.end, include_dependents=1)
		# spouse + the child under the age limit (the 21-year-old is left out)
		self.assertEqual(sorted(r.traveller_type for r in doc.travellers), ["Child", "Employee", "Spouse"])
		self.assertEqual(doc.total_amount, 2000 + 2000 + 1500)

	def test_resignation_without_legitimate_reason(self):
		emp = leaving_employee()
		doc = new_decision(emp, self.resign)
		self.assertEqual(doc.is_legitimate_reason, "No")
		self.assertEqual(doc.paid_by, "Employee")
		self.assertFalse(doc.travellers)
		self.assertEqual(doc.total_amount, 0)
		doc.submit()
		self.assertEqual(doc.status, "Employee Pays")

	def test_reason_default_and_hr_override(self):
		emp = leaving_employee()
		doc = new_decision(emp, self.breach)
		self.assertEqual(doc.is_legitimate_reason, "Yes")
		self.assertEqual(doc.paid_by, "Company")
		# HR decides this case is different: the override is kept while the reason stays the same
		doc.is_legitimate_reason = "No"
		doc.save()
		self.assertEqual(doc.paid_by, "Employee")
		# a new reason brings its own default again
		doc.leaving_reason = self.resign
		doc.is_legitimate_reason = "Yes"
		doc.save()
		self.assertEqual(doc.is_legitimate_reason, "No")

	def test_employer_end_ignores_legitimate_flag(self):
		emp = leaving_employee()
		doc = new_decision(emp, self.end, is_legitimate_reason="Yes")
		self.assertEqual(doc.is_legitimate_reason, "")
		self.assertEqual(doc.paid_by, "Company")

	def test_unfit_for_work(self):
		emp = leaving_employee()
		doc = new_decision(emp, self.end, unfit_for_work=1)
		self.assertEqual(doc.paid_by, "Employee")

	def test_stays_in_kingdom(self):
		emp = leaving_employee()
		doc = new_decision(emp, self.end, leaves_kingdom=0)
		self.assertEqual(doc.paid_by, "No Ticket")
		self.assertFalse(doc.travellers)

	def test_saudi_employee_gets_no_ticket(self):
		emp = leaving_employee(nationality="Saudi")
		doc = new_decision(emp, self.end)
		self.assertEqual(doc.paid_by, "No Ticket")
		self.assertEqual(doc.nationality_group, "Saudi")
		self.assertFalse(doc.travellers)

	def test_gcc_citizen_is_on_hold(self):
		emp = leaving_employee(nationality="GCC Citizen")
		doc = new_decision(emp, self.end)
		self.assertEqual(doc.paid_by, "On Hold")
		self.assertFalse(doc.travellers)
		with self.assertRaises(frappe.ValidationError):
			doc.submit()

	def test_gcc_citizen_who_stays_needs_no_ticket(self):
		emp = leaving_employee(nationality="GCC Citizen")
		self.assertEqual(new_decision(emp, self.end, leaves_kingdom=0).paid_by, "No Ticket")

	def test_nationality_is_required(self):
		emp = leaving_employee(nationality=None)
		with self.assertRaises(frappe.ValidationError):
			new_decision(emp, self.end)

	def test_company_pays_needs_policy(self):
		emp = leaving_employee()
		frappe.db.set_value("Employee", emp, "ksa_ticket_policy", None)
		with self.assertRaises(frappe.ValidationError):
			new_decision(emp, self.end)

	def test_one_decision_per_employee(self):
		emp = leaving_employee()
		new_decision(emp, self.end)
		with self.assertRaises(frappe.ValidationError):
			new_decision(emp, self.end)

	def test_issue_after_submit(self):
		emp = leaving_employee()
		doc = new_decision(emp, self.end)
		doc.submit()
		doc.ticket_number = "PNR123"
		doc.actual_cost = 1900
		doc.save()
		self.assertEqual(frappe.db.get_value(DEC, doc.name, "status"), "Issued")
		doc.cancel()
		self.assertEqual(frappe.db.get_value(DEC, doc.name, "status"), "Cancelled")

	def test_no_booking_when_employee_pays(self):
		emp = leaving_employee()
		doc = new_decision(emp, self.resign)
		doc.submit()
		doc.ticket_number = "PNR123"
		with self.assertRaises(frappe.ValidationError):
			doc.save()

	def test_employee_sees_only_own(self):
		from ksa_leave_tickets.permissions import return_ticket_query

		self.assertEqual(return_ticket_query("Administrator"), "")
