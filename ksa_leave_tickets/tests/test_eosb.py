"""End of service provision inside the app: the Saudi rule, the links to the leave accrual, the journal
entry guards, and taking over from the stand-alone eosb_provision app."""

from unittest.mock import patch

import frappe
from frappe.utils import flt

from ksa_leave_tickets import ksa_law, wages
from ksa_leave_tickets.accrual import engine
from ksa_leave_tickets.ksa_end_of_service import calculation as calc
from ksa_leave_tickets.ksa_end_of_service import setup
from ksa_leave_tickets.ksa_end_of_service.saudi_rule import create_saudi_rule
from ksa_leave_tickets.tests.utils import (
	ANNUAL,
	BASIC,
	COMPANY,
	BaseTestCase,
	assign_salary,
	configure,
	ensure_basics,
	ensure_component,
	ensure_structure,
	make_employee,
	make_leave,
)

RULE = "_KSA Article 84"
HOUSING = "_KSA Housing"
STRUCTURE = "_KSA Basic And Housing"
SETTINGS = "EOSB Provision Settings"


def account(name, root_type, account_type=""):
	existing = frappe.db.get_value("Account", {"account_name": name, "company": COMPANY})
	if existing:
		return existing
	parent = frappe.db.get_value(
		"Account", {"company": COMPANY, "root_type": root_type, "is_group": 1, "parent_account": ("is", "set")}
	)
	return (
		frappe.get_doc(
			{
				"doctype": "Account",
				"account_name": name,
				"company": COMPANY,
				"parent_account": parent,
				"root_type": root_type,
				"account_type": account_type,
			}
		)
		.insert(ignore_permissions=True)
		.name
	)


class EOSBCase(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()
		ensure_structure()
		ensure_component(HOUSING, "_KH")
		if not frappe.db.exists("Salary Structure", STRUCTURE):
			doc = frappe.get_doc(
				{
					"doctype": "Salary Structure",
					"__newname": STRUCTURE,
					"name": STRUCTURE,
					"company": COMPANY,
					"payroll_frequency": "Monthly",
					"currency": "SAR",
					"is_active": "Yes",
					"earnings": [
						{"salary_component": BASIC, "abbr": "_KB", "amount_based_on_formula": 1, "formula": "base"},
						{"salary_component": HOUSING, "abbr": "_KH", "amount_based_on_formula": 1, "formula": "base * .25"},
					],
				}
			).insert()
			doc.submit()

	def setUp(self):
		frappe.set_user("Administrator")
		self.no_commit = patch.object(frappe.db, "commit", lambda *a, **k: None)
		self.no_commit.start()
		frappe.db.savepoint("ksa_eosb_test")
		configure(unpaid_method="Article 116", article_116_days=20)
		if not frappe.db.exists("Gratuity Rule", RULE):
			create_saudi_rule([BASIC, HOUSING], RULE)
		settings = frappe.get_doc(SETTINGS)
		settings.update(
			{
				"gratuity_rule": RULE,
				"earnings_source": "Salary Structure Assignment",
				"slab_calculation": "Sum of all previous slabs",
				"deduct_unpaid_days": 1,
				"unpaid_days_method": calc.ARTICLE_116,
				"leave_provision_mode": "Calculate and post",
				"use_ksa_leave": 1,
				"days_in_month": 30,
				"submit_journal_entry": 1,
				"book_per_employee": 1,
				"opening_mode": "Record only",
				"company_accounts": [],
			}
		)
		self.accounts = {
			"default_expense_account": account("_KSA EOSB Expense", "Expense"),
			"default_provision_account": account("_KSA EOSB Provision", "Liability"),
			"leave_expense_account": account("_KSA Leave Expense", "Expense"),
			"leave_provision_account": account("_KSA Leave Provision", "Liability"),
		}
		settings.append("company_accounts", {"company": COMPANY, **self.accounts})
		settings.save()

	def tearDown(self):
		frappe.db.rollback(save_point="ksa_eosb_test")
		self.no_commit.stop()

	def employee(self, joining="2019-01-01", base=8000):
		emp = make_employee(joining)
		assign_salary(emp.name, base=base, from_date=max("2025-01-01", joining))
		frappe.db.set_value("Salary Structure Assignment", {"employee": emp.name}, "salary_structure", STRUCTURE)
		return emp

	def compute(self, emp, as_of):
		rows = calc.compute_employees(COMPANY, as_of, employee=[emp.name], with_accounts=False)[0]
		self.assertEqual(len(rows), 1, frappe.flags.get("eosb_skipped_reasons"))
		return rows[0]


class TestSaudiRule(EOSBCase):
	def test_half_a_month_for_five_years_then_a_month(self):
		row = self.compute(self.employee(), "2025-12-31")  # exactly 7 years, wage 8,000 + 2,000
		self.assertEqual((row.number_of_years, row.last_salary), (7, 10000))
		self.assertEqual(row.allocated_amount, 45000)  # 5 x 5,000 + 2 x 10,000

	def test_part_of_a_year_counts(self):
		row = self.compute(self.employee("2025-01-01"), "2025-06-30")
		self.assertEqual(row.allocated_amount, 2500)  # half a year x half a month

	def test_rule_needs_a_component_and_a_free_name(self):
		self.assertRaises(frappe.ValidationError, create_saudi_rule, [], "_KSA Another")
		self.assertRaises(frappe.ValidationError, create_saudi_rule, [BASIC], RULE)


class TestLinksToLeave(EOSBCase):
	def test_leave_provision_adds_the_days_not_posted_yet(self):
		emp = self.employee("2015-01-01")  # 2.5 days a month
		engine.run_accrual(as_of="2026-05-05", employees=[emp.name], commit=False)  # posts January to April
		row = self.compute(emp, "2026-05-31")
		self.assertEqual(row.leave_balance, 12.5)
		self.assertEqual(row.total_leave_amount, flt(12.5 * 10000 / 30, 2))

		frappe.db.set_single_value(SETTINGS, "use_ksa_leave", 0)  # as on a site set up with the old app
		self.assertEqual(self.compute(emp, "2026-05-31").leave_balance, 0)

	def test_article_116_or_every_unpaid_day(self):
		emp = self.employee("2024-01-01")
		make_leave(emp.name, "2026-02-01", "2026-03-02")  # 30 days without pay
		self.assertEqual(self.compute(emp, "2026-05-31").unpaid_days, 10)
		frappe.db.set_single_value(SETTINGS, "unpaid_days_method", "As in HRMS Gratuity")
		self.assertEqual(self.compute(emp, "2026-05-31").unpaid_days, 30)
		frappe.db.set_single_value(SETTINGS, "deduct_unpaid_days", 0)
		self.assertEqual(self.compute(emp, "2026-05-31").unpaid_days, 0)

	def test_one_wage_for_leave_and_end_of_service(self):
		emp = self.employee()
		self.assertEqual(wages.monthly_wage(emp.name, "2026-05-31", wages.ASSIGNMENT)[0], 8000)
		amount, currency, source = wages.monthly_wage(emp.name, "2026-05-31", wages.COMPONENTS)
		self.assertEqual((amount, currency), (10000, "SAR"))
		self.assertIn(HOUSING, source)


class TestProvision(EOSBCase):
	def provision(self, emp, date, **values):
		doc = frappe.get_doc({"doctype": "EOSB Provision", "company": COMPANY, "posting_date": date, **values})
		doc.append("employees", {"employee": emp.name})
		doc.insert()
		doc.submit()
		return doc

	def test_opening_then_only_the_difference_is_posted(self):
		emp = self.employee()
		opening = self.provision(emp, "2025-12-31", is_opening=1)
		self.assertEqual((opening.status, opening.journal_entry, opening.total_eosb), ("Opening", None, 45000))

		month = self.provision(emp, "2026-01-31")
		self.assertEqual(month.total_eosb_adjustment, flt(10000 / 12, 2))
		self.assertEqual(month.status, "Posted")
		entry = frappe.get_doc("Journal Entry", month.journal_entry)
		by_account = {r.account: flt(r.credit - r.debit, 2) for r in entry.accounts}
		self.assertEqual(by_account[self.accounts["default_provision_account"]], 833.33)
		self.assertEqual(by_account[self.accounts["default_expense_account"]], -833.33)

		# the entry follows its provision
		self.assertRaises(frappe.ValidationError, entry.cancel)
		month.reload()
		month.cancel()
		self.assertEqual(frappe.db.get_value("Journal Entry", entry.name, "docstatus"), 2)


class TestTakeOver(EOSBCase):
	"""Sites that had the stand-alone eosb_provision app."""

	def test_doctypes_are_moved_to_this_app(self):
		with patch.object(setup, "import_file_by_path") as import_file:
			setup.take_over_records()
			import_file.assert_not_called()  # already here
			frappe.db.set_value("DocType", "EOSB Provision", "module", "HR")  # as after a sync of the old app
			frappe.db.set_value("Report", "EOSB Provision Balance", "module", "HR")
			setup.take_over_records()
		files = [call.args[0].rsplit("/", 1)[1] for call in import_file.call_args_list]
		self.assertEqual(files, ["eosb_provision.json", "eosb_provision_balance.json"])

	def test_old_app_uninstall_leaves_everything_working(self):
		with patch.object(setup, "legacy_app_installed", return_value=True):
			setup.remember_ksa_rules()
			self.assertTrue(setup.legacy_status())
		self.assertIsNone(setup.legacy_status())
		# what the old app's uninstaller does to the rules (it also removes the custom fields)
		frappe.db.set_value("Gratuity Rule", RULE, setup.RULE_METHOD_FIELD, "Round off Work Experience")

		with patch.object(setup, "make_custom_fields") as fields:  # DDL: not inside a test transaction
			setup.after_other_app_uninstall("some_other_app")
			fields.assert_not_called()
			setup.after_other_app_uninstall("eosb_provision")
			fields.assert_called_once()
		self.assertEqual(frappe.db.get_value("Gratuity Rule", RULE, setup.RULE_METHOD_FIELD), setup.KSA_OPTION)

	def test_no_double_work_while_the_old_app_is_there(self):
		from ksa_leave_tickets.ksa_end_of_service import events
		from ksa_leave_tickets.ksa_end_of_service.doctype.eosb_provision import eosb_provision

		with patch.object(events, "legacy_app_installed", return_value=True):
			self.assertIsNone(events._provision(frappe._dict(eosb_provision="ANY")))
		frappe.db.set_single_value(SETTINGS, "auto_create", 1)
		with (
			patch.object(setup, "legacy_app_installed", return_value=True),
			patch.object(eosb_provision, "nowdate", return_value="2026-06-01") as today,
		):
			eosb_provision.auto_create()
			today.assert_not_called()


class TestLaw(BaseTestCase):
	def test_yearly_days(self):
		state = ksa_law.yearly_days_state
		self.assertEqual(state(21, 30, 5), ksa_law.LAW)
		self.assertEqual(state(30, 30, 0), ksa_law.BETTER)
		self.assertEqual(state(21, 30, 3), ksa_law.BETTER)
		self.assertEqual(state(21, 21, 5), ksa_law.LESS)
		self.assertEqual(state(21, 30, 8), ksa_law.LESS)

	def test_settings_screen_rows(self):
		ensure_basics()
		configure(unpaid_method="Article 116", article_116_days=20, wage_days_in_month=30)
		out = ksa_law.compare_settings()
		self.assertEqual({r["state"] for r in out["rows"]}, {ksa_law.LAW})
		configure(unpaid_method="Proportional")
		self.assertEqual([r["state"] for r in ksa_law.compare_settings()["rows"]], ["law", "less", "law"])
		meta = frappe.get_meta("KSA Leave Settings")
		for field, value in out["defaults"].items():
			self.assertEqual(str(meta.get_field(field).default), str(value), field)
