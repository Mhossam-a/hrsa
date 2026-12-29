"""Before a trip: the Iqama and the passport of everybody who travels."""

from unittest.mock import patch

import frappe
from frappe.utils import getdate

from ksa_leave_tickets.guide import demos
from ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_ticket_request.ksa_ticket_request import documents_of
from ksa_leave_tickets.ksa_mobile_app.api import approvals, engine
from ksa_leave_tickets.patches import passport_travel_days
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
RESIDENT, SAUDI, GCC = "Non-Saudi", "Saudi", "GCC Citizen"


class TestBeforeATrip(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_travel")
		self.follow(60, 180)
		self.days_after_travel(90)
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

	def days_after_travel(self, days):
		frappe.db.set_single_value(SETTINGS, "passport_travel_days", days)
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def staff(self, sara=LASTS, omar=LASTS, iqama=LASTS, passport=LASTS, group=RESIDENT, separately=0, policy=None, **more):
		"""An employee with his wife Sara and his son Omar, and a ticket for each of them."""
		ensure_ticket_policy(family_separately=separately, **(policy or {}))
		family = [
			{"dependent_name": "Sara", "relation": "Spouse", "date_of_birth": "1992-05-01", "iqama_expiry": sara, "passport_expiry": more.get("sara_passport", LASTS), "id_number": more.get("sara_id")},
			{"dependent_name": "Omar", "relation": "Child", "date_of_birth": "2021-02-01", "iqama_expiry": omar, "passport_expiry": more.get("omar_passport", LASTS)},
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
		missing = {"omar": None, "passport": None, "sara_passport": None}
		about = travel.before_trip(self.request(missing))
		self.assertEqual((about["color"], about["lines"], about["enter"]), ("blue", [], "valid_upto"))
		self.assertEqual(about["notes"], [f"Not checked, because no date is entered: Passport ({self.emp.employee_name}, Sara), Iqama (Omar)."])
		self.follow(60, 0)
		self.assertEqual(travel.before_trip(self.request(missing))["notes"], ["Not checked, because no date is entered: Iqama (Omar)."])
		self.follow(0, 0)
		self.assertIsNone(travel.before_trip(self.request(missing)))
		self.assertEqual(self.lines(self.request({"sara": ENDS})), [("Iqama", "Sara")])  # a date that was entered still counts

	def test_a_saudi_needs_no_iqama(self):
		nobody = {"sara": None, "omar": None, "iqama": None, "passport": None, "sara_passport": None, "omar_passport": None}
		self.assertIsNone(travel.before_trip(self.request({**nobody, "group": SAUDI})))
		wife = travel.before_trip(self.request({**nobody, "group": SAUDI, "sara_id": "2012345675"}))  # a resident
		self.assertEqual(wife["notes"], ["Not checked, because no date is entered: Iqama (Sara), Passport (Sara)."])
		saudi_wife = travel.before_trip(self.request({"sara": None, "sara_passport": None, "sara_id": "1012345672"}))
		self.assertIsNone(saudi_wife)

	def test_a_request_without_a_return_date(self):
		"""The family can travel without a leave, so nothing fills it in."""
		req = self.request({"sara": ENDS, "separately": 1, "policy": {"requires_leave": 1}}, travelling=FAMILY_ONLY, return_date=None)
		self.assertIsNone(req.return_date)
		about = travel.before_trip(req)
		self.assertEqual((about["color"], about["lines"]), ("blue", []))
		self.assertIn("Without a return date", about["notes"][0])
		nobody = {"sara": None, "omar": None, "iqama": None, "passport": None, "sara_passport": None, "omar_passport": None, "group": SAUDI}
		self.assertIsNone(travel.before_trip(self.request(nobody, return_date=None)))
		ends = {"sara": "2027-01-05", "omar_passport": LEAVES, "separately": 1, "policy": {"requires_leave": 1}}  # known without it
		texts = [line["text"] for line in travel.before_trip(self.request(ends, travelling=FAMILY_ONLY, return_date=None))["lines"]]
		self.assertRegex(texts[0], r"^The Iqama of Sara ends on .*05.*, and the travel is on .*10.*\.$")
		self.assertRegex(texts[1], r"^The passport of Omar ends on .*10.*, and the travel is on .*10.*\.$")

	def test_a_passport_needs_90_days_after_the_travel(self):
		"""The exit and re-entry visa asks for more than 90 days, so a passport that lasts until the return is not enough."""
		day_90, day_91 = "2027-04-10", "2027-04-11"
		everybody = lambda day: {"passport": day, "sara_passport": day, "omar_passport": day}  # noqa: E731
		req = self.request(everybody(day_90))
		self.assertEqual(self.lines(req), [("Passport", None), ("Passport", "Sara"), ("Passport", "Omar")])
		about = travel.before_trip(req)
		self.assertEqual((about["color"], about["title"], about["notes"]), ("orange", "Renew before the travel:", []))
		self.assertRegex(about["lines"][1]["text"], r"^The passport of Sara ends on .*, 90 days after the travel\. The exit and re-entry visa needs more than 90 days\.$")
		self.assertIsNone(travel.before_trip(self.request(everybody(day_91))))
		self.assertIsNone(travel.before_trip(self.request({"sara": day_90, "omar": day_90, "iqama": day_90})))  # not an Iqama
		with patch.object(travel, "today", lambda: "2027-01-11"):  # away, so the visa was issued
			self.assertIsNone(travel.before_trip(req))
		no_return = self.request({**everybody(day_90), "separately": 1, "policy": {"requires_leave": 1}}, travelling=FAMILY_ONLY, return_date=None)
		self.assertEqual(self.lines(no_return), [("Passport", "Sara"), ("Passport", "Omar")])

	def test_one_that_ends_before_the_return_says_only_that(self):
		text = travel.before_trip(self.request({"omar_passport": ENDS}))["lines"][0]["text"]
		self.assertRegex(text, r"^The passport of Omar ends on .*15.*, and the return is on .*30.*\.$")

	def test_the_90_days_are_a_setting(self):
		passport = {"sara_passport": "2027-04-10"}
		self.days_after_travel(0)
		self.assertIsNone(travel.before_trip(self.request(passport)))
		self.assertEqual(self.lines(self.request({"sara_passport": ENDS})), [("Passport", "Sara")])
		self.days_after_travel(180)
		about = travel.before_trip(self.request(passport))  # the other two have 142 days
		self.assertEqual([line["dependent"] for line in about["lines"]], [None, "Sara", "Omar"])
		text = about["lines"][1]["text"]
		self.assertTrue(text.endswith("90 days after the travel. The travel needs more than 180 days."), text)

	def test_a_site_from_before_starts_with_90(self):
		value = lambda: frappe.db.get_single_value(SETTINGS, "passport_travel_days", cache=False)  # noqa: E731
		self.days_after_travel(0)  # somebody's choice stays
		passport_travel_days.execute()
		self.assertEqual(value(), 0)
		frappe.db.delete("Singles", {"doctype": SETTINGS, "field": "passport_travel_days"})
		passport_travel_days.execute()
		self.assertEqual(value(), 90)

	def test_a_citizen_needs_no_visa(self):
		passport = {"sara_passport": "2027-04-01"}
		text = travel.before_trip(self.request({**passport, "group": SAUDI}))["lines"][0]["text"]
		self.assertTrue(text.endswith("81 days after the travel. The travel needs more than 90 days."), text)
		self.assertIsNone(travel.before_trip(self.request({**passport, "group": GCC})))  # travels in the Gulf with the ID

	def test_the_passport_is_the_number_on_the_ticket(self):
		self.emp, ent = self.staff(sara_id="2012345675")
		me = self.emp.employee_name
		frappe.db.set_value("Employee", self.emp.name, "ksa_id_number", "2087654323")
		numbers = lambda: {t.traveller_name: t.id_number for t in new_request(self.emp.name, ent).travellers}  # noqa: E731
		self.assertEqual({k: v for k, v in numbers().items() if v}, {me: "2087654323", "Sara": "2012345675"})
		frappe.db.set_value("KSA Employee Dependent", {"parent": self.emp.name, "dependent_name": "Sara"}, "passport_number", "A1234567")
		frappe.db.set_value("Employee", self.emp.name, "passport_number", "A1234566")
		frappe.db.delete("KSA Ticket Request", {"employee": self.emp.name})
		self.assertEqual({k: v for k, v in numbers().items() if v}, {me: "A1234566", "Sara": "A1234567"})

	def test_requests_nobody_travels_with(self):
		req = self.request({"sara": ENDS})
		for values in ({"settlement": "Cash in Lieu"}, {"status": "Rejected"}, {"status": "Cancelled"}):
			self.assertIsNone(travel.before_trip(frappe.get_doc({**req.as_dict(), **values})), values)

	def test_renewing_it_is_the_end_of_it(self):
		req = self.request({"sara": ENDS})
		renewal = {"doctype": "KSA Document Renewal", "employee": self.emp.name, "renewed_on": TODAY, "new_expiry": LASTS}
		frappe.get_doc({**renewal, "document": "Iqama", "dependent": travel.before_trip(req)["lines"][0]["dependent"]}).insert().submit()
		self.assertIsNone(travel.before_trip(req))
		req = self.request({"omar_passport": ENDS})
		renewal["employee"] = self.emp.name
		frappe.get_doc({**renewal, "document": "Passport", "dependent": travel.before_trip(req)["lines"][0]["dependent"]}).insert().submit()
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

	def screens(self, lang, screen):
		"""The screens of the animation that has this one."""
		return next(d["screens"] for d in demos.for_topic("tickets", lang, frappe._) if screen in d["screens"])

	def test_the_passport_of_the_guide(self):
		"""Its animation shows what the box says, and counts the days the same way."""
		req = self.request({"omar_passport": demos.LAYLA_ENDS}, travel_date=demos.LEAVES, return_date=demos.BACK)
		for lang, name in (("ar", demos.LAYLA[0]), ("en", demos.LAYLA[1])):
			with patch.object(frappe.local, "lang", lang):
				box = self.screens(lang, "count")["request"]["blocks"][0]
				about = travel.before_trip(req, written=demos.written)
			said = [about["title"], *(line["text"].replace("Omar", name) for line in about["lines"])]
			self.assertEqual([box["color"], box["label"], *(row["cells"][0] for row in box["rows"])], [about["color"], *said])
		self.assertEqual(self.lines(self.request({"omar_passport": demos.VISA_FROM}, travel_date=demos.LEAVES, return_date=demos.BACK)), [])
		defaults = {df.fieldname: df.default for df in frappe.get_meta(SETTINGS).fields}
		self.assertEqual((defaults["passport_travel_days"], defaults["passport_alert_days"]), (str(demos.VISA_DAYS), str(demos.PASSPORT_ALERT)))

	def test_the_trip_of_the_guide(self):
		"""What its animation shows, on the desk and on the phone, is what this request says."""
		req = self.request({"sara": demos.SARA_ENDS, "omar": None}, travel_date=demos.LEAVES, return_date=demos.BACK)
		in_arabic = lambda text: text.replace("Sara", demos.SARA[0]).replace("Omar", demos.OMAR[0])  # noqa: E731
		for lang, name in (("ar", in_arabic), ("en", str)):
			with patch.object(frappe.local, "lang", lang):
				screens = self.screens(lang, "phone")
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
