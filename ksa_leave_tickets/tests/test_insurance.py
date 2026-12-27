from unittest.mock import patch

import frappe
from frappe.utils import getdate

from ksa_leave_tickets.insurance import calc, employee, entry, monthly
from ksa_leave_tickets.insurance.setup import rate_rows
from ksa_leave_tickets.ksa_mobile_app.api import payroll
from ksa_leave_tickets.tests.utils import (
	BASIC,
	COMPANY,
	STRUCTURE,
	BaseTestCase,
	as_in_production,
	assign_salary,
	ensure_basics,
	ensure_component,
	ensure_structure,
	make_employee,
)

SETTINGS = "KSA HR Settings"
SHARE = "_KSA GOSI Share"
MONTH = "2026-11-01"


def configure(deduct="Already in My Salary Structure", component=SHARE, **values):
	ensure_component(SHARE, "_KGS", type="Deduction", depends_on_payment_days=0)
	doc = frappe.get_doc(SETTINGS)
	doc.set("gosi_components", [{"salary_component": BASIC}])
	doc.set("gosi_rates", rate_rows())
	doc.update({"gosi_deduct": deduct, "gosi_component": component, "gosi_partial_months": "GOSI Rule: Joining Month in Full, Leaving Month Free"} | values)
	doc.flags.ignore_permissions = True
	doc.save()
	frappe.clear_document_cache(SETTINGS, SETTINGS)
	return doc


def slip_for(name, start="2026-11-01", end="2026-11-30"):
	doc = frappe.get_doc(
		{
			"doctype": "Salary Slip",
			"employee": name,
			"company": COMPANY,
			"salary_structure": STRUCTURE,
			"start_date": start,
			"end_date": end,
			"posting_date": end,
			"payroll_frequency": "Monthly",
			"currency": "SAR",
			"exchange_rate": 1,
		}
	)
	return doc.insert()


def share_of(doc):
	return [r.amount for r in doc.deductions if r.salary_component == SHARE]


class TestInsurance(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()
		ensure_structure()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_gosi_test")
		self.settings = configure()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="ksa_gosi_test")
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def person(self, group="Saudi", base=10000, joining="2024-01-01", **values):
		doc = make_employee(joining, ksa_nationality_group=group, **values)
		if base:
			assign_salary(doc.name, base)
		return doc.name

	def row(self, name, month=MONTH):
		return monthly.month_rows(month, COMPANY, employee=name)[0]

	# --------------------------------------------------------------------------- the calculation

	def test_the_rates_of_each_group(self):
		saudi, resident = self.row(self.person()), self.row(self.person("Non-Saudi"))
		self.assertEqual((saudi.employee_share, saudi.employer_share, saudi.total), (975, 1175, 2150))
		self.assertEqual((resident.employee_share, resident.employer_share), (0, 200))

	def test_the_new_system_grows_every_july(self):
		name = self.person(ksa_gosi_new_system=1)
		self.assertEqual(self.row(name, "2026-06-01").employee_rate, 10.25)
		self.assertEqual(self.row(name, "2026-07-01").employee_rate, 10.75)
		self.assertEqual(self.row(name).employer_rate, 12.75)

	def test_the_wage_has_a_floor_and_a_ceiling(self):
		self.assertEqual(self.row(self.person(base=60000)).wage, 45000)
		self.assertEqual(self.row(self.person(base=1000)).wage, 1500)

	def test_the_registered_wage_wins(self):
		row = self.row(self.person(base=10000, ksa_gosi_wage=8000))
		self.assertEqual((row.wage, row.employee_share), (8000, 780))

	def test_own_rates_and_nobody_insured(self):
		gulf = self.row(self.person("GCC Citizen", ksa_gosi_exception=1, ksa_gosi_employee_rate=5, ksa_gosi_employer_rate=9))
		self.assertEqual((gulf.employee_share, gulf.employer_share), (500, 900))
		none = self.row(self.person("Saudi", base=0, ksa_gosi_exception=1))
		self.assertEqual((none.total, none.problem), (0, ""))

	def test_what_is_missing_is_said_and_never_guessed(self):
		no_group = self.row(self.person(group=""))
		no_rate = self.row(self.person("GCC Citizen"))
		no_wage = self.row(self.person(base=0))
		for row in (no_group, no_rate, no_wage):
			self.assertEqual((row.total, row.blocked), (0, 1))
			self.assertTrue(row.problem)

	def test_months_of_joining_and_leaving(self):
		joined = frappe._dict(date_of_joining="2026-11-20")
		left = frappe._dict(date_of_joining="2024-01-01", relieving_date="2026-11-15")
		last_day = frappe._dict(date_of_joining="2024-01-01", relieving_date="2026-11-30")
		self.assertEqual([calc.month_part(x, MONTH) for x in (joined, left, last_day)], [1, 0, 1])
		self.assertEqual(calc.month_part(left, MONTH, "By Days"), 0.5)
		self.assertEqual(calc.month_part(left, "2026-12-01"), 0)

	def test_the_group_from_the_id_number(self):
		self.assertEqual([employee.group_from_id(x) for x in ("1012345678", "2012345678", "3012345678", "10123")], ["Saudi", "Non-Saudi", "", ""])
		doc = make_employee(ksa_id_number=" 2012345678 ")
		self.assertEqual((doc.ksa_id_number, doc.ksa_nationality_group), ("2012345678", "Non-Saudi"))
		chosen = make_employee(ksa_id_number="2012345679", ksa_nationality_group="GCC Citizen")
		self.assertEqual(chosen.ksa_nationality_group, "GCC Citizen")

	def test_a_wrong_or_repeated_id_number_is_said_and_still_saved(self):
		notes = employee.number_notes
		self.assertEqual([notes("2098765437", "Non-Saudi"), notes("1012345672", "Saudi"), notes("9876", "GCC Citizen")], [[], [], []])
		self.assertIn("last digit", notes("2098765473", "Non-Saudi")[0])  # two digits swapped
		for number, group in (("1012345672", "Non-Saudi"), ("20987", ""), ("3098765437", "Saudi")):
			self.assertIn("10 digits", notes(number, group)[0])
		first = make_employee(ksa_id_number="2098765437")
		self.assertEqual(notes("2098765437", "Non-Saudi", first.name), [])  # not a repeat of itself
		frappe.clear_messages()
		make_employee(ksa_id_number="2098765437")
		self.assertIn(first.name, str(frappe.get_message_log()))
		frappe.db.set_value("Employee", {"ksa_id_number": "2098765437"}, "status", "Left")
		frappe.db.set_value("Employee", first.name, "status", "Left")
		self.assertNotIn(first.name, str(notes("2098765437", "Non-Saudi")))

	# --------------------------------------------------------------------------- the salary slip

	def test_the_share_is_added_only_when_the_settings_say_so(self):
		name = self.person()
		self.assertEqual(share_of(slip_for(name)), [])
		configure("Add It Automatically")
		doc = slip_for(name, "2026-10-01", "2026-10-31")
		self.assertEqual(share_of(doc), [975])
		self.assertEqual(doc.net_pay, doc.gross_pay - 975)
		doc.save()
		self.assertEqual(share_of(doc), [975])  # saving again never adds it twice

	def test_unpaid_days_do_not_lower_the_share(self):
		from ksa_leave_tickets.tests.utils import make_leave

		configure("Add It Automatically")
		name = self.person()
		make_leave(name, "2026-11-01", "2026-11-10")
		doc = slip_for(name)
		self.assertLess(doc.gross_pay, 10000)
		self.assertEqual(share_of(doc), [975])

	def test_a_second_slip_of_the_month_takes_only_the_rest(self):
		configure("Add It Automatically")
		name = self.person()
		first = slip_for(name, "2026-11-01", "2026-11-15")
		second = slip_for(name, "2026-11-16", "2026-11-30")
		self.assertEqual(sum(share_of(first) + share_of(second)), 975)

	def test_the_report_compares_with_the_slip(self):
		name = self.person()
		slip_for(name)
		row = self.row(name)
		self.assertEqual((row.deducted, row.difference), (0, -975))
		self.assertTrue(row.problem)
		self.assertFalse(row.blocked)

	def test_the_company_share_can_be_shown_and_never_deducted(self):
		"""What the guide says: a Deduction component with both ticks shows the 2% and changes no money."""
		shown = "_KSA GOSI Company"
		ticks = {"do_not_include_in_total": 1, "do_not_include_in_accounts": 1}
		ensure_component(shown, "_KGC", type="Deduction", depends_on_payment_days=0, **ticks)
		structure = frappe.copy_doc(frappe.get_doc("Salary Structure", STRUCTURE))
		structure.update({"name": "_KSA Company Share", "__newname": "_KSA Company Share", "docstatus": 0})
		structure.append(
			"deductions",
			{"salary_component": shown, "abbr": "_KGC", "condition": 'ksa_nationality_group == "Non-Saudi"', "amount_based_on_formula": 1, "formula": "base * 1.25 * 0.02", **ticks},
		)
		structure.insert()
		structure.submit()
		for group, joining, lines, net in (("Non-Saudi", "2024-01-01", [200], 8000), ("Non-Saudi", "2026-11-16", [200], 4000), ("Saudi", "2024-01-01", [], 8000)):
			name = make_employee(joining, ksa_nationality_group=group).name
			frappe.get_doc(
				{"doctype": "Salary Structure Assignment", "employee": name, "salary_structure": structure.name, "company": COMPANY, "from_date": joining, "base": 8000, "currency": "SAR"}
			).insert().submit()
			doc = slip_for(name)
			self.assertEqual([r.amount for r in doc.deductions], lines, (group, joining))
			self.assertEqual((doc.total_deduction, doc.net_pay), (0, net), (group, joining))
			with patch("ksa_leave_tickets.ksa_mobile_app.api.payroll.require_employee", return_value=frappe._dict(name=name)):
				self.assertEqual([(r["amount"], r["outside"]) for r in payroll.slip(doc.name)["deductions"]], [(x, 1) for x in lines])
			# chosen by mistake on an older version: the report still knows nothing was taken
			frappe.db.set_single_value(SETTINGS, "gosi_component", shown)
			frappe.clear_document_cache(SETTINGS, SETTINGS)
			self.assertEqual(self.row(name).deducted, 0)
		self.assertRaises(frappe.ValidationError, configure, component=shown)

	# --------------------------------------------------------------------------- the entry

	def accounts(self):
		find = lambda root: frappe.db.get_value("Account", {"company": COMPANY, "root_type": root, "is_group": 0, "account_type": ("not in", ["Payable", "Receivable"])})  # noqa: E731
		return find("Expense"), find("Liability")

	def test_the_employer_share_becomes_one_draft_entry(self):
		self.person()
		self.person("Non-Saudi")
		expected = sum(r.employer_share for r in monthly.month_rows(MONTH, COMPANY))
		expense, payable = self.accounts()
		name = entry.create(COMPANY, MONTH, expense, payable)
		doc = frappe.get_doc("Journal Entry", name)
		self.assertEqual((doc.docstatus, doc.total_debit, doc.total_credit), (0, expected, expected))
		self.assertEqual(getdate(doc.ksa_gosi_month), getdate(MONTH))
		self.assertEqual(entry.prepare(COMPANY, MONTH)["entry"], name)
		self.assertEqual(entry.prepare(COMPANY, "2026-10-01")["expense_account"], expense)  # remembered
		self.assertRaises(frappe.ValidationError, entry.create, COMPANY, MONTH, expense, payable)

	def test_the_entry_refuses_wrong_accounts_and_wrong_people(self):
		self.person()
		expense, payable = self.accounts()
		self.assertRaises(frappe.ValidationError, entry.create, COMPANY, MONTH, payable, payable)
		frappe.set_user("Guest")
		with as_in_production():
			self.assertRaises(frappe.PermissionError, entry.create, COMPANY, MONTH, expense, payable)

	# --------------------------------------------------------------------------- settings and report

	def test_the_settings_refuse_what_can_not_work(self):
		self.assertRaises(frappe.ValidationError, configure, "Add It Automatically", None)
		self.assertRaises(frappe.ValidationError, configure, component=BASIC)
		doc = frappe.get_doc(SETTINGS)
		doc.append("gosi_rates", dict(rate_rows()[0]))
		self.assertRaises(frappe.ValidationError, doc.save)

	def test_the_report_and_the_settings_panel(self):
		from ksa_leave_tickets.ksa_leave_tickets.report.ksa_social_insurance.ksa_social_insurance import (
			execute,
		)

		name = self.person()
		columns, rows, _message, chart, summary = execute({"month": "11", "year": 2026, "company": COMPANY, "employee": name})
		self.assertEqual(rows[0].total, 2150)
		self.assertEqual(len(chart["data"]["datasets"]), 2)
		self.assertIn("deducted", [c["fieldname"] for c in columns])
		self.assertEqual(summary[0]["value"], 2150)
		self.assertEqual(monthly.due_date(MONTH), getdate("2026-12-15"))
		ready = monthly.readiness()
		self.assertEqual(ready["components"], [BASIC])
		self.assertEqual(ready["component"], SHARE)
		self.assertIn(BASIC, monthly.guess_components())
