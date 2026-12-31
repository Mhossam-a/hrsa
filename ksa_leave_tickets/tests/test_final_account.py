"""The employee's advances, custody and other balances, settled with the end-of-service award."""

import frappe
from frappe.utils import flt

from ksa_leave_tickets.ksa_end_of_service import final_account
from ksa_leave_tickets.setup.install import ensure_own_components
from ksa_leave_tickets.tests.test_eosb import HOUSING, SETTINGS, STRUCTURE, EOSBCase, account
from ksa_leave_tickets.tests.utils import COMPANY

DAY = "2026-12-31"
SLIP = {"pay_via_salary_slip": 1, "payroll_date": DAY, "salary_component": HOUSING}


class TestFinalAccount(EOSBCase):
	def setUp(self):
		super().setUp()
		ensure_own_components()
		self.advances = account("_KSA Advances", "Asset", "Receivable")
		self.custody = account("_KSA Custody", "Asset", "Receivable")
		self.payable = account("_KSA Gratuity Payable", "Liability", "Payable")
		self.bank = account("_KSA Bank", "Asset", "Bank")
		self.emp = self.leaver("2024-01-01", DAY)  # 3 years, a wage of 10,000: the award is 15,000

	def book(self, on, amount):
		"""As the accountant books it, with a journal entry: ``amount`` is what the employee owes."""
		side, other = ("debit", "credit") if amount > 0 else ("credit", "debit")
		center = frappe.db.get_value("Company", COMPANY, "cost_center")
		entry = frappe.get_doc(
			{
				"doctype": "Journal Entry",
				"company": COMPANY,
				"posting_date": "2026-06-30",
				"accounts": [
					{"account": on, "party_type": "Employee", "party": self.emp.name, f"{side}_in_account_currency": abs(amount), "cost_center": center},
					{"account": self.bank, f"{other}_in_account_currency": abs(amount), "cost_center": center},
				],
			}
		)
		entry.insert()
		entry.submit()

	def owes(self, on):
		return next((flt(x.balance, 2) for x in final_account.ledger(self.emp.name, COMPANY) if x.account == on), 0)

	def booked(self, doc):
		"""{account: debit - credit} of the entries of this gratuity"""
		rows = frappe.get_all("GL Entry", filters={"voucher_no": doc.name, "is_cancelled": 0}, fields=["account", "debit", "credit"])
		found = {}
		for r in rows:
			found[r.account] = flt(found.get(r.account, 0) + r.debit - r.credit, 2)
		return found

	def settle(self, doc, on, amount):
		row = next(r for r in doc.ksa_account_rows if r.account == on)
		row.settle, row.by_hand = amount, 1
		return doc.save()

	def test_nothing_changes_without_balances(self):
		doc = self.gratuity(self.emp)
		self.assertEqual((doc.ksa_account_rows, doc.amount, doc.ksa_net_pay), ([], 15000, 15000))
		doc.submit()
		self.assertEqual(self.booked(doc), {self.accounts["default_expense_account"]: 15000, self.payable: -15000})
		self.assertEqual(doc.status, "Unpaid")

	def test_debts_come_off_the_award_and_a_payment_entry_pays_the_rest(self):
		from hrms.overrides.employee_payment_entry import get_payment_entry_for_employee

		self.book(self.advances, 2000)
		self.book(self.custody, 500)
		doc = self.gratuity(self.emp)
		self.assertEqual([(r.account, r.side, r.balance, r.settle) for r in doc.ksa_account_rows], [
			(self.advances, "By the Employee", 2000, 2000),
			(self.custody, "By the Employee", 500, 500),
		])  # fmt: skip
		self.assertEqual((doc.ksa_award_total, doc.ksa_deducted, doc.ksa_net_pay, doc.amount), (15000, 2500, 12500, 12500))
		doc.submit()
		self.assertEqual(
			self.booked(doc),
			{self.accounts["default_expense_account"]: 15000, self.payable: -12500, self.advances: -2000, self.custody: -500},
		)
		self.assertEqual((self.owes(self.advances), self.owes(self.custody)), (0, 0))

		pay = get_payment_entry_for_employee("Gratuity", doc.name, bank_account=self.bank)
		pay.update({"reference_no": "1", "reference_date": DAY, "posting_date": DAY})
		self.assertEqual((pay.paid_amount, pay.references[0].allocated_amount), (12500, 12500))
		pay.insert()
		pay.submit()
		doc.reload()
		self.assertEqual((doc.status, doc.paid_amount, self.owes(self.payable)), ("Paid", 12500, 0))

	def test_cancelling_puts_the_balances_back(self):
		self.book(self.advances, 2000)
		doc = self.gratuity(self.emp)
		doc.submit()
		self.assertEqual(self.owes(self.advances), 0)
		doc.cancel()
		self.assertEqual((self.owes(self.advances), self.owes(self.payable), doc.status), (2000, 0, "Cancelled"))

	def test_debts_above_the_award(self):
		self.book(self.advances, 27000)
		doc = self.gratuity(self.emp)
		self.assertEqual((doc.ksa_account_rows[0].settle, doc.amount, doc.ksa_still_owed), (15000, 0, 12000))
		self.assertRaises(frappe.ValidationError, self.settle, doc, self.advances, 16000)  # nothing left to take it from
		doc.reload()
		self.assertRaises(frappe.ValidationError, self.settle, doc, self.advances, 27001)
		doc.reload()
		doc.submit()
		self.assertEqual((doc.status, self.owes(self.advances), self.owes(self.payable)), ("Paid", 12000, 0))

	def test_hr_decides_how_much(self):
		self.book(self.advances, 2000)
		self.book(self.custody, 500)
		doc = self.settle(self.gratuity(self.emp), self.advances, 300)
		self.assertEqual((doc.ksa_deducted, doc.amount, doc.ksa_still_owed), (800, 14200, 1700))
		doc = self.settle(doc, self.advances, 0)
		self.assertEqual((doc.ksa_deducted, doc.amount), (500, 14500))

	def test_what_the_company_owes_is_added_only_when_hr_says_so(self):
		self.book(self.custody, -700)
		doc = self.gratuity(self.emp)
		self.assertEqual((doc.ksa_account_rows[0].side, doc.ksa_account_rows[0].settle, doc.amount), ("To the Employee", 0, 15000))
		doc = self.settle(doc, self.custody, 700)
		self.assertEqual((doc.ksa_added, doc.amount), (700, 15700))
		doc.submit()
		self.assertEqual((self.owes(self.custody), self.owes(self.payable)), (0, -15700))

	def test_a_document_of_its_own_is_not_paid_twice(self):
		"""An amount the company owes on a payable account belongs to a salary or a claim with its own payment."""
		self.book(self.payable, -900)
		doc = self.gratuity(self.emp)
		row = doc.ksa_account_rows[0]
		self.assertEqual((row.settle, bool(row.not_here)), (0, True))
		self.assertEqual(self.settle(doc, self.payable, 900).amount, 15000)

	def test_balances_that_moved_since_the_save_are_looked_at_again(self):
		doc = self.gratuity(self.emp)
		self.book(self.advances, 1000)
		self.assertRaises(frappe.ValidationError, doc.submit)
		doc.reload()
		doc.save()
		self.assertEqual(doc.amount, 14000)
		doc.submit()

	def test_employee_advance_is_marked_as_returned(self):
		from hrms.overrides.employee_payment_entry import get_payment_entry_for_employee

		frappe.db.set_value("Company", COMPANY, "default_employee_advance_account", self.advances)  # HRMS 15 reads it from here
		frappe.clear_document_cache("Company", COMPANY)
		advance = frappe.get_doc(
			{
				"doctype": "Employee Advance",
				"employee": self.emp.name,
				"company": COMPANY,
				"posting_date": "2026-06-30",
				"purpose": "Trip",
				"advance_amount": 1200,
				"currency": "SAR",
				"exchange_rate": 1,
				"advance_account": self.advances,
			}
		)
		advance.insert()
		advance.submit()
		pay = get_payment_entry_for_employee("Employee Advance", advance.name, bank_account=self.bank)
		pay.update({"reference_no": "1", "reference_date": "2026-06-30", "posting_date": "2026-06-30"})
		pay.insert()
		pay.submit()
		self.book(self.advances, 300)

		doc = self.gratuity(self.emp)
		self.assertEqual([(r.employee_advance, r.balance) for r in doc.ksa_account_rows], [(advance.name, 1200), (None, 300)])
		doc.submit()
		advance.reload()
		self.assertEqual((advance.return_amount, advance.status, self.owes(self.advances)), (1200, "Returned", 0))
		doc.cancel()
		advance.reload()
		self.assertEqual((advance.return_amount, advance.status, self.owes(self.advances)), (0, "Paid", 1500))

	def test_with_the_salary_slip(self):
		"""More is owed than the award: the rest comes off the last salary."""
		from hrms.payroll.doctype.salary_structure.salary_structure import make_salary_slip

		self.book(self.advances, 18000)
		self.book(self.custody, -400)
		doc = self.gratuity(self.emp, **SLIP)
		doc = self.settle(doc, self.custody, 400)
		doc = self.settle(doc, self.advances, 18000)
		self.assertEqual((doc.ksa_from_salary, doc.amount, doc.ksa_pay_by), (2600, 0, "Salary Slip"))
		doc.submit()
		debts, credits = (frappe.db.get_single_value(SETTINGS, x) for x in ("debts_component", "credits_component"))
		made = frappe.get_all("Additional Salary", filters={"ref_docname": doc.name, "docstatus": 1}, fields=["salary_component", "amount"])
		self.assertEqual({x.salary_component: x.amount for x in made}, {HOUSING: 15000, debts: 18000, credits: 400})
		# each component got the account of its balance, so payroll and this entry meet on it
		for name, on in ((debts, self.advances), (credits, self.custody)):
			self.assertEqual(frappe.db.get_value("Salary Component Account", {"parent": name, "company": COMPANY}, "account"), on)
		self.assertEqual((self.owes(self.advances), self.owes(self.custody)), (0, 0))

		slip = make_salary_slip(STRUCTURE, employee=self.emp.name, posting_date=DAY)
		slip.update({"start_date": "2026-12-01", "end_date": DAY, "posting_date": DAY})
		slip.insert()
		self.assertEqual((slip.gross_pay, slip.total_deduction, slip.net_pay), (25400, 18000, 7400))

		slip.delete()
		doc.reload()
		doc.cancel()
		self.assertFalse(frappe.db.exists("Additional Salary", {"ref_docname": doc.name, "docstatus": 1}))
		self.assertEqual((self.owes(self.advances), self.owes(self.custody)), (18000, -400))

	def test_payroll_by_employee_needs_an_account_without_a_type(self):
		frappe.db.set_single_value("Payroll Settings", "process_payroll_accounting_entry_based_on_employee", 1)
		self.book(self.advances, 1000)
		doc = self.gratuity(self.emp, **SLIP)
		self.assertRaises(frappe.ValidationError, doc.submit)

	def test_the_screen_gets_the_balances_before_the_award(self):
		self.book(self.advances, 2000)
		frappe.db.set_value("Employee", self.emp.name, "relieving_date", None)
		found = final_account.get(self.emp.name)
		self.assertEqual([(r.account, r.balance, r.settle) for r in found["rows"]], [(self.advances, 2000, 0)])
		self.assertEqual([c["done"] for c in found["checks"]][:3], [False, True, False])  # last day, salary slip, leave

	def test_submit_is_opened_for_the_hr_manager(self):
		"""HRMS gives it to no role."""
		def closed():
			frappe.clear_cache(doctype="Gratuity")
			return ["Allow"] in [c["route"] for c in final_account.checks(self.emp.name)]

		frappe.db.delete("Custom DocPerm", {"parent": "Gratuity"})
		self.addCleanup(frappe.clear_cache, doctype="Gratuity")
		self.assertTrue(closed())
		final_account.allow_submit()
		self.assertFalse(closed())
		rights = {p.role: (p.submit, p.cancel) for p in frappe.get_meta("Gratuity").permissions}
		self.assertEqual((rights["HR Manager"], rights["HR User"]), ((1, 1), (0, 0)))
