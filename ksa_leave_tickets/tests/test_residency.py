import frappe
from frappe.utils import add_days, getdate, today

from ksa_leave_tickets.residency import EXPIRED, IQAMA, MISSING, PASSPORT, SOON, VALID, alerts
from ksa_leave_tickets.residency.documents import before_return, collect, counts, for_employee
from ksa_leave_tickets.tests.utils import COMPANY, BaseTestCase, ensure_basics, make_employee

SETTINGS = "KSA HR Settings"
RENEWAL = "KSA Document Renewal"
HR = "ksa.residency.hr@example.com"
TODAY = getdate(today())


def renew(employee, document=IQAMA, days=365, submit=True, **values):
	doc = frappe.get_doc(
		{"doctype": RENEWAL, "employee": employee, "document": document, "renewed_on": today(), "new_expiry": add_days(TODAY, days), **values}
	).insert()
	if submit:
		doc.submit()
	return doc


class TestResidency(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_residency_test")
		frappe.db.set_single_value(
			SETTINGS,
			{
				"iqama_alert_days": 60, "work_permit_alert_days": 60, "medical_alert_days": 30, "passport_alert_days": 180,
				"residency_last_call_days": 14, "residency_alert_email": 0, "residency_alerted_on": None,
			},
		)
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="ksa_residency_test")
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def resident(self, **values):
		return make_employee(ksa_nationality_group="Non-Saudi", **values).name

	def states(self, name):
		return {(r["document"], r["dependent"]): r["state"] for r in for_employee(name)}

	def test_the_state_of_each_document(self):
		name = self.resident(ksa_iqama_expiry=add_days(TODAY, -1), ksa_work_permit_expiry=add_days(TODAY, 60), valid_upto=add_days(TODAY, 181))
		self.assertEqual(self.states(name), {(IQAMA, None): EXPIRED, ("Work Permit", None): SOON, (PASSPORT, None): VALID})
		self.assertEqual(self.states(self.resident())[(IQAMA, None)], MISSING)

	def test_a_saudi_has_no_iqama_but_the_dates_entered_are_followed(self):
		saudi = make_employee(ksa_nationality_group="Saudi").name
		self.assertEqual(for_employee(saudi), [])
		insured = make_employee(ksa_nationality_group="Saudi", ksa_medical_expiry=add_days(TODAY, 5)).name
		self.assertEqual(self.states(insured), {("Medical Insurance", None): SOON})

	def test_zero_days_turns_a_document_off(self):
		name = self.resident(ksa_iqama_expiry=add_days(TODAY, 3), ksa_work_permit_expiry=add_days(TODAY, 3))
		frappe.db.set_single_value(SETTINGS, "work_permit_alert_days", 0)
		frappe.clear_document_cache(SETTINGS, SETTINGS)
		self.assertNotIn(("Work Permit", None), self.states(name))
		self.assertEqual(counts(collect(COMPANY, employee=name))[SOON], 1)

	def test_a_renewal_writes_the_date_and_cancelling_takes_it_back(self):
		old = add_days(TODAY, 10)
		name = self.resident(ksa_iqama_expiry=old, ksa_id_number="2012345678")
		doc = renew(name, document_number="2098765432")
		self.assertEqual(frappe.db.get_value("Employee", name, ["ksa_iqama_expiry", "ksa_id_number"]), (getdate(add_days(TODAY, 365)), "2098765432"))
		self.assertEqual(getdate(doc.old_expiry), getdate(old))
		doc.cancel()
		self.assertEqual(frappe.db.get_value("Employee", name, ["ksa_iqama_expiry", "ksa_id_number"]), (getdate(old), "2012345678"))

	def test_cancelling_leaves_a_later_change_alone(self):
		name = self.resident(ksa_iqama_expiry=add_days(TODAY, 10))
		doc = renew(name)
		later = add_days(TODAY, 700)
		frappe.db.set_value("Employee", name, "ksa_iqama_expiry", later)
		doc.cancel()
		self.assertEqual(frappe.db.get_value("Employee", name, "ksa_iqama_expiry"), getdate(later))

	def test_the_new_date_must_be_later(self):
		name = self.resident(ksa_iqama_expiry=add_days(TODAY, 400))
		self.assertRaises(frappe.ValidationError, renew, name, days=365)

	def test_the_family_too(self):
		name = self.resident(ksa_dependents=[{"dependent_name": "Sara", "relation": "Spouse", "iqama_expiry": add_days(TODAY, 20)}])
		self.assertEqual(self.states(name)[(IQAMA, "Sara")], SOON)
		renew(name, dependent="Sara")
		self.assertEqual(self.states(name)[(IQAMA, "Sara")], VALID)
		self.assertRaises(frappe.ValidationError, renew, name, dependent="Nobody")

	def test_before_a_trip(self):
		name = self.resident(ksa_iqama_expiry=add_days(TODAY, 20), valid_upto=add_days(TODAY, 200))
		self.assertEqual(len(before_return(name, add_days(TODAY, 30))), 1)
		self.assertEqual(before_return(name, add_days(TODAY, 10)), [])
		self.assertEqual(before_return(name, None), [])

	# --------------------------------------------------------------------------- alerts

	def hr(self):
		if not frappe.db.exists("User", HR):
			frappe.get_doc({"doctype": "User", "email": HR, "first_name": "Residency HR", "send_welcome_email": 0, "roles": [{"role": "HR Manager"}]}).insert(ignore_permissions=True)

	def heard(self, name):
		return frappe.get_all("Notification Log", filters={"for_user": HR, "document_name": name}, pluck="subject")

	def test_each_alert_is_said_once(self):
		self.hr()
		name = self.resident(ksa_iqama_expiry=add_days(TODAY, 50))
		frappe.db.set_single_value(SETTINGS, "residency_alerted_on", add_days(TODAY, -30))
		before = alerts.collect
		alerts.collect = lambda: before(COMPANY, employee=name)
		try:
			alerts.send()
			self.assertEqual(len(self.heard(name)), 1)
			alerts.send()  # the same day again
			frappe.db.set_single_value(SETTINGS, "residency_alerted_on", add_days(TODAY, -1))
			alerts.send()  # the next day: nothing new happened
			self.assertEqual(len(self.heard(name)), 1)
		finally:
			alerts.collect = before

	def test_the_dates_an_alert_is_due(self):
		row = lambda left: frappe._dict(document=IQAMA, expiry=add_days(TODAY, left))  # noqa: E731
		due = lambda left: bool(alerts.due([row(left)], getdate(add_days(TODAY, -1)), TODAY, {IQAMA: 60}, 14))  # noqa: E731
		self.assertEqual([due(x) for x in (61, 60, 59, 15, 14, 13, 1, 0, -1)], [False, True, False, False, True, False, False, True, False])

	def test_the_report(self):
		from ksa_leave_tickets.ksa_leave_tickets.report.ksa_residency_and_documents.ksa_residency_and_documents import (
			execute,
		)

		name = self.resident(ksa_iqama_expiry=add_days(TODAY, 3), valid_upto=add_days(TODAY, 900))
		_columns, rows, _message, chart, summary = execute({"employee": name})
		self.assertEqual([r.document for r in rows], [IQAMA])
		self.assertEqual(len(execute({"employee": name, "show": "All"})[1]), 3)
		self.assertTrue(chart["data"]["labels"])
		self.assertEqual([c["value"] for c in summary[:4]], [0, 1, 1, 1])
