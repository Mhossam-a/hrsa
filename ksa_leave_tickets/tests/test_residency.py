from unittest.mock import patch

import frappe
from frappe.utils import add_days, getdate, today

from ksa_leave_tickets.residency import EXPIRED, IQAMA, MEDICAL, MISSING, PASSPORT, SOON, VALID, alerts, documents
from ksa_leave_tickets.residency.documents import collect, counts, for_employee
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
		self.assertEqual(self.states(name), {(IQAMA, None): EXPIRED, ("Work Permit", None): SOON, (MEDICAL, None): MISSING, (PASSPORT, None): VALID})
		self.assertEqual(self.states(self.resident())[(IQAMA, None)], MISSING)

	def test_a_saudi_needs_medical_insurance_only_and_other_dates_are_followed(self):
		saudi = make_employee(ksa_nationality_group="Saudi").name
		self.assertEqual(self.states(saudi), {(MEDICAL, None): MISSING})
		insured = make_employee(ksa_nationality_group="Saudi", ksa_medical_expiry=add_days(TODAY, 5), valid_upto=add_days(TODAY, 900)).name
		self.assertEqual(self.states(insured), {(MEDICAL, None): SOON, (PASSPORT, None): VALID})

	def test_the_form_knows_what_is_urgent_and_where_to_fill_in_the_rest(self):
		"""The table on the employee: an Iqama with 3 days left, no number, and no other date."""
		rows = {r["document"]: r for r in for_employee(self.resident(ksa_iqama_expiry=add_days(TODAY, 3)))}
		self.assertEqual((rows[IQAMA]["state"], rows[IQAMA]["days_left"], rows[IQAMA]["urgent"]), (SOON, 3, 1))
		self.assertEqual((rows[IQAMA]["number"], rows[IQAMA]["number_field"]), (None, "ksa_id_number"))
		fields = {name: r["field"] for name, r in rows.items() if r["state"] == MISSING}
		self.assertEqual(fields, {"Work Permit": "ksa_work_permit_expiry", MEDICAL: "ksa_medical_expiry", PASSPORT: "valid_upto"})
		for field in (*fields.values(), "ksa_id_number"):
			self.assertTrue(frappe.get_meta("Employee").has_field(field))
		urgent = lambda left: for_employee(self.resident(ksa_iqama_expiry=add_days(TODAY, left)))[0]["urgent"]  # noqa: E731
		self.assertEqual([urgent(x) for x in (15, 14, 0, -1)], [0, 1, 1, 1])

	def test_a_hijri_date_is_refused(self):
		self.assertRaisesRegex(frappe.ValidationError, "Hijri", self.resident, ksa_iqama_expiry="1448-07-20")
		self.assertRaisesRegex(frappe.ValidationError, "Hijri", self.resident, valid_upto="1450-01-01")
		family = [{"dependent_name": "Sara", "relation": "Spouse", "iqama_expiry": "1448-07-20"}]
		self.assertRaisesRegex(frappe.ValidationError, "Sara", self.resident, ksa_dependents=family)
		name = self.resident(ksa_iqama_expiry=add_days(TODAY, 10))
		self.assertRaisesRegex(frappe.ValidationError, "Hijri", renew, name, new_expiry="1449-07-20")
		# one that was already there doesn't stop another change
		frappe.db.set_value("Employee", name, "ksa_work_permit_expiry", "1448-07-20")
		emp = frappe.get_doc("Employee", name)
		emp.ksa_id_number = "2012345675"
		emp.save()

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

	def test_an_old_renewal_can_be_recorded_and_is_said_to_be_over(self):
		name = self.resident(ksa_iqama_expiry=add_days(TODAY, -800))
		frappe.clear_messages()
		renew(name, days=-435)
		self.assertIn("already passed", str(frappe.get_message_log()))
		self.assertEqual(self.states(name)[(IQAMA, None)], EXPIRED)

	def test_the_new_date_must_be_later(self):
		name = self.resident(ksa_iqama_expiry=add_days(TODAY, 400))
		self.assertRaises(frappe.ValidationError, renew, name, days=365)

	def test_the_family_too(self):
		name = self.resident(ksa_dependents=[{"dependent_name": "Sara", "relation": "Spouse", "iqama_expiry": add_days(TODAY, 20)}])
		self.assertEqual(self.states(name)[(IQAMA, "Sara")], SOON)
		renew(name, dependent="Sara")
		self.assertEqual(self.states(name)[(IQAMA, "Sara")], VALID)
		self.assertRaises(frappe.ValidationError, renew, name, dependent="Nobody")

	def test_the_passports_of_the_family(self):
		sara = {"dependent_name": "Sara", "relation": "Spouse", "passport_expiry": add_days(TODAY, 100), "passport_number": "A1"}
		omar = {"dependent_name": "Omar", "relation": "Child", "iqama_expiry": add_days(TODAY, 300), "passport_expiry": add_days(TODAY, 300)}
		name = self.resident(ksa_dependents=[sara, omar])
		states = self.states(name)
		self.assertEqual((states[(PASSPORT, "Sara")], states[(PASSPORT, "Omar")], states[(IQAMA, "Omar")]), (SOON, VALID, VALID))
		self.assertNotIn((IQAMA, "Sara"), states)  # no date, so it is not followed
		doc = renew(name, document=PASSPORT, dependent="Sara", document_number="B2")
		row = lambda: next(r for r in frappe.get_doc("Employee", name).ksa_dependents if r.dependent_name == "Sara")  # noqa: E731
		self.assertEqual((self.states(name)[(PASSPORT, "Sara")], row().passport_number, row().iqama_expiry), (VALID, "B2", None))
		doc.cancel()
		self.assertEqual((getdate(row().passport_expiry), row().passport_number), (getdate(add_days(TODAY, 100)), "A1"))
		self.assertFalse(renew(name, document="Medical Insurance", dependent="Sara").dependent)  # only the employee has one here

	# --------------------------------------------------------------------------- alerts

	def hr(self):
		if not frappe.db.exists("User", HR):
			frappe.get_doc({"doctype": "User", "email": HR, "first_name": "Residency HR", "send_welcome_email": 0, "roles": [{"role": "HR Manager"}]}).insert(ignore_permissions=True)

	def heard(self, name):
		return frappe.get_all("Notification Log", filters={"for_user": HR, "document_name": name}, pluck="subject")

	def nights(self, name, *nights):
		"""The nights on which HR hears about the employee, when the job runs on each of ``nights``."""
		self.hr()
		heard = []
		for n in nights:
			before = len(self.heard(name))
			day = lambda n=n: str(add_days(TODAY, n))  # noqa: E731
			with patch.object(alerts, "today", day), patch.object(documents, "today", day), patch.object(alerts, "collect", lambda: collect(COMPANY, employee=name)):
				alerts.send()
			heard += [n] * (len(self.heard(name)) - before)
		return heard

	def test_each_alert_is_said_once(self):
		name = self.resident(ksa_iqama_expiry=add_days(TODAY, 50))
		self.assertEqual(self.nights(name, 0, 0, 1, 2, 3), [0])
		self.assertEqual(self.nights(name, *range(30, 60)), [36, 50])  # 14 days before, and the last day
		self.assertIn("ends today", self.heard(name)[0] + self.heard(name)[-1])

	def test_a_date_typed_late_is_told_the_next_morning(self):
		"""Typed after last night's run, inside the alert period or already ended."""
		self.assertEqual(self.nights(self.resident(ksa_iqama_expiry=add_days(TODAY, 3)), *range(1, 10)), [1, 3])
		self.assertEqual(self.nights(self.resident(ksa_iqama_expiry=add_days(TODAY, 40)), *range(1, 50)), [1, 26, 40])
		self.assertEqual(self.nights(self.resident(ksa_iqama_expiry=add_days(TODAY, -10)), *range(1, 10)), [1])
		self.assertEqual(self.nights(self.resident(ksa_iqama_expiry=add_days(TODAY, 400)), *range(1, 10)), [])

	def test_a_renewed_document_starts_again(self):
		name = self.resident(ksa_iqama_expiry=add_days(TODAY, 3), ksa_dependents=[{"dependent_name": "Sara", "relation": "Spouse", "iqama_expiry": add_days(TODAY, 3)}])
		self.assertEqual(self.nights(name, 0, 1), [0, 0])  # the employee and Sara
		renew(name, days=365)
		self.assertEqual(self.nights(name, 2, 3, 305, 306), [3, 305])  # her last day, and 60 days before the new date

	def test_the_iqama_and_the_passport_of_one_person_are_two_alerts(self):
		sara = {"dependent_name": "Sara", "relation": "Spouse", "iqama_expiry": add_days(TODAY, 61), "passport_expiry": add_days(TODAY, 185)}
		name = self.resident(ksa_dependents=[sara])
		self.assertEqual(self.nights(name, 0, 1, 2, 3, 4, 5, 6), [1, 5])  # 60 and 180 days before
		self.assertEqual(sorted(x.split(" of ")[0] for x in self.heard(name)), ["Iqama", "Passport"])

	def test_what_was_said_survives_a_form_left_open(self):
		name = self.resident(ksa_iqama_expiry=add_days(TODAY, 50))
		still_open = frappe.get_doc("Employee", name)
		self.assertEqual(self.nights(name, 0), [0])
		still_open.ksa_medical_expiry = add_days(TODAY, 300)
		still_open.save()
		self.assertEqual(self.nights(name, 1, 2), [])
		copy = frappe.copy_doc(frappe.get_doc("Employee", name), ignore_no_copy=False)
		self.assertFalse(copy.get(documents.TOLD))

	def test_nobody_to_tell_means_it_stays_due(self):
		name = self.resident(ksa_iqama_expiry=add_days(TODAY, 50))
		with patch.object(alerts, "hr_managers", return_value=[]):
			self.assertEqual(self.nights(name, 0), [])
		self.assertEqual(self.nights(name, 1), [1])

	def test_the_dates_an_alert_is_due(self):
		row = lambda left: frappe._dict(employee="E", document=IQAMA, expiry=add_days(TODAY, left))  # noqa: E731
		said = lambda left: {"E": {IQAMA: [str(getdate(add_days(TODAY, left))), str(add_days(TODAY, -1))]}}  # noqa: E731
		due = lambda left: bool(alerts.due([row(left)], said(left), TODAY, {IQAMA: 60}, 14))  # noqa: E731
		self.assertEqual([due(x) for x in (61, 60, 59, 15, 14, 13, 1, 0, -1)], [False, True, False, False, True, False, False, True, False])
		first = lambda left: bool(alerts.due([row(left)], {}, TODAY, {IQAMA: 60}, 14))  # noqa: E731
		self.assertEqual([first(x) for x in (61, 60, 3, -5)], [False, True, True, True])

	def test_the_report(self):
		from ksa_leave_tickets.ksa_leave_tickets.report.ksa_residency_and_documents.ksa_residency_and_documents import (
			execute,
		)

		name = self.resident(ksa_iqama_expiry=add_days(TODAY, 3), valid_upto=add_days(TODAY, 900))
		_columns, rows, _message, chart, summary = execute({"employee": name})
		self.assertEqual([r.document for r in rows], [IQAMA])
		self.assertEqual(len(execute({"employee": name, "show": "All"})[1]), 4)
		self.assertTrue(chart["data"]["labels"])
		self.assertEqual([c["value"] for c in summary[:4]], [0, 1, 1, 2])
