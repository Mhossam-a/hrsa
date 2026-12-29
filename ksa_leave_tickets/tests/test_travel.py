"""Before a trip: the Iqama of everybody who travels, and the employee's passport."""

from unittest.mock import patch

import frappe
from frappe.utils import getdate

from ksa_leave_tickets.guide import demos
from ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_ticket_request.ksa_ticket_request import documents_of
from ksa_leave_tickets.ksa_mobile_app.api import approvals, engine
from ksa_leave_tickets.residency import travel
from ksa_leave_tickets.tests.test_tickets import act, ents, new_request
from ksa_leave_tickets.tests.utils import (
	BaseTestCase,
	as_in_production,
	ensure_basics,
	ensure_ticket_policy,
	make_ticket_employee,
)
from ksa_leave_tickets.tickets import entitlements

ALONE, FAMILY, FAMILY_ONLY = "Employee Only", "Employee and Family", "Family Only"
TODAY, LEAVES, BACK = "2026-12-20", "2027-01-10", "2027-01-30"  # the trip of ``new_request``
ENDS, LASTS = "2027-01-15", "2027-06-01"
SETTINGS = "KSA HR Settings"
RESIDENT, SAUDI = "Non-Saudi", "Saudi"


class TestBeforeATrip(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_travel")
		self.follow(60, 180)
		today = patch.object(travel, "today", lambda: TODAY)
		today.start()
		self.addCleanup(today.stop)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="ksa_travel")
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def follow(self, iqama, passport):
		frappe.db.set_single_value(SETTINGS, {"iqama_alert_days": iqama, "passport_alert_days": passport})
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def staff(self, sara=LASTS, omar=LASTS, iqama=LASTS, passport=LASTS, group=RESIDENT, separately=0, policy=None, **numbers):
		"""An employee with his wife Sara and his son Omar, and a ticket for each of them."""
		ensure_ticket_policy(family_separately=separately, **(policy or {}))
		family = [
			{"dependent_name": "Sara", "relation": "Spouse", "date_of_birth": "1992-05-01", "iqama_expiry": sara, "id_number": numbers.get("sara_id")},
			{"dependent_name": "Omar", "relation": "Child", "date_of_birth": "2021-02-01", "iqama_expiry": omar},
		]
		emp = make_ticket_employee(dependents=family)
		emp.update({"ksa_nationality_group": group, "ksa_iqama_expiry": iqama, "valid_upto": passport})
		emp.save()
		entitlements.generate(as_of=TODAY, employees=[emp.name])
		return emp, next(r.name for r in ents(emp.name) if r.status == "Available")

	def request(self, employee_values=None, **values):
		self.emp, ent = self.staff(**(employee_values or {}))
		return new_request(self.emp.name, ent, **values)

	def lines(self, req):
		about = travel.before_trip(req) or {"lines": []}
		return [(line["document"], line["dependent"]) for line in about["lines"]]

	def test_each_of_the_family_who_travels(self):
		req = self.request({"sara": ENDS})
		self.assertEqual(self.lines(req), [("Iqama", "Sara")])
		about = travel.before_trip(req)
		self.assertEqual((about["color"], about["title"], about["notes"]), ("orange", "Renew before the travel:", []))
		self.assertRegex(about["lines"][0]["text"], r"^The Iqama of Sara ends on .*15.*, and the return is on .*30.*\.$")
		self.assertIsNone(travel.before_trip(self.request()))
		self.assertEqual(self.lines(self.request({"sara": ENDS, "omar": ENDS, "iqama": ENDS, "passport": ENDS})), [("Iqama", None), ("Passport", None), ("Iqama", "Sara"), ("Iqama", "Omar")])

	def test_only_whoever_travels(self):
		everybody = {"sara": ENDS, "omar": ENDS, "iqama": ENDS, "separately": 1}
		self.assertEqual(self.lines(self.request(everybody, travelling=ALONE)), [("Iqama", None)])
		self.assertEqual(self.lines(self.request(everybody, travelling=FAMILY_ONLY)), [("Iqama", "Sara"), ("Iqama", "Omar")])
		req = self.request(everybody)
		req.set("travellers", [t for t in req.travellers if t.traveller_name != "Omar"])
		req.save()
		self.assertEqual(self.lines(req), [("Iqama", None), ("Iqama", "Sara")])

	def test_the_last_day_and_one_that_ended(self):
		self.assertEqual(self.lines(self.request({"sara": BACK})), [("Iqama", "Sara")])
		self.assertEqual(self.lines(self.request({"sara": "2027-01-31"})), [])
		about = travel.before_trip(self.request({"sara": "2026-12-19", "omar": ENDS}))
		self.assertEqual((about["color"], about["title"]), ("red", "Renew now:"))
		self.assertRegex(about["lines"][0]["text"], r"^The Iqama of Sara ended on .*19.*\.$")

	def test_somebody_who_left_already(self):
		req = self.request({"sara": ENDS})
		with patch.object(travel, "today", lambda: "2027-01-11"):
			self.assertEqual((travel.before_trip(req)["color"], travel.before_trip(req)["title"]), ("red", "Renew now:"))
		with patch.object(travel, "today", lambda: "2027-01-31"):  # back
			self.assertIsNone(travel.before_trip(req))

	def test_a_missing_date_is_said(self):
		"""Nothing on the screen would look like everything is fine."""
		about = travel.before_trip(self.request({"omar": None, "passport": None}))
		self.assertEqual((about["color"], about["lines"], about["enter"]), ("blue", [], "valid_upto"))
		self.assertEqual(about["notes"], [f"Not checked, because no date is entered: Passport ({self.emp.employee_name}), Iqama (Omar)."])
		self.follow(60, 0)
		self.assertEqual(travel.before_trip(self.request({"omar": None, "passport": None}))["notes"], ["Not checked, because no date is entered: Iqama (Omar)."])
		self.follow(0, 0)
		self.assertIsNone(travel.before_trip(self.request({"omar": None})))
		self.assertEqual(self.lines(self.request({"sara": ENDS})), [("Iqama", "Sara")])  # a date that was entered still counts

	def test_a_saudi_needs_no_iqama(self):
		nobody = {"sara": None, "omar": None, "iqama": None, "passport": None}
		self.assertIsNone(travel.before_trip(self.request({**nobody, "group": SAUDI})))
		wife = travel.before_trip(self.request({**nobody, "group": SAUDI, "sara_id": "2012345675"}))  # a resident
		self.assertEqual(wife["notes"], ["Not checked, because no date is entered: Iqama (Sara)."])
		saudi_wife = travel.before_trip(self.request({"sara": None, "sara_id": "1012345672"}))
		self.assertIsNone(saudi_wife)

	def test_a_request_without_a_return_date(self):
		"""The family can travel without a leave, so nothing fills it in."""
		req = self.request({"sara": ENDS, "separately": 1, "policy": {"requires_leave": 1}}, travelling=FAMILY_ONLY, return_date=None)
		self.assertIsNone(req.return_date)
		about = travel.before_trip(req)
		self.assertEqual((about["color"], about["lines"]), ("blue", []))
		self.assertIn("Without a return date", about["notes"][0])
		self.assertIsNone(travel.before_trip(self.request({"sara": None, "omar": None, "iqama": None, "passport": None, "group": SAUDI}, return_date=None)))

	def test_requests_nobody_travels_with(self):
		req = self.request({"sara": ENDS})
		for values in ({"settlement": "Cash in Lieu"}, {"status": "Rejected"}, {"status": "Cancelled"}):
			self.assertIsNone(travel.before_trip(frappe.get_doc({**req.as_dict(), **values})), values)

	def test_renewing_it_is_the_end_of_it(self):
		req = self.request({"sara": ENDS})
		renewal = {"doctype": "KSA Document Renewal", "employee": self.emp.name, "renewed_on": TODAY, "new_expiry": LASTS}
		frappe.get_doc({**renewal, "document": "Iqama", "dependent": travel.before_trip(req)["lines"][0]["dependent"]}).insert().submit()
		self.assertIsNone(travel.before_trip(req))

	def test_it_is_said_at_every_save_and_never_stops_one(self):
		frappe.clear_messages()
		req = self.request({"sara": ENDS, "iqama": "2026-12-01"})
		self.assertIn("The Iqama of Sara ends on", str(frappe.get_message_log()))
		frappe.clear_messages()
		req = act(act(req, "Send for Approval"), "Approve")
		self.assertEqual(req.status, "Approved")
		self.assertIn("The Iqama of Sara ends on", str(frappe.get_message_log()))

	def test_a_name_is_never_markup(self):
		self.emp, ent = self.staff()
		frappe.db.set_value("Employee", self.emp.name, {"employee_name": "<b>X</b>", "ksa_iqama_expiry": ENDS})
		frappe.clear_messages()
		new_request(self.emp.name, ent)
		self.assertIn("The Iqama of &lt;b&gt;X&lt;/b&gt; ends", str(frappe.get_message_log()))

	def test_the_form_asks_with_its_unsaved_changes(self):
		req = self.request({"sara": ENDS})
		changed = {**req.as_dict(), "return_date": "2027-01-12"}
		self.assertIsNone(documents_of(frappe.as_json(changed)))
		self.assertEqual(len(documents_of(frappe.as_json({**changed, "return_date": BACK}))["lines"]), 1)
		self.assertRaises(frappe.PermissionError, documents_of, {"doctype": "Employee", "employee": self.emp.name})

	def test_whoever_may_not_open_the_employee(self):
		user = "ksa.travel.employee@example.com"
		if not frappe.db.exists("User", user):
			frappe.get_doc({"doctype": "User", "email": user, "first_name": "Travel", "send_welcome_email": 0, "roles": [{"role": "Employee"}]}).insert()
		theirs, mine = self.request({"sara": ENDS}), self.request({"omar": ENDS})
		frappe.db.set_value("Employee", self.emp.name, "user_id", user)
		frappe.set_user(user)
		with as_in_production():
			self.assertEqual([x["dependent"] for x in documents_of(frappe.as_json(mine.as_dict()))["lines"]], ["Omar"])
			self.assertRaises(frappe.PermissionError, documents_of, frappe.as_json(theirs.as_dict()))
			self.assertIsNone(documents_of({**theirs.as_dict(), "name": "new-ksa-ticket-request-1", "__islocal": 1}))
			allowed = lambda doctype, *args, **kwargs: doctype != "Employee"  # noqa: E731 an approver with the request alone
			with patch.object(frappe, "has_permission", allowed), patch.object(frappe.model.document.Document, "check_permission", lambda *args: None):
				self.assertEqual(len(documents_of(frappe.as_json({**theirs.as_dict(), "return_date": "2027-01-12"}))["lines"]), 1)

	def test_the_phone_says_it_too(self):
		req = act(self.request({"sara": ENDS, "omar": None}), "Send for Approval")
		with patch.object(engine, "ensure_engine_access", lambda doctype: {"allow_edit": 0}):
			notice = engine.get(req.doctype, req.name, "en")["notice"]
			phone = engine.get(req.doctype, req.name, "ar")
		self.assertEqual((notice["color"], notice["title"]), ("orange", "Renew before the travel:"))
		self.assertEqual(notice["lines"], ["The Iqama of Sara ends on 15 January 2027, and the return is on 30 January 2027.", "Not checked, because no date is entered: Iqama (Omar)."])
		self.assertEqual(phone["notice"]["lines"][0], "إقامة Sara تنتهي في 15 يناير 2027، والعودة في 30 يناير 2027.")
		self.assertEqual({t["action"]: t["label"] for t in phone["transitions"]}, {"Approve": "موافقة", "Reject": "رفض"})
		card = next(x for x in approvals.collect("ar") if x["name"] == req.name)
		self.assertEqual((card["title"], card["state_label"], card["lines"][0]["value"]), ("طلب تذكرة سفر", "بانتظار الموافقة", "الموظف والعائلة"))
		card = next(x for x in approvals.collect("en") if x["name"] == req.name)
		self.assertEqual(card["notice"], notice)
		self.assertEqual([line["value"] for line in card["lines"]], [FAMILY, getdate(LEAVES), getdate(BACK)])
		with patch.object(engine, "ensure_engine_access", lambda doctype: {"allow_edit": 0}):
			self.assertIsNone(engine.get("Employee", self.emp.name, "en")["notice"])

	def test_the_trip_of_the_guide(self):
		"""What its animation shows, on the desk and on the phone, is what this request says."""
		req = self.request({"sara": demos.SARA_ENDS, "omar": None}, travel_date=demos.LEAVES, return_date=demos.BACK)
		in_arabic = lambda text: text.replace("Sara", demos.SARA[0]).replace("Omar", demos.OMAR[0])  # noqa: E731
		for lang, name in (("ar", in_arabic), ("en", str)):
			with patch.object(frappe.local, "lang", lang):
				screens = next(d for d in demos.for_topic("tickets", lang, frappe._) if "phone" in d["screens"])["screens"]
				about = travel.before_trip(req, written=demos.written)
			box = screens["request"]["blocks"][0]
			said = [about["title"], *(line["text"] for line in about["lines"]), *about["notes"]]
			self.assertEqual([box["color"], box["label"], *(row["cells"][0] for row in box["rows"])], [about["color"], *map(name, said)])
			phone, box = travel.on_phone(req, lang), screens["phone"]["blocks"][1]
			self.assertEqual([box["color"], box["label"], *(row["cells"][0] for row in box["rows"])], [phone["color"], *map(name, [phone["title"], *phone["lines"]])])
		omar = next(d.name for d in self.emp.ksa_dependents if d.dependent_name == "Omar")
		frappe.db.set_value("KSA Employee Dependent", omar, "iqama_expiry", demos.OMAR_ENDS)
		self.assertEqual(travel.before_trip(req)["notes"], [])
		renewal = {"doctype": "KSA Document Renewal", "employee": self.emp.name, "document": "Iqama", "dependent": "Sara", "renewed_on": TODAY}
		frappe.get_doc({**renewal, "new_expiry": demos.SARA_RENEWED}).insert().submit()
		self.assertIsNone(travel.before_trip(req))
