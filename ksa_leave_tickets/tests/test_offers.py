"""The job offer: its fields on both versions of HRMS, what its paper says, and the way from an accepted
offer to the contract of the employee."""

from unittest.mock import patch

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import add_days, add_months, get_first_day, getdate, today

from ksa_leave_tickets import ksa_law
from ksa_leave_tickets.contracts import ALONE, CONTRACT, FAMILY, FIXED, NO_TICKETS, OPEN, plan
from ksa_leave_tickets.contracts import document as contract_document
from ksa_leave_tickets.guide import demos
from ksa_leave_tickets.insurance import AUTOMATIC
from ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_employment_contract import (
	ksa_employment_contract as contract_screen,
)
from ksa_leave_tickets.offers import ACCEPTED, OFFER, VALID_DAYS, api, document, events, fields, setup
from ksa_leave_tickets.printing import is_arabic
from ksa_leave_tickets.tests.test_contract_amounts import (
	ALLOWANCES,
	FIELDS,
	HOUSING,
	drop_fields,
	ensure_allowances,
	rows,
)
from ksa_leave_tickets.tests.test_contract_paper import (
	ENGINEER,
	POLICY,
	WEEKEND,
	PaperCase,
	company_details,
	paragraphs,
	printed,
)
from ksa_leave_tickets.tests.test_contract_paper import fields as names_of
from ksa_leave_tickets.tests.test_insurance import SHARE
from ksa_leave_tickets.tests.test_insurance import configure as set_gosi
from ksa_leave_tickets.tests.utils import COMPANY, DESTINATION, WAGE, ensure_ticket_policy

JOINS = getdate(add_months(get_first_day(today()), 1))
OFFERED_ON = getdate(add_days(JOINS, -20))
PAPER, ARABIC = "KSA Job Offer", "KSA Job Offer Arabic"
SAUDI = {"ksa_nationality": "Saudi Arabia", "ksa_id_number": "1012345672"}
DOT = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="  # a picture of one dot


def ours(name):
	"""On HRMS 15 the app adds the field; HRMS 16 has it."""
	return bool(frappe.get_meta(OFFER).get_field(name).get("is_custom_field"))


def make_offer(submit=False, **values):
	name = values.pop("applicant_name", "Karim Mansour")
	email = f"{frappe.generate_hash(length=10)}@example.com"
	applicant = frappe.get_doc(
		{"doctype": "Job Applicant", "applicant_name": name, "email_id": email, "phone_number": "0500000000", "status": "Open"}
	).insert()
	data = {
		"doctype": OFFER,
		"job_applicant": applicant.name,
		"applicant_name": name,
		"applicant_email": email,
		"offer_date": OFFERED_ON,
		"offer_valid_till": add_days(OFFERED_ON, VALID_DAYS),
		"date_of_joining": JOINS,
		"company": COMPANY,
		"designation": ENGINEER,
		"holiday_list": WEEKEND,
		"probation_period_days": 90,
		"working_hours": 8,
		"calculate_component_amount_from": "Base and Variable",
		"salary_structure": WAGE,
		"base": demos.OFFERED[0],
		"ksa_nationality": "Egypt",
		"ksa_other_name": "كريم منصور",
		"ksa_work_city": "جدة",
		"ksa_contract_type": FIXED,
		"ksa_contract_months": 12,
		"ksa_tickets_for": FAMILY,
		"ksa_ticket_policy": POLICY,
		"ksa_ticket_destination": DESTINATION,
		"ksa_other_benefits": "بدل جوال 200 ريال شهرياً | A mobile allowance of SAR 200 a month",
	}
	doc = frappe.get_doc({**data, **values}).insert()
	if submit:
		doc.submit()
	return doc


def accept(offer):
	"""The candidate says yes, and HR makes the employee with the button of HRMS."""
	from hrms.hr.doctype.job_offer.job_offer import make_employee

	offer.status = ACCEPTED
	offer.submit()
	emp = make_employee(offer.name)
	emp.update({"gender": "Male", "date_of_birth": "1990-01-01", "date_of_joining": offer.date_of_joining, "status": "Active"})
	return emp.insert()


class TestJobOffer(PaperCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		create_custom_fields(FIELDS)
		ensure_allowances()

	@classmethod
	def tearDownClass(cls):
		frappe.db.rollback()
		drop_fields()
		super().tearDownClass()

	# ------------------------------------------------------------------------------ the fields

	def test_every_field_is_there_once(self):
		names = [df.fieldname for df in frappe.get_meta(OFFER).fields]
		self.assertEqual(len(names), len(set(names)))
		wanted = {f["fieldname"] for f in fields.job_offer_fields()}
		self.assertTrue(wanted <= set(names), wanted - set(names))
		self.assertTrue(set(fields.STANDARD_LATER) <= set(names))
		standard = fields.standard_fields()
		self.assertFalse(wanted & standard)
		# what belongs to one subject stays together, in the order it is typed
		for run in (("ksa_nationality", "ksa_id_number", "ksa_other_name"), ("ksa_tickets_for", "ksa_ticket_policy", "ksa_ticket_destination")):
			self.assertEqual(sorted(run, key=names.index), list(run))

	def test_an_upgrade_of_hrms_keeps_what_was_typed(self):
		"""HRMS 16 has these fields itself. The custom one goes away, and its column keeps the values."""
		if not ours("working_hours"):
			self.skipTest("HRMS 16 has the field")
		offer = make_offer(working_hours=7)
		frappe.db.savepoint("upgrade")
		with patch.object(fields, "standard_fields", return_value=fields.standard_fields() | {"working_hours"}):
			fields.drop_standard_ones()
			self.assertNotIn("working_hours", {f["fieldname"] for f in fields.job_offer_fields()})
		self.assertFalse(frappe.db.exists("Custom Field", {"dt": OFFER, "fieldname": "working_hours"}))
		self.assertTrue(frappe.db.exists("Custom Field", {"dt": OFFER, "fieldname": "salary_structure"}))
		self.assertEqual(frappe.db.sql("select working_hours from `tabJob Offer` where name = %s", offer.name)[0][0], 7)
		frappe.db.rollback(save_point="upgrade")
		frappe.clear_cache(doctype=OFFER)

	def test_a_new_offer_starts_filled(self):
		values = api.starting_values(COMPANY)
		self.assertEqual((values["ksa_work_city"], values["working_hours"]), ("الرياض", document.usual_hours()))
		self.assertEqual(getdate(values["offer_valid_till"]), getdate(add_days(today(), VALID_DAYS)))

	def test_what_is_hidden_is_not_kept(self):
		offer = make_offer(ksa_contract_type=OPEN, ksa_tickets_for=NO_TICKETS, ksa_id_number=" 2098765437 ")
		self.assertEqual(
			(offer.ksa_contract_months, offer.ksa_ticket_policy, offer.ksa_ticket_destination, offer.ksa_id_number), (0, None, None, "2098765437")
		)
		self.assertRaisesRegex(frappe.ValidationError, "can't end before its own date", make_offer, offer_valid_till=add_days(OFFERED_ON, -1))
		offer.salary_structure = None
		offer.save()
		self.assertEqual(offer.ksa_salary_amounts, [])

	def test_the_amounts_follow_the_salary_structure(self):
		offer = make_offer(salary_structure=ALLOWANCES, base=8000, ksa_salary_amounts=rows(**{HOUSING: 3000, "unknown": 5}))
		table = {r.amount_field: r.amount for r in offer.ksa_salary_amounts}
		self.assertEqual(table, {"base": 8000, HOUSING: 3000} if ours("base") else {HOUSING: 3000})
		self.assertEqual(document.facts(offer).wage.total, 11000)
		self.assertEqual(offer.currency, "SAR")
		if ours("base"):
			return
		# HRMS 16 has a calculation of its own, and it doesn't know the amounts of the table
		self.assertEqual({r.fixed_components: r.per_cycle for r in offer.ctc_breakup}["_KSA Housing"], 3000)
		self.assertEqual(events.get_compensation_details(offer.as_dict())["gross"], 11000)
		self.assertEqual(offer.gross, 11000)

	# ------------------------------------------------------------------------------- the paper

	def test_the_printed_offer(self):
		basic, housing, transport = demos.OFFERED
		offer = make_offer()
		text = printed(offer, PAPER)
		until = getdate(offer.offer_valid_till).strftime("%d-%m-%Y")
		for part in (
			"عرض عمل", "Job Offer", offer.name, "شركة الاختبار / Paper Test Company", "كريم منصور / Karim Mansour", "مصر / Egypt", "0500000000",
			"في وظيفة (مهندس)", f"the position of ({ENGINEER})", "جدة", JOINS.strftime("%d-%m-%Y"),
			"محدد المدة، سنة واحدة / Fixed-term, one year", "90 يوماً / 90 days", "5 أيام أسبوعياً، 8 ساعات يومياً / 5 days a week, 8 hours a day",
			"الجمعة والسبت / Friday and Saturday",
			f"{basic:,.2f}", f"{housing:,.2f}", f"{transport:,.2f}", f"{sum(demos.OFFERED):,.2f}", "ستة آلاف وسبعمائة وخمسون ريالاً لا غير",
			"تذاكر سفر ذهاباً وإياباً على الدرجة السياحية إلى القاهرة لكم ولأسرتكم (الزوج أو الزوجة، وحتى (2) من الأبناء دون (18) سنة)، سنوياً",
			f"Round-trip air tickets in economy class to {DESTINATION} for you and your family (spouse, and up to (2) children under (18)), annually",
			"بدل جوال 200 ريال شهرياً", "A mobile allowance of SAR 200 a month",
			f"يسري هذا العرض حتى نهاية يوم ({until})", f"This offer is valid until the end of ({until})",
			"المادة (40)", "work visa", "قبول العرض", "منى علي",
		):  # fmt: skip
			self.assertIn(part, text)
		for part in ("None", "§", "Net Wage", "Notice Period"):  # nothing to deduct, and a fixed term ends by itself
			self.assertNotIn(part, text)
		for ar, en in paragraphs(document.ksa_job_offer(frappe.get_doc(OFFER, offer.name))):
			self.assertTrue(is_arabic(ar) and en)
		arabic = printed(offer, ARABIC)
		self.assertIn("6,750.00", arabic)
		self.assertFalse("Job Offer" in arabic or "Saudi Riyals" in arabic)

	def test_the_offer_of_a_saudi(self):
		set_gosi(AUTOMATIC, SHARE, gosi_components=[{"salary_component": c} for c in ("_KSA Basic", "_KSA Housing")])
		company_details()
		text = printed(make_offer(**SAUDI), PAPER)
		for part in ("609.38", "9.75%", "صافي الأجر", "6,140.62", "اشتراك التأمينات محسوب بالنسبة المقررة في تاريخ هذا العرض"):
			self.assertIn(part, text)
		for part in ("المادة (40)", "work visa"):
			self.assertNotIn(part, text)
		new_system = document.facts(make_offer(**SAUDI, ksa_gosi_new_system=1)).wage
		self.assertGreater(new_system.gosi, 609.38)  # their share grows every July

	def test_an_open_ended_offer_names_the_notice(self):
		offer = make_offer(ksa_contract_type=OPEN, ksa_tickets_for=ALONE, **SAUDI)
		text = printed(offer, PAPER)
		for part in (
			"غير محدد المدة / Open-ended",
			f"{ksa_law.NOTICE_BY_EMPLOYEE} يوماً منكم، و{ksa_law.NOTICE_BY_COMPANY} من المنشأة",
			f"{ksa_law.NOTICE_BY_EMPLOYEE} days by you, {ksa_law.NOTICE_BY_COMPANY} by the company",
			f"to {DESTINATION} for you, annually",
		):
			self.assertIn(part, text)
		self.assertNotIn("Article 37", " ".join(document.state(offer)["notes"]))
		foreign = document.state(make_offer(ksa_contract_type=OPEN))["notes"]
		self.assertIn("Article 37", " ".join(foreign))

	def test_the_notes_before_printing(self):
		offer = make_offer(probation_period_days=200, date_of_joining=add_days(OFFERED_ON, -1), working_hours=9)
		notes = " ".join(document.state(offer)["notes"])
		for part in ("Article 53", "before the date of the offer", "Article 98"):
			self.assertIn(part, notes)
		self.assertEqual(document.state(make_offer())["notes"], [])

	def test_what_hr_adds_is_printed_below(self):
		offer = make_offer(terms="<p>يلتزم المرشح بالسرية.</p>", offer_terms=[{"offer_term": self.offer_term(), "value": "راتب إضافي"}])
		text = printed(offer, PAPER)
		self.assertTrue("Additional Terms" in text and "راتب إضافي" in text and "يلتزم المرشح بالسرية." in text)
		self.assertNotIn("Additional Terms", printed(make_offer(terms="<p> </p>"), PAPER))

	def test_the_signature_shows_to_whoever_has_the_link(self):
		"""The email brings a link too, and the candidate has no login to open a private picture with."""
		offer = make_offer()
		picture = frappe.get_doc(
			{
				"doctype": "File", "file_name": f"_ksa {offer.name}.png", "content": DOT, "decode": True, "is_private": 1,
				"attached_to_doctype": OFFER, "attached_to_name": offer.name,
			}
		).insert()
		offer.signature = f"{picture.file_url}?fid={picture.name}"
		self.assertEqual(document.facts(offer).signature, f"data:image/png;base64,{DOT}")
		# the file of another document stays a link, and opening it asks for permission
		picture.db_set("attached_to_name", "another")
		self.assertEqual(document.signature_of(offer), offer.signature)
		offer.signature = None
		self.assertIsNone(document.signature_of(offer))

	def offer_term(self, name="_KSA Bonus"):
		if not frappe.db.exists("Offer Term", name):
			frappe.get_doc({"doctype": "Offer Term", "offer_term": name}).insert()
		return name

	def test_the_box_of_the_offer(self):
		company_details(name_ar=None, signatory_name=None)
		offer = make_offer(ksa_nationality=None, ksa_other_name=None, holiday_list=None)
		state = api.screen(offer.as_dict())["print"]
		missing = names_of(state["missing"])
		for pair in (("KSA Company Details", "name_ar"), ("KSA Company Details", "signatory_name"), (OFFER, "ksa_nationality"), (OFFER, "ksa_other_name")):
			self.assertIn(pair, missing)
		self.assertTrue({name for name, _field in missing} <= {"KSA Company Details", OFFER})  # nobody is an employee yet
		api.fill_in(frappe.as_json(offer.as_dict()), {"KSA Company Details": {"name_ar": "شركة الاختبار", "signatory_name": "منى علي"}, OFFER: {"base": 1}})
		offer.reload()
		self.assertEqual(offer.base, demos.OFFERED[0])  # what belongs to the offer is typed on its own form
		offer.update({"ksa_nationality": "Egypt", "ksa_other_name": "كريم", "holiday_list": WEEKEND})
		offer.save()
		self.assertEqual(document.state(offer)["missing"], [])

	def test_only_hr_reads_an_offer(self):
		offer = make_offer()
		frappe.set_user("Guest")
		for call in (lambda: api.screen(offer.as_dict()), lambda: api.fill_in(offer.as_dict(), {}), lambda: api.starting_values(COMPANY)):
			self.assertRaises(frappe.PermissionError, call)
		self.assertRaises(frappe.PermissionError, document.ksa_job_offer, frappe.get_doc(OFFER, offer.name))
		self.assertRaises(frappe.PermissionError, api.screen, {"doctype": OFFER, "name": offer.name, "__unsaved": 1, "company": COMPANY})

	def test_offers_print_on_our_paper_unless_the_company_has_its_own(self):
		setters = {"doc_type": OFFER, "value": PAPER}
		frappe.db.delete("Property Setter", {"doc_type": OFFER, "property": ("in", ["default_print_format", "default"]), "value": PAPER})
		setup.print_ours()
		self.assertTrue(frappe.db.exists("Property Setter", {**setters, "property": "default_print_format"}))
		setup.print_ours()
		self.assertEqual(frappe.db.count("Property Setter", {**setters, "property": "default_print_format"}), 1)
		frappe.db.set_value("Property Setter", {**setters, "property": "default_print_format"}, "value", "Another")
		setup.print_ours()
		self.assertFalse(frappe.db.exists("Property Setter", {**setters, "property": "default_print_format"}))
		frappe.clear_cache(doctype=OFFER)

	def test_an_offer_that_comes_from_frappe_15_keeps_its_paper(self):
		emailed_in = setup.EMAILED_IN
		if not frappe.get_meta(OFFER).has_field(emailed_in):
			self.skipTest("Only HRMS 16 has the field")
		offer = make_offer()
		written = lambda: frappe.db.get_value(OFFER, offer.name, emailed_in)  # noqa: E731
		self.assertEqual(written(), PAPER)
		frappe.db.set_value(OFFER, offer.name, emailed_in, "Job Offer Classic")
		setup.after_migrate()
		self.assertEqual(written(), "Job Offer Classic")  # chosen on HRMS 16
		with patch.object(setup, "drop_standard_ones", return_value=["working_hours"]):  # the first migrate on it
			setup.after_migrate()
		self.assertEqual(written(), PAPER)
		setup.before_uninstall()  # and without the app, HRMS's own
		self.assertEqual(written(), "Job Offer Classic")
		frappe.clear_cache(doctype=OFFER)

	# ------------------------------------------------------------------------ to the contract

	def test_an_accepted_offer_fills_the_contract(self):
		emp = accept(make_offer(ksa_id_number="2098765437", ksa_leave_category=self.law, notice_number_of_days=0))
		self.assertEqual((emp.ksa_nationality, emp.ksa_id_number, emp.ksa_other_name), ("Egypt", "2098765437", "كريم منصور"))
		offer = document.offer_of(emp)
		values = contract_screen.prefill(emp.name)
		self.assertEqual(values["job_offer"], offer.name)
		for field, value in {
			"contract_type": FIXED, "start_date": JOINS, "end_date": getdate(add_days(add_months(JOINS, 12), -1)), "probation_days": 90,
			"salary_structure": WAGE, "base": demos.OFFERED[0], "leave_category": self.law, "tickets_for": FAMILY, "ticket_policy": POLICY,
			"ticket_destination": DESTINATION, "holiday_list": WEEKEND, "work_city": "جدة", "daily_hours": 8, "other_benefits": offer.ksa_other_benefits,
		}.items():  # fmt: skip
			self.assertEqual(values[field], value, field)
		values.pop("__keep_today")
		contract = frappe.get_doc({"doctype": CONTRACT, "employee": emp.name, **values}).insert()
		self.assertEqual(document.differences(contract), [])
		self.assertNotIn(offer.name, " ".join(plan.build(contract).notes))

		contract.base = demos.OFFERED[0] - 500
		contract.salary_amounts = []
		contract.probation_days = 60
		contract.save()
		self.assertEqual(document.differences(contract), ["Salary", "Probation (Days)"])
		self.assertIn(f"Not as in the accepted offer {offer.name}: Salary, Probation (Days).", " ".join(plan.build(contract).notes))

		seen = api.screen(offer.as_dict())
		self.assertEqual((seen["employee"], seen["contract"]), (emp.name, contract.name))

	def test_an_offer_made_before_the_app_says_only_what_was_offered(self):
		"""A new column brings its default to every row, and nobody offered 12 months or a probation of 90 days"""
		self.assertEqual(setup.columns_to_come(), [])
		offer = make_offer()
		emp = accept(offer)
		new = [f["fieldname"] for f in fields.job_offer_fields() if f.get("default")]
		self.assertTrue({"ksa_contract_type", "ksa_contract_months"} <= set(new))
		setup.nobody_offered(new)
		if not ours("probation_period_days"):  # HRMS 16 fills its own
			frappe.db.set_value(OFFER, offer.name, "probation_period_days", 0)
		offer.reload()
		self.assertFalse(offer.ksa_contract_type or offer.ksa_contract_months)
		text = printed(offer, PAPER)
		for words in ("Fixed-term", "one year", "Open-ended", "Probation"):
			self.assertNotIn(words, text)
		self.assertIn((OFFER, "ksa_contract_type"), names_of(document.state(offer)["missing"]))
		# the contract starts as it does without an offer, and is not compared with what the offer doesn't say
		with patch.object(contract_screen, "offer_of", return_value=None):
			usual = contract_screen.prefill(emp.name)
		values = contract_screen.prefill(emp.name)
		for field in ("contract_type", "probation_days", "end_date"):
			self.assertEqual(values.get(field), usual.get(field), field)
		values.pop("__keep_today")
		contract = frappe.get_doc({"doctype": CONTRACT, "employee": emp.name, **values, "contract_type": OPEN, "end_date": None, "probation_days": 60}).insert()
		self.assertEqual(document.differences(contract), [])

	def test_only_an_accepted_offer_counts(self):
		offer = make_offer(submit=True)
		emp = accept(make_offer())
		self.assertTrue(document.offer_of(emp))
		emp.update({"job_applicant": offer.job_applicant, "job_offer": offer.name})
		self.assertIsNone(document.offer_of(emp))  # submitted, and nobody accepted it
		self.assertIsNone(document.offer_of(frappe._dict()))

	def test_what_was_decided_on_the_employee_stays(self):
		emp = accept(make_offer(ksa_leave_category=self.law))
		emp.contract_end_date = add_days(JOINS, 180)
		emp.ksa_ticket_policy = ensure_ticket_policy("_KSA Other Tickets").name
		emp.save()
		values = contract_screen.prefill(emp.name)
		self.assertEqual((getdate(values["end_date"]), values["ticket_policy"]), (getdate(emp.contract_end_date), "_KSA Other Tickets"))

	def test_the_offer_and_the_contract_name_the_same_wage(self):
		"""One calculation for both, so nobody signs a contract with another net than the offer."""
		set_gosi(AUTOMATIC, SHARE, gosi_components=[{"salary_component": c} for c in ("_KSA Basic", "_KSA Housing")])
		company_details()
		offer = make_offer(**SAUDI)
		offered = document.facts(offer).wage
		self.assertTrue(offered.gosi)
		emp = accept(offer)
		values = contract_screen.prefill(emp.name)
		values.pop("__keep_today")
		signed = contract_document.facts(frappe.get_doc({"doctype": CONTRACT, "employee": emp.name, **values}).insert()).wage
		for part in ("basic", "housing", "transport", "total", "gosi", "rate", "net", "total_words", "net_words"):
			self.assertEqual(offered[part], signed[part], part)
