"""The printed contract: what stands on the paper in both languages, what is still missing on it and
where the box writes it, and what may change after both have signed."""

import html
import re
from unittest.mock import patch

import frappe
from frappe import _
from frappe.utils import add_days, add_months, getdate, set_request

from ksa_leave_tickets import ksa_law, printing
from ksa_leave_tickets.contracts import CONTRACT, company, daily, document, last_day_to_refuse, term_on, terms
from ksa_leave_tickets.contracts.plan import day
from ksa_leave_tickets.insurance import AUTOMATIC
from ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_employment_contract import (
	ksa_employment_contract as screen,
)
from ksa_leave_tickets.ksa_leave_tickets.report.ksa_employment_contracts.ksa_employment_contracts import (
	execute,
)
from ksa_leave_tickets.language import speaking
from ksa_leave_tickets.printing import both, country, in_words, is_arabic, length, shown
from ksa_leave_tickets.tests.test_contracts import FAMILY, MONTH, TODAY, ensure_category, make_contract, renew
from ksa_leave_tickets.tests.test_insurance import SHARE
from ksa_leave_tickets.tests.test_insurance import configure as set_gosi
from ksa_leave_tickets.tests.utils import (
	COMPANY,
	DESTINATION,
	WAGE,
	BaseTestCase,
	ensure_basics,
	ensure_ticket_policy,
	ensure_wage_structure,
	make_employee,
)

SETTINGS = "KSA HR Settings"
POLICY = "_KSA Paper Tickets"
ENGINEER = "_KSA Engineer"
WEEKEND = "_KSA Fridays and Saturdays"
PAPER, ARABIC = "KSA Employment Contract", "KSA Employment Contract Arabic"
# what the establishment writes once
DETAILS = {
	"name_ar": "شركة الاختبار",
	"name_en": "Paper Test Company",
	"establishment_type": "Limited Liability Company",
	"unified_number": "7001234567",
	"hrsd_number": "1-234567",
	"city": "الرياض",
	"national_address": "RRRD2929",
	"phone": "0110000000",
	"email": "hr@example.com",
	"signatory_name": "منى علي",
	"signatory_id": "1012345672",
	"signatory_capacity": "المدير العام",
}
PERSON = {
	"ksa_other_name": "كريم منصور",
	"ksa_nationality": "Egypt",
	"ksa_id_number": "2098765437",
	"passport_number": "A1234567",
	"marital_status": "Married",
	"ksa_national_address": "RRRD1234",
	"cell_number": "0500000000",
	"personal_email": "karim@example.com",
	"designation": ENGINEER,
	"bank_name": "بنك الاختبار",
	"iban": "SA0380000000608010167519",
}


def ensure_paper_records():
	"""The job title and the city of the ticket have their other name, and the week has two days off."""
	if not frappe.db.exists("Designation", ENGINEER):
		frappe.get_doc({"doctype": "Designation", "designation_name": ENGINEER}).insert()
	frappe.db.set_value("Designation", ENGINEER, "ksa_other_name", "مهندس")
	frappe.clear_document_cache("Designation", ENGINEER)
	if not frappe.db.exists("Holiday List", WEEKEND):
		frappe.get_doc(
			{
				"doctype": "Holiday List",
				"holiday_list_name": WEEKEND,
				"from_date": "2024-01-01",
				"to_date": "2030-12-31",
				"holidays": [
					{"holiday_date": "2027-01-01", "description": "Friday", "weekly_off": 1},
					{"holiday_date": "2027-01-02", "description": "Saturday", "weekly_off": 1},
				],
			}
		).insert()
	ensure_ticket_policy(POLICY)
	frappe.db.set_value("KSA Ticket Destination", DESTINATION, "other_name", "القاهرة")
	frappe.clear_document_cache("KSA Ticket Destination", DESTINATION)


def company_details(**values):
	"""The row of the test company in the settings, and no other."""
	settings = frappe.get_doc(SETTINGS)
	settings.set("contract_companies", [{"company": COMPANY, **{**DETAILS, **values}}])
	settings.save()


def printed(doc, name=PAPER):
	"""The paper as its reader sees it: no styles, and what is bold or a number stays inside its line."""
	# not ``doc=doc``: Frappe saves no document it has printed. A letter head stands in place of the company's name
	page = frappe.get_print(doc.doctype, doc.name, name, no_letterhead=1)
	page = page[page.index('<div class="ksa-paper') :]
	text = re.sub(r"<(style|script)\b.*?</\1>", " ", page, flags=re.S)
	text = re.sub(r"</?(?:b|span)\b[^>]*>", "", text)
	return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text)).split())


def paragraphs(paper):
	"""Every text of the paper, Arabic and English."""
	for s in paper.sections:
		yield from ((s.ar, s.en), *((r.ar, r.en) for r in s.rows), *((x.ar, x.en) for x in s.lines))
		yield from ((x.ar, x.en) for line in s.lines if line.table for x in line.parts)


def fields(rows):
	return {(r["group"], r["field"]) for r in rows}


class PaperCase(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		ensure_basics()
		ensure_wage_structure()
		cls.law = ensure_category("_KSA By Law", 21, 30)

	def setUp(self):
		frappe.set_user("Administrator")
		ensure_paper_records()
		company_details()
		right = patch.object(printing, "right_wkhtmltopdf", return_value=True)  # whatever this server has
		right.start()
		self.addCleanup(right.stop)

	def tearDown(self):
		frappe.set_user("Administrator")


class TestContractPaper(PaperCase):
	def full(self, submit=False, person=None, **values):
		emp = make_employee("2024-01-01", **{**PERSON, **(person or {})})
		data = {
			"salary_structure": WAGE,
			"base": 5000,
			"leave_category": self.law,
			"holiday_list": WEEKEND,
			"daily_hours": 8,
			"work_city": "جدة",
			"probation_days": 90,
			"tickets_for": "Employee and Family",
			"ticket_policy": POLICY,
			"ticket_destination": DESTINATION,
			"family": [dict(r) for r in FAMILY],
			"other_benefits": "بدل جوال 200 ريال شهرياً | A mobile allowance of SAR 200 a month",
			"extra_terms": [{"title": "السرية", "title_en": "Confidentiality", "text": "يحافظ على السر.", "text_en": "Keeps the secret."}],
		}
		return make_contract(emp.name, submit=submit, start_date=MONTH, **{**data, **values})

	# ------------------------------------------------------------------------------- the paper

	def test_everything_is_on_the_paper_in_both_languages(self):
		doc = self.full()
		text = printed(doc)
		end = getdate(doc.end_date).strftime("%d-%m-%Y")
		for part in (
			"عقد عمل محدد المدة", "Fixed-term Employment Contract", doc.name,
			"شركة الاختبار / Paper Test Company", "شركة ذات مسؤولية محدودة / Limited Liability Company", "7001234567", "منى علي",
			f"كريم منصور / {doc.employee_name}", "مصر / Egypt", "هوية مقيم / Resident ID (Iqama)", "2098765437", "A1234567",
			"متزوج / Married", f"مهندس / {ENGINEER}", "جدة",
			f"لمدة سنة واحدة تبدأ من تاريخ مباشرة العمل الوارد في البند رقم (1) وتنتهي بنهاية مدته بتاريخ ({end})",
			f"for a period of one year, starting from the commencement date mentioned in Clause No. (1) and ending on ({end})",
			"محددة بـ (90) يوماً", "of (90) days",
			"(5) أيام في الأسبوع", "(8) ساعات", "(2) (الجمعة والسبت)", "(5) days per week", "(2) rest days per week (Friday and Saturday)",
			"ومدتها (21) يوماً تقويمياً، تزاد إلى (30) إذا أمضى (5) سنوات",
			"5,000.00", "1,250.00", "500.00", "6,750.00",
			"ستة آلاف وسبعمائة وخمسون ريالاً لا غير", "Six thousand seven hundred and fifty Saudi Riyals only",
			"تذاكر سفر ذهاباً وإياباً على الدرجة السياحية إلى القاهرة للطرف الثاني و(2) من أفراد أسرته: Sara، Omar",
			f"Round-trip air tickets in economy class to {DESTINATION} for the Second Party and (2) family members: Sara, Omar",
			"بدل جوال 200 ريال شهرياً", "A mobile allowance of SAR 200 a month",
			"السرية: يحافظ على السر.", "Confidentiality: Keeps the secret.",
			"بنك الاختبار", "SA0380000000608010167519",
			"مسودة للمراجعة، وليست للتوقيع",
		):  # fmt: skip
			self.assertIn(part, text)
		self.assertNotIn("None", text)
		self.assertNotIn("§", text)

	def test_the_clauses_are_those_of_the_unified_form(self):
		paper = document.ksa_contract(self.full())
		self.assertEqual([s.no for s in paper.sections], list(range(1, 17)))
		self.assertEqual(
			[s.en for s in paper.sections[:10]],
			[
				"Contract Information", "First Party's Information", "Second Party's Information", "Profession & Work's Location",
				"Contract Period", "Probationary Period", "Work Hours & Weekly Rest", "Annual Leaves", "Wage & Benefits",
				"Second Party's Bank Account Information",
			],  # fmt: skip
		)
		for ar, en in paragraphs(paper):
			self.assertTrue(ar and en)
			self.assertFalse("§" in ar or "§" in en, en)
			self.assertTrue(is_arabic(ar) and not is_arabic(re.sub(r"<b[^>]*>.*?</b>", "", en)), en)

	def test_an_arabic_paper_has_no_english(self):
		text = printed(self.full(), ARABIC)
		self.assertIn("عقد عمل محدد المدة", text)
		self.assertIn("6,750.00", text)
		for english in ("Employment Contract", "First Party", "Saudi Riyals", "Keeps the secret", "Draft for review"):
			self.assertNotIn(english, text)

	def test_the_paper_is_the_same_on_every_desk(self):
		doc = self.full()
		papers = []
		for language in ("en", "ar"):
			with speaking(language):
				papers.append(printed(doc))
		self.assertEqual(*papers)

	def test_a_paper_leaves_the_countries_of_the_desk_alone(self):
		"""Frappe 15 keeps one list of texts in a language for everybody, with the names of the countries in
		the language of who asked first: after a paper from an English desk, the Arabic one said Egypt."""
		frappe.translate.clear_cache()
		with speaking("en"):
			self.assertEqual(country("Egypt"), ("مصر", "Egypt"))
			both("Basic")
		with speaking("ar"):
			self.assertEqual(_("Egypt"), "مصر")

	def test_what_is_typed_can_not_draw_on_the_paper(self):
		bad = "<script>alert(1)</script>"
		doc = self.full(work_city=bad, other_benefits=bad, extra_terms=[{"title": bad, "text": bad}], person={"ksa_other_name": f"كريم {bad}"})
		page = frappe.get_print(CONTRACT, doc.name, PAPER, doc=doc)
		self.assertNotIn("<script>alert(1)", page)
		self.assertEqual(shown("<b>"), '<span dir="ltr" class="whole">&lt;b&gt;</span>')

	def test_the_words_of_the_amounts(self):
		for amount, arabic, english in (
			(3000, "ثلاثة آلاف ريال لا غير", "Three thousand Saudi Riyals only"),
			(6140.62, "ستة آلاف ومائة وأربعون ريالاً واثنتان وستون هللة لا غير", "Six thousand one hundred and forty Saudi Riyals and sixty-two Halalas only"),
			(12000, "اثنا عشر ألف ريال لا غير", "Twelve thousand Saudi Riyals only"),
			(101000, "مائة وواحد ألف ريال لا غير", "One hundred and one thousand Saudi Riyals only"),
			(105000, "مائة وخمسة آلاف ريال لا غير", "One hundred and five thousand Saudi Riyals only"),
			(105500, "مائة وخمسة آلاف وخمسمائة ريال لا غير", "One hundred and five thousand five hundred Saudi Riyals only"),
			(111000, "مائة وأحد عشر ألف ريال لا غير", "One hundred and eleven thousand Saudi Riyals only"),
		):
			self.assertEqual(in_words(amount), (arabic, english))
		self.assertEqual(length("2027-01-01", "2027-12-31"), ("سنة واحدة", "one year"))
		self.assertEqual(length("2027-01-15", "2029-01-14"), ("سنتين", "(2) years"))
		self.assertEqual(length("2027-01-01", "2027-06-30"), ("(6) أشهر", "(6) months"))
		self.assertEqual(length("2027-01-01", "2027-01-20"), ("(20) يوماً", "(20) days"))

	# ------------------------------------------------------------------- Saudi, and not Saudi

	def test_a_saudi_pays_a_share_of_the_insurance(self):
		set_gosi(AUTOMATIC, SHARE, gosi_components=[{"salary_component": c} for c in ("_KSA Basic", "_KSA Housing")])
		company_details()
		saudi = {"ksa_nationality": "Saudi Arabia", "ksa_id_number": "1012345672", "gender": "Female", "marital_status": "Single"}
		if not frappe.db.exists("Gender", "Female"):
			frappe.get_doc({"doctype": "Gender", "gender": "Female"}).insert()
		text = printed(self.full(person=saudi))
		for part in ("609.38", "يحسم بنسبة 9.75%", "Deducted at a rate of 9.75%", "6,140.62", "هوية وطنية / National ID", "أنثى / Female", "عزباء / Single"):
			self.assertIn(part, text)
		foreign = ("رسوم استقدام الطرف الثاني", "return ticket for the Second Party to their home country", "رقم الجواز")  # Article 40
		for part in foreign:
			self.assertNotIn(part, text)
		text = printed(self.full())
		for part in foreign:
			self.assertIn(part, text)
		self.assertNotIn("609.38", text)

	def test_a_saudi_without_the_deduction_is_told_of(self):
		set_gosi()
		saudi = {"ksa_nationality": "Saudi Arabia", "ksa_id_number": "1012345672"}
		notes = " ".join(document.state(self.full(person=saudi))["notes"])
		self.assertIn("social insurance (GOSI)", notes)
		self.assertNotIn("social insurance (GOSI)", " ".join(document.state(self.full())["notes"]))

	def test_a_server_that_cuts_the_pdf_is_told_of(self):
		doc = self.full()
		for program, right, told in (("wkhtmltopdf", False, True), ("wkhtmltopdf", True, False), ("chrome", False, False)):
			with (
				patch.object(printing, "pdf_program", return_value=program),
				patch.object(printing, "right_wkhtmltopdf", return_value=right),
			):
				self.assertEqual("with patched qt" in " ".join(document.state(doc)["notes"]), told, (program, right))
		self.assertIn(printing.pdf_program(CONTRACT), ("wkhtmltopdf", "chrome", "PlutoPrint"))

	def test_every_page_from_the_browser_has_its_line(self):
		"""The Print button prints from the browser, where Frappe gives no page numbers"""
		doc = self.full(submit=True)
		self.assertFalse(getattr(frappe.local, "request", None))
		self.addCleanup(delattr, frappe.local, "request")
		for path, there in (("/printview", True), ("/api/method/frappe.utils.print_format.download_pdf", False)):
			set_request(method="GET", path=path)
			with patch.object(frappe.db, "commit"):  # Frappe keeps its log of the page, and the data of the tests with it
				paper = frappe.get_print(CONTRACT, doc.name, "KSA Employment Contract", no_letterhead=1)
			for part in (f'content:"عقد رقم {doc.name}"', 'content:"صفحة " counter(page) " من " counter(pages) ""', 'content:"توقيع الطرف الأول'):
				self.assertEqual(part in paper, there, (path, part))
			# the line at the end has no numbers in a browser: Frappe shows this class in a PDF only
			self.assertIn('<span class="visible-pdf">صفحة', paper)
		self.assertEqual(printing.css_text('A"}</style>\\'), '"A\\22 }\\3c /style\\3e \\5c "')

	# ------------------------------------------------------------ which contract it is

	def test_a_renewal_and_a_change_say_so(self):
		first = self.full(submit=True)
		change = renew(first.employee, "Change of Terms", submit=False, effective_from=add_days(MONTH, 31), base=6000)
		text = printed(change)
		self.assertIn("ملحق تعديل عقد عمل", text)
		self.assertIn(f"اتفق الطرفان على تعديل العقد رقم ({first.name})", text)
		self.assertIn("8,100.00", text)  # 6,000 + 1,500 + 600
		again = renew(first.employee, submit=False)
		text = printed(again)
		self.assertIn(f"هذا العقد تجديد للعقد رقم ({first.name})", text)
		self.assertIn(f"This contract renews contract No. ({first.name}). The first contract between the Parties started on", text)

	def test_an_open_ended_contract_has_a_notice_and_no_end(self):
		text = printed(self.full(contract_type="Open-Ended", end_date=None))
		self.assertIn("يسري هذا العقد لمدة غير محددة", text)
		self.assertIn("Open-ended Employment Contract", text)
		self.assertIn(f"({ksa_law.NOTICE_BY_COMPANY})", text)
		self.assertNotIn("تاريخ نهاية العقد", text)

	def test_an_empty_part_is_printed_as_the_employee_has_it(self):
		first = self.full(submit=True)
		change = renew(
			first.employee, "Change of Terms", submit=False, effective_from=add_days(MONTH, 31),
			salary_structure=None, leave_category=None, tickets_for=None, holiday_list=None,
		)  # fmt: skip
		self.assertFalse(change.salary_structure or change.leave_category or change.tickets_for)
		text = printed(change)
		for part in ("6,750.00", "ومدتها (21) يوماً", "إلى القاهرة", "(2) (الجمعة والسبت)"):
			self.assertIn(part, text)

	def test_a_contract_without_a_salary_leaves_room_for_it(self):
		doc = make_contract(make_employee("2024-01-01").name, submit=False)
		wage = next(x for s in document.ksa_contract(doc).sections for x in s.lines if x.table == "wage")
		self.assertEqual([(x.en, x.amount) for x in wage.parts], [(name, None) for name in ("Basic Wage", "Housing Allowance", "Transportation Allowance", "Total Wage")])
		self.assertIn((CONTRACT, "salary_structure"), fields(document.state(doc)["missing"]))
		text = printed(doc)
		self.assertNotIn("None", text)
		self.assertIn("إجمالي الأجر ....................", text.replace("4.1.1.9 ", ""))

	# ------------------------------------------------------------------------- the box

	def test_the_box_finds_what_is_missing_and_writes_it_in_its_place(self):
		company_details(unified_number=None, name_ar=None)
		frappe.db.set_value("Designation", ENGINEER, "ksa_other_name", None)
		frappe.db.set_value("KSA Ticket Destination", DESTINATION, "other_name", None)
		frappe.clear_document_cache("Designation", ENGINEER)
		frappe.clear_document_cache("KSA Ticket Destination", DESTINATION)
		doc = self.full(person={"passport_number": None, "ksa_other_name": None, "iban": None})
		state = screen.print_state(doc.as_dict())
		self.assertEqual(
			fields(state["missing"]),
			{
				("KSA Company Details", "name_ar"), ("KSA Company Details", "unified_number"), ("Employee", "ksa_other_name"),
				("Employee", "passport_number"), ("Employee", "iban"), ("Designation", "ksa_other_name"),
			},  # fmt: skip
		)
		self.assertEqual(fields(state["wishes"]), {("KSA Ticket Destination", "other_name")})
		self.assertEqual(state["can_fill"], {name: True for name in ("Employee", "Designation", "KSA Ticket Destination", "KSA Company Details")})
		screen.fill_in(
			frappe.as_json(doc.as_dict()),
			frappe.as_json(
				{
					"KSA Company Details": {"name_ar": "شركة الاختبار", "unified_number": "7001234567", "company": "Another"},
					"Employee": {"ksa_other_name": "كريم", "passport_number": "B7654321", "iban": "SA0380000000608010167519", "status": "Left", "ctc": 1},
					"Designation": {"ksa_other_name": "مهندس", "description": "changed"},
					"KSA Ticket Destination": {"other_name": "القاهرة"},
				}
			),
		)
		state = screen.print_state(doc.as_dict())
		self.assertEqual((state["missing"], state["wishes"]), ([], []))
		emp = frappe.get_doc("Employee", doc.employee)
		self.assertEqual((emp.passport_number, emp.salary_mode, emp.status, emp.ctc), ("B7654321", "Bank", "Active", 0))  # only what the box asks for
		self.assertEqual(company.company_of(COMPANY).names, ("شركة الاختبار", "Paper Test Company"))
		self.assertNotEqual(frappe.db.get_value("Designation", ENGINEER, "description"), "changed")
		self.assertIn("B7654321", printed(doc))

	def test_only_an_hr_manager_writes_the_company(self):
		user = "_ksa_paper_user@example.com"
		if not frappe.db.exists("User", user):
			frappe.get_doc({"doctype": "User", "email": user, "first_name": "Prints", "send_welcome_email": 0, "roles": [{"role": "HR User"}]}).insert()
		doc = self.full()
		frappe.set_user(user)
		frappe.clear_messages()
		values = screen.print_state(doc.as_dict())["can_fill"]
		self.assertEqual((values["KSA Company Details"], values["Employee"]), (False, True))
		self.assertEqual(frappe.get_message_log(), [])  # nobody is told of a screen they didn't open
		self.assertRaises(frappe.PermissionError, screen.fill_in, doc.as_dict(), {"KSA Company Details": {"city": "مكة"}})
		self.assertIn("6,750.00", printed(doc))  # and prints
		frappe.set_user("Guest")
		self.assertRaises(frappe.PermissionError, screen.print_state, doc.as_dict())
		self.assertRaises(frappe.PermissionError, document.ksa_contract, frappe.get_doc(CONTRACT, doc.name))

	def test_the_company_is_listed_once_and_tidy(self):
		company_details(national_address=" rrrd 2929 ", unified_number="700 123 4567")
		row = company.company_of(COMPANY)
		self.assertEqual((row.national_address, row.unified_number), ("RRRD2929", "7001234567"))
		settings = frappe.get_doc(SETTINGS)
		settings.append("contract_companies", {"company": COMPANY})
		self.assertRaisesRegex(frappe.ValidationError, "more than once", settings.save)
		frappe.clear_messages()
		company_details(national_address="12345", unified_number="1234567890")  # reminders, not errors
		told = " ".join(str(m) for m in frappe.get_message_log())
		self.assertTrue("RRRD2929" in told and "starts with 7" in told)

	# ------------------------------------------------------------------------ the terms

	def test_the_usual_terms(self):
		usual = terms.usual()
		self.assertEqual((len(usual), sum(t["for_new"] for t in usual)), (5, 3))
		for t in usual:
			self.assertTrue(is_arabic(t["title"]) and is_arabic(t["text"]) and not is_arabic(t["title_en"] + t["text_en"]))
			if "البند رقم (4)" in t["text"]:  # the city of the work is there on the paper
				self.assertIn("Clause No. (4)", t["text_en"])
		self.assertEqual(document.ksa_contract(self.full()).sections[3].en, "Profession & Work's Location")

		settings = frappe.get_doc(SETTINGS)
		settings.set("contract_terms", [dict(t) for t in usual])
		settings.save()
		emp = make_employee("2024-01-01").name
		self.assertEqual([t["title"] for t in screen.prefill(emp)["extra_terms"]], [t["title"] for t in usual if t["for_new"]])
		self.assertEqual(len(screen.terms_to_add()), 5)
		make_contract(emp, extra_terms=[dict(title="خاص", text="بند خاص بهذا الموظف.")])
		self.assertEqual([t["title"] for t in screen.prefill(emp)["extra_terms"]], ["خاص"])  # a renewal keeps its own

	def test_nothing_on_the_signed_paper_changes(self):
		doc = self.full(submit=True)
		doc.work_city = "مكة"
		doc.save()  # nobody signed it yet
		doc.signed_copy = "/private/files/signed.pdf"
		doc.save()
		for change in ({"work_city": "جدة"}, {"extra_terms": []}, {"other_benefits": "سيارة"}):
			doc.reload()
			doc.update(change)
			self.assertRaisesRegex(frappe.ValidationError, "signed copy is attached", doc.save)
		doc.reload()
		doc.contract_number = "Q-1"  # comes from Qiwa after the signing
		doc.save()
		doc.signed_copy = None
		doc.save()
		doc.extra_terms = []
		doc.save()
		self.assertEqual(frappe.get_doc(CONTRACT, doc.name).extra_terms, [])

	# ----------------------------------------------------------- a contract that renews by itself

	def test_the_terms_of_a_contract_that_renews_by_itself(self):
		self.assertEqual(last_day_to_refuse("2027-12-31", 60), getdate("2027-11-01"))
		self.assertEqual(term_on("2025-01-01", "2025-12-31", "2027-03-05"), (getdate("2027-01-01"), getdate("2027-12-31")))
		self.assertEqual(term_on("2025-01-01", "2025-12-31", "2025-12-31"), (getdate("2025-01-01"), getdate("2025-12-31")))
		doc = self.full(renews=1, renewal_notice_days=0)
		self.assertEqual(doc.renewal_notice_days, ksa_law.NOTICE_BY_COMPANY)
		self.assertIn(f"ويتجدد تلقائياً لمدة مماثلة، ما لم يخطر أحد الطرفين الطرف الآخر بعدم رغبته بالتجديد وذلك قبل ({ksa_law.NOTICE_BY_COMPANY}) يوماً", printed(doc))
		doc.renewal_notice_days = 400
		self.assertRaisesRegex(frappe.ValidationError, "longer than the contract itself", doc.save)
		doc.reload()
		doc.update({"contract_type": "Open-Ended"})
		doc.save()
		self.assertEqual((doc.renews, doc.renewal_notice_days), (0, 0))
		self.assertRaisesRegex(frappe.ValidationError, "between 0 and 24", self.full, daily_hours=25)

	def test_a_contract_that_renews_by_itself_goes_on(self):
		start = getdate(add_months(MONTH, -13))
		doc, plain = (make_contract(make_employee("2024-01-01").name, start_date=start, renews=renews) for renews in (1, 0))
		self.assertEqual((daily.refresh(doc.name), daily.refresh(plain.name)), ("Active", "Ended"))
		listed = lambda show: {r.name: r for r in execute({"show": show, "company": COMPANY})[1]}  # noqa: E731
		running, ended = listed("All Running"), listed("Ended, Not Renewed")
		self.assertTrue(doc.name in running and doc.name not in ended)
		self.assertTrue(plain.name in ended and plain.name not in running)
		self.assertEqual(running[doc.name].refuse_by, last_day_to_refuse(doc.end_date, ksa_law.NOTICE_BY_COMPANY))

	def test_the_alerts_of_a_contract_that_renews_by_itself(self):
		"""Once while there is still time to refuse, and once when the new term has begun."""
		user = "_ksa_paper_manager@example.com"
		if not frappe.db.exists("User", user):
			frappe.get_doc({"doctype": "User", "email": user, "first_name": "Manages", "send_welcome_email": 0, "language": "en", "roles": [{"role": "HR Manager"}]}).insert()
		frappe.db.set_single_value(SETTINGS, {"contract_alert_days": 60, "probation_alert_days": 0, "contract_alert_email": 0})
		told = lambda doc: frappe.get_all("Notification Log", {"document_type": CONTRACT, "document_name": doc.name, "for_user": user}, pluck="subject", order_by="creation")  # noqa: E731
		start = getdate(add_months(MONTH, -11))
		soon = make_contract(make_employee("2024-01-01").name, start_date=start, end_date=add_days(TODAY, 80), renews=1, renewal_notice_days=60)
		later = make_contract(make_employee("2024-01-01").name, start_date=start, end_date=add_days(TODAY, 100), renews=1, renewal_notice_days=60)
		begun = make_contract(make_employee("2024-01-01").name, start_date=add_months(MONTH, -13), renews=1)
		with patch.object(daily, "ONE_BY_ONE", 100):
			daily.send_alerts()
			daily.send_alerts()
		self.assertEqual(len(told(soon)), 1)
		self.assertIn(day(last_day_to_refuse(soon.end_date, 60)), told(soon)[0])
		self.assertEqual(told(later), [])
		self.assertEqual(len(told(begun)), 1)
		self.assertIn("renewed by itself", told(begun)[0])
