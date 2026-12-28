"""End of service provision inside the app: the Saudi rule, the links to the leave accrual, the journal
entry guards, and taking over from the stand-alone eosb_provision app."""

from unittest.mock import patch

import frappe
from frappe.utils import flt

from ksa_leave_tickets import ksa_law, wages
from ksa_leave_tickets.accrual import engine
from ksa_leave_tickets.ksa_end_of_service import award, setup
from ksa_leave_tickets.ksa_end_of_service import calculation as calc
from ksa_leave_tickets.ksa_end_of_service.saudi_rule import create_saudi_rule
from ksa_leave_tickets.setup import takeover
from ksa_leave_tickets.tests.utils import (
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
SETTINGS = "KSA HR Settings"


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
				"service_unpaid_days": calc.ARTICLE_116,
				"leave_provision_mode": "Calculate and post",
				"use_ksa_leave": 1,
				"wage_days_in_month": 30,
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
		first, after = row.slab_details.split("\n")  # the steps in words, one line each
		self.assertTrue(first.startswith("First 5 years: ") and first.endswith("× 0.5"), first)
		self.assertTrue(after.startswith("After 5 years: ") and after.endswith("× 1"), after)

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
		frappe.db.set_single_value(SETTINGS, "service_unpaid_days", calc.ALL_UNPAID)
		self.assertEqual(self.compute(emp, "2026-05-31").unpaid_days, 30)
		frappe.db.set_single_value(SETTINGS, "service_unpaid_days", calc.NO_DEDUCTION)
		self.assertEqual(self.compute(emp, "2026-05-31").unpaid_days, 0)

	def test_one_wage_for_leave_and_end_of_service(self):
		emp = self.employee()
		self.assertEqual(wages.monthly_wage(emp.name, "2026-05-31", wages.ASSIGNMENT)[0], 8000)
		amount, currency, source = wages.monthly_wage(emp.name, "2026-05-31", wages.COMPONENTS)
		self.assertEqual((amount, currency), (10000, "SAR"))
		self.assertIn(HOUSING, source)

	def test_one_number_of_days_in_a_month(self):
		emp = self.employee("2015-01-01")
		engine.run_accrual(as_of="2026-05-05", employees=[emp.name], commit=False)
		frappe.db.set_single_value(SETTINGS, "wage_days_in_month", 25)
		self.assertEqual(self.compute(emp, "2026-05-31").total_leave_amount, 5000)  # 12.5 x 10,000 / 25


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


class TestLeavingReason(EOSBCase):
	RESIGNED = "Resignation (Article 85)"
	ENDED = "End of contract, or ended by the company (Article 84)"
	DISMISSED = "Dismissed for cause (Article 80)"

	def by_reason(self, **values):
		settings = frappe.get_doc(SETTINGS)
		settings.update({"award_when_leaving": award.BY_REASON, **award.law_rules(), **values})
		settings.save()

	def leaver(self, joining, left):
		"""A wage of 10,000 (basic 8,000 and housing 2,000) on a submitted salary slip."""
		from hrms.payroll.doctype.salary_structure.salary_structure import make_salary_slip

		emp = self.employee(joining, base=8000)
		slip = make_salary_slip(STRUCTURE, employee=emp.name, posting_date="2026-01-31")
		slip.update({"start_date": "2026-01-01", "end_date": "2026-01-31", "posting_date": "2026-01-31"})
		slip.insert()
		slip.submit()
		frappe.db.set_value("Employee", emp.name, "relieving_date", left)
		return emp

	def gratuity(self, emp, reason=None, **values):
		doc = frappe.get_doc(
			{
				"doctype": "Gratuity",
				"employee": emp.name,
				"company": COMPANY,
				"posting_date": "2026-12-31",
				"gratuity_rule": RULE,
				"pay_via_salary_slip": 0,
				"expense_account": self.accounts["default_expense_account"],
				"payable_account": account("_KSA Gratuity Payable", "Liability", "Payable"),
				"cost_center": frappe.db.get_value("Company", COMPANY, "cost_center"),
				"ksa_leaving_reason": reason,
				**values,
			}
		)
		return doc.insert()

	def test_nothing_is_taken_off_until_the_setting_is_chosen(self):
		doc = self.gratuity(self.leaver("2024-01-01", "2026-12-31"))
		self.assertEqual((doc.ksa_by_reason, doc.ksa_award_share), (0, 100))
		self.assertEqual(doc.amount, 15000)  # 3 years of half a month
		field = frappe.get_meta(SETTINGS).get_field("award_when_leaving")
		self.assertNotEqual(field.default, award.BY_REASON)

	def test_same_award_as_the_provision(self):
		"""HRMS divides calendar days by 360 for the KSA rule, which made 7 years 7.1."""
		emp = self.leaver("2020-01-01", "2026-12-31")
		doc = self.gratuity(emp)
		self.assertEqual((doc.current_work_experience, doc.amount), (7, 45000))
		frappe.db.set_value("Employee", emp.name, "relieving_date", None)
		self.assertEqual(self.compute(emp, "2026-12-31").allocated_amount, doc.amount)
		part = self.gratuity(self.leaver("2019-09-01", "2026-12-31"))  # 7 years and 4 months
		self.assertEqual((part.current_work_experience, part.amount), (7.333, 48333.33))

	def test_unpaid_leave_beyond_article_116_comes_off_both(self):
		emp = self.leaver("2020-01-01", "2026-12-31")
		make_leave(emp.name, "2026-03-01", "2026-04-29")  # 60 days, 40 of them beyond the first 20
		frappe.clear_document_cache(SETTINGS, SETTINGS)
		doc = self.gratuity(emp)
		frappe.db.set_value("Employee", emp.name, "relieving_date", None)
		self.assertEqual(doc.amount, self.compute(emp, "2026-12-31").allocated_amount)
		self.assertEqual(doc.amount, flt(10000 * (2.5 + 2 - 40 / 360), 2))

	def test_article_85_at_its_exact_limits(self):
		steps = [frappe._dict(condition=c, years=y, share=s) for c, y, s in ksa_law.ARTICLE_85]
		for years, share in ((0, 0), (1.99, 0), (2, 33.33), (5, 33.33), (5.01, 66.67), (9.99, 66.67), (10, 100), (25, 100)):
			self.assertEqual(award.share_for(years, steps), share, years)

	def test_resignation_on_the_form(self):
		self.by_reason()
		for joining, full, amount in (
			("2025-01-02", 10000, 0),  # a day less than 2 years
			("2025-01-01", 10000, 3333.33),
			("2022-01-01", 25000, 8333.33),  # exactly 5 years is still a third
			("2021-12-31", 25027.78, 16685.19),  # a day more
			("2017-01-02", 75000, 50000),
			("2017-01-01", 75000, 75000),
		):
			doc = self.gratuity(self.leaver(joining, "2026-12-31"), self.RESIGNED)
			self.assertEqual((doc.ksa_full_award, doc.amount, doc.ksa_award_due), (full, amount, amount), joining)

	def test_other_reasons_and_no_award(self):
		self.by_reason()
		emp = self.leaver("2024-01-01", "2026-12-31")
		self.assertRaises(frappe.ValidationError, self.gratuity, emp)  # the reason is asked for
		self.assertRaises(frappe.ValidationError, self.gratuity, emp, "Not in the list")
		self.assertEqual(self.gratuity(emp, self.ENDED).amount, 15000)
		doc = self.gratuity(emp, self.DISMISSED)
		self.assertEqual(doc.amount, 0)
		self.assertRaisesRegex(frappe.ValidationError, "no award", doc.submit)

	def test_reduced_award_is_what_gets_booked(self):
		self.by_reason()
		doc = self.gratuity(self.leaver("2024-01-01", "2026-12-31"), self.RESIGNED)
		doc.submit()
		self.assertEqual(doc.amount, 5000)
		booked = frappe.db.sql("select sum(credit) from `tabGL Entry` where voucher_no = %s and is_cancelled = 0", doc.name)
		self.assertEqual(flt(booked[0][0]), 5000)

	def test_reduced_award_paid_with_the_salary(self):
		self.by_reason()
		emp = self.leaver("2024-01-01", "2026-12-31")
		pay = {"pay_via_salary_slip": 1, "payroll_date": "2026-12-31", "salary_component": HOUSING}
		doc = self.gratuity(emp, self.RESIGNED, **pay)
		doc.submit()
		self.assertEqual(frappe.db.get_value("Additional Salary", {"ref_docname": doc.name}, "amount"), 5000)

	def test_own_reasons_and_shares(self):
		self.by_reason(
			leaving_reasons=[{"reason": "Agreed exit", "award": award.BY_YEARS}],
			award_steps=[
				{"condition": "At Least", "years": 3, "share": 80},
				{"condition": "At Least", "years": 1, "share": 50},
			],
		)
		self.assertEqual(self.gratuity(self.leaver("2025-01-01", "2026-12-31"), "Agreed exit").amount, 5000)
		self.assertEqual(self.gratuity(self.leaver("2024-01-01", "2026-12-31"), "Agreed exit").amount, 12000)
		state = ksa_law.compare_settings()["rows"][-1]["state"]
		self.assertEqual(state, ksa_law.LESS)  # 80% after 10 years

	def test_exception_needs_a_reason_and_an_hr_manager(self):
		self.by_reason()
		emp = self.leaver("2024-01-01", "2026-12-31")
		by_hand = {"ksa_share_by_hand": 1, "ksa_award_share": 75}
		self.assertRaises(frappe.ValidationError, self.gratuity, emp, self.RESIGNED, **by_hand)
		by_hand["ksa_exception_reason"] = "Agreed with the management"
		with patch.object(award, "can_override", return_value=False):
			self.assertRaises(frappe.PermissionError, self.gratuity, emp, self.RESIGNED, **by_hand)
		doc = self.gratuity(emp, self.RESIGNED, **by_hand)
		self.assertEqual(doc.amount, 11250)
		with patch.object(award, "can_override", return_value=False):
			doc.save()  # another user can still work on it
			doc.ksa_award_share = 90
			self.assertRaises(frappe.PermissionError, doc.save)

	def test_tables_are_checked(self):
		for wrong in (
			{"leaving_reasons": []},
			{"award_steps": []},
			{"award_steps": [{"condition": "At Least", "years": 2, "share": 120}]},
			{"award_steps": [{"condition": "At Least", "years": 2, "share": 10}] * 2},
			{"leaving_reasons": [{"reason": "Same", "award": award.FULL}] * 2},
		):
			self.assertRaises(frappe.ValidationError, self.by_reason, **wrong)
			frappe.clear_messages()


class TestTakeOver(EOSBCase):
	"""Sites that had the stand-alone eosb_provision app."""

	def test_doctypes_are_moved_to_this_app(self):
		with patch.object(takeover, "import_file_by_path") as import_file:
			takeover.take_over_records(setup.MODULE)
			import_file.assert_not_called()  # already here
			frappe.db.set_value("DocType", "EOSB Provision", "module", "HR")  # as after a sync of the old app
			frappe.db.set_value("Report", "EOSB Provision Balance", "module", "HR")
			takeover.take_over_records(setup.MODULE)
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

	def test_journal_entry_checks_are_left_to_the_old_app(self):
		from ksa_leave_tickets.ksa_end_of_service import events

		with patch.object(events, "legacy_app_installed", return_value=True):
			self.assertIsNone(events._provision(frappe._dict(eosb_provision="ANY")))


OLD = setup.OLD_SETTINGS


class TestOldSettings(EOSBCase):
	"""EOSB Provision Settings (the old app's screen) moves into KSA HR Settings."""

	def old_screen(self, **values):
		"""As it is in the database of a site that used the old app and never set the new screen."""
		frappe.db.delete("Singles", {"doctype": ("in", (OLD, SETTINGS)), "field": ("in", list(setup.converted({})) + ["gratuity_rule"])})
		frappe.db.sql(
			"update `tabEOSB Company Account` set parent = %(old)s, parenttype = %(old)s where parenttype = %(new)s",
			{"old": OLD, "new": SETTINGS},
		)
		for field, value in {"gratuity_rule": RULE, "leave_provision_mode": "Calculate only", **values}.items():
			frappe.db.sql("insert into tabSingles (doctype, field, value) values (%s, %s, %s)", (OLD, field, value))
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def merge(self, legacy=True):
		with patch.object(setup, "legacy_app_installed", return_value=legacy):
			setup.merge_old_settings()
		return frappe.get_doc(SETTINGS)

	def test_choices_and_accounts_move(self):
		self.old_screen(
			earnings_source="Last Salary Slip",
			slab_calculation="As per Gratuity Rule",
			deduct_unpaid_days=1,
			submit_journal_entry=1,
			book_per_employee=0,
			auto_create=1,
			frequency="Quarterly",
		)
		new = self.merge()
		self.assertEqual((new.gratuity_rule, new.earnings_source), (RULE, "Last Salary Slip"))
		self.assertEqual((new.slab_calculation, new.leave_provision_mode), ("As per Gratuity Rule", "Calculate only"))
		self.assertEqual((new.submit_journal_entry, new.book_per_employee, new.use_ksa_leave), (1, 0, 0))
		self.assertEqual((new.service_unpaid_days, new.provision_schedule), (calc.ALL_UNPAID, "Every Quarter"))
		self.assertEqual([r.company for r in new.company_accounts], [COMPANY])
		self.assertEqual(new.company_accounts[0].leave_expense_account, self.accounts["leave_expense_account"])
		new.save()  # valid as it is
		self.assertEqual(takeover.saved_values(OLD), {})

	def test_what_the_old_app_did_without_asking(self):
		self.old_screen(include_leave_provision=1, leave_provision_mode=None)
		new = self.merge()
		self.assertEqual(new.leave_provision_mode, "Calculate and post")
		self.assertEqual((new.service_unpaid_days, new.provision_schedule), (calc.NO_DEDUCTION, "By Hand"))
		self.assertEqual(new.book_per_employee, 1)
		self.old_screen(deduct_unpaid_days=1, unpaid_days_method=calc.ARTICLE_116, use_ksa_leave=1)
		new = self.merge()
		self.assertEqual((new.service_unpaid_days, new.use_ksa_leave), (calc.ARTICLE_116, 1))

	def test_same_amounts_after_the_move(self):
		emp = self.employee("2024-01-01")
		make_leave(emp.name, "2026-02-01", "2026-03-02")
		frappe.db.set_single_value(SETTINGS, "service_unpaid_days", calc.ALL_UNPAID)
		frappe.db.set_single_value(SETTINGS, "use_ksa_leave", 0)
		before = self.compute(emp, "2026-05-31")
		self.old_screen(deduct_unpaid_days=1, leave_provision_mode="Calculate and post", days_in_month=30)
		self.merge()
		self.assertEqual(self.compute(emp, "2026-05-31"), before)

	def test_days_in_a_month(self):
		def days(new, old):
			frappe.db.delete("Comment", {"reference_doctype": SETTINGS})
			frappe.db.set_single_value(SETTINGS, "wage_days_in_month", new)
			self.old_screen(days_in_month=old)
			doc = self.merge()
			return doc.wage_days_in_month, frappe.db.count("Comment", {"reference_doctype": SETTINGS})

		self.assertEqual(days(30, 30), (30, 0))
		self.assertEqual(days(30, 26), (26, 1))  # HR's number wins over the default, and is noted
		self.assertEqual(days(28, 26), (28, 1))

	def test_moved_once(self):
		self.old_screen()
		self.merge()
		frappe.db.set_single_value(SETTINGS, "provision_schedule", "Every Month")
		frappe.db.sql("insert into tabSingles (doctype, field, value) values (%s, 'gratuity_rule', 'X'), (%s, 'auto_create', 1)", (OLD, OLD))
		new = self.merge()  # typed again on the old screen: ignored, and it creates nothing
		self.assertEqual((new.gratuity_rule, new.provision_schedule), (RULE, "Every Month"))
		self.assertEqual(takeover.saved_values(OLD)["auto_create"], "0")
		self.merge(legacy=False)
		self.assertEqual(takeover.saved_values(OLD), {})


class TestSettingsScreen(EOSBCase):
	def test_accounts_manager_edits_only_the_end_of_service(self):
		user = "ksa.accounts@example.com"
		if not frappe.db.exists("User", user):
			frappe.get_doc(
				{"doctype": "User", "email": user, "first_name": "Accounts", "send_welcome_email": 0, "roles": [{"role": "Accounts Manager"}]}
			).insert(ignore_permissions=True)
		frappe.set_user(user)
		try:
			doc = frappe.get_doc(SETTINGS)
			doc.update({"book_per_employee": 0, "days_before_threshold": 10, "leave_payout_component": BASIC})
			doc.save()
		finally:
			frappe.set_user("Administrator")
		doc = frappe.get_doc(SETTINGS)
		self.assertEqual((doc.book_per_employee, doc.days_before_threshold), (0, 21))
		self.assertNotEqual(doc.leave_payout_component, BASIC)

	def test_new_settings_get_their_defaults_and_cleared_ones_stay(self):
		from ksa_leave_tickets.setup.install import fill_new_settings

		frappe.db.delete("Singles", {"doctype": SETTINGS, "field": "service_unpaid_days"})
		frappe.db.set_single_value(SETTINGS, "recheck_months", 0)
		fill_new_settings()
		doc = frappe.get_doc(SETTINGS)
		self.assertEqual((doc.service_unpaid_days, doc.recheck_months), (calc.ARTICLE_116, 0))

	def test_provision_is_created_on_its_schedule(self):
		from ksa_leave_tickets.ksa_end_of_service.doctype.eosb_provision import eosb_provision

		def made(schedule, day):
			frappe.db.set_single_value(SETTINGS, "provision_schedule", schedule)
			with (
				patch.object(eosb_provision, "nowdate", return_value=day),
				patch.object(eosb_provision.frappe, "log_error") as skipped,  # reached: no opening provision yet
			):
				eosb_provision.auto_create()
			return skipped.called

		self.assertFalse(made("By Hand", "2026-06-01"))
		self.assertTrue(made("Every Month", "2026-06-01"))
		self.assertFalse(made("Every Month", "2026-06-02"))
		self.assertFalse(made("Every Quarter", "2026-06-01"))
		self.assertTrue(made("Every Quarter", "2026-07-01"))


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
		plain = {"wage_days_in_month": 30, "gratuity_rule": None, "service_unpaid_days": "Labor Law Article 116"}
		plain["award_when_leaving"] = "Always the Full Award"
		configure(unpaid_method="Article 116", article_116_days=20, **plain)
		out = ksa_law.compare_settings()
		# the full award for everyone is more than Article 85 asks for
		self.assertEqual([r["state"] for r in out["rows"]], ["law", "law", "law", "law", "law", "better"])
		configure(unpaid_method="Proportional", award_when_leaving=award.BY_REASON, **award.law_rules())
		self.assertEqual([r["state"] for r in ksa_law.compare_settings()["rows"]], ["law", "less", "law", "law", "law", "law"])
		meta = frappe.get_meta("KSA HR Settings")
		for field, value in out["defaults"].items():
			self.assertEqual(str(meta.get_field(field).default), str(value), field)

	def test_the_award_against_article_84(self):
		def state(slabs, based_on="Sum of all previous slabs", min_years=0):
			return ksa_law.award_state(slabs, based_on, min_years)

		self.assertEqual(state(ksa_law.ARTICLE_84), ksa_law.LAW)
		self.assertEqual(state([(0, 0, 1)]), ksa_law.BETTER)  # a month from the first year
		self.assertEqual(state([(0, 5, 0.5), (5, 0, 0.75)]), ksa_law.LESS)
		self.assertEqual(state(ksa_law.ARTICLE_84, min_years=2), ksa_law.LESS)
		self.assertEqual(state(ksa_law.ARTICLE_84, "Current Slab"), ksa_law.BETTER)  # a month for every year after 5
