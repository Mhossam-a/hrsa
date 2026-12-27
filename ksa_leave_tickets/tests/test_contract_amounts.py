"""Contracts and the salary: the amounts HR added to the Salary Structure Assignment, the first salary
of an employee hired before the system, and the month HRMS pays when a salary changes inside it. The
salary slips here are real ones, because the point is what HRMS does with the assignment."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import add_days, add_months, get_first_day, get_last_day, getdate, today

from ksa_leave_tickets.contracts import CONTRACT, plan
from ksa_leave_tickets.ksa_end_of_service import calculation as eosb
from ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_employment_contract import (
	ksa_employment_contract as screen,
)
from ksa_leave_tickets.tests.test_contracts import SSA, make_contract, renew, salaries
from ksa_leave_tickets.tests.utils import (
	BASIC,
	COMPANY,
	STRUCTURE,
	BaseTestCase,
	assign_salary,
	ensure_basics,
	ensure_component,
	ensure_structure,
	make_employee,
)

MONTH = getdate(get_first_day(today()))
MIDDLE = getdate(add_days(MONTH, 14))
HOUSING, TRANSPORT = "test_ksa_housing", "test_ksa_transport"
ALLOWANCES = "_KSA Allowances"
FIELDS = {
	SSA: [
		{"fieldname": HOUSING, "label": "Test Housing", "fieldtype": "Currency", "insert_after": "base"},
		{"fieldname": TRANSPORT, "label": "Test Transport", "fieldtype": "Currency", "insert_after": HOUSING},
		{"fieldname": "test_ksa_total", "label": "Test Total", "fieldtype": "Currency", "read_only": 1, "insert_after": TRANSPORT},
	]
}


def drop_fields():
	for f in FIELDS[SSA]:
		frappe.delete_doc("Custom Field", f"{SSA}-{f['fieldname']}", ignore_missing=True, force=True)
		if frappe.db.has_column(SSA, f["fieldname"]):
			frappe.db.sql_ddl(f"alter table `tab{SSA}` drop column `{f['fieldname']}`")
	frappe.clear_cache(doctype=SSA)


def ensure_allowances():
	"""Housing: the amount when it is typed, or 25% of the basic. Transport has no formula yet."""
	ensure_component("_KSA Housing", "_KH")
	if not frappe.db.exists("Salary Structure", ALLOWANCES):
		doc = frappe.copy_doc(frappe.get_doc("Salary Structure", STRUCTURE))
		doc.name = doc.__newname = ALLOWANCES
		doc.docstatus = 0
		doc.append(
			"earnings",
			{"salary_component": "_KSA Housing", "abbr": "_KH", "amount_based_on_formula": 1, "formula": f"{HOUSING} or base * 0.25"},
		)
		doc.insert()
		doc.submit()


def slip(employee, month=MONTH):
	doc = frappe.get_doc(
		{
			"doctype": "Salary Slip", "employee": employee, "company": COMPANY, "posting_date": get_last_day(month),
			"start_date": month, "end_date": get_last_day(month), "payroll_frequency": "Monthly", "currency": "SAR", "exchange_rate": 1,
		}
	)
	doc.insert()
	return doc


def rows(**amounts):
	return [{"amount_field": field, "amount_name": field, "amount": amount} for field, amount in amounts.items()]


class TestContractAmounts(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		create_custom_fields(FIELDS)
		ensure_basics()
		ensure_structure()
		ensure_allowances()

	@classmethod
	def tearDownClass(cls):
		frappe.db.rollback()
		drop_fields()
		super().tearDownClass()

	def amounts(self, employee):
		return frappe.get_all(SSA, {"employee": employee, "docstatus": 1}, [HOUSING, TRANSPORT, "base"], order_by="from_date", as_list=True)

	# ---------------------------------------------------------------------------- the amounts

	def test_the_contract_lists_the_fields_and_pays_them(self):
		emp = make_employee("2024-01-01").name
		listed = [(r["amount_field"], r["amount_name"], r["amount"]) for r in screen.prefill(emp)["salary_amounts"]]
		self.assertEqual(listed, [(HOUSING, "Test Housing", 0), (TRANSPORT, "Test Transport", 0)])  # not the read-only one

		doc = make_contract(emp, submit=False, salary_structure=ALLOWANCES, base=8000, salary_amounts=rows(**{HOUSING: 3000}))
		self.assertEqual([(r.amount_field, r.amount) for r in doc.salary_amounts], [(HOUSING, 3000), (TRANSPORT, 0)])
		self.assertIn("Test Housing", next(r.new for r in plan.build(doc).rows if r.part == "salary"))
		doc.submit()
		self.assertEqual(self.amounts(emp), ((3000, 0, 8000),))
		self.assertEqual(slip(emp).gross_pay, 11000)
		found, _errors = eosb.get_earnings([emp], {emp: MONTH}, [BASIC, "_KSA Housing"], COMPANY, MONTH, eosb.SOURCE_SSA)
		self.assertEqual(sum(found[emp]["components"].values()), 11000)

	def test_an_empty_amount_leaves_the_formula(self):
		emp = make_employee("2024-01-01").name
		make_contract(emp, salary_structure=ALLOWANCES, base=8000)
		self.assertEqual(slip(emp).gross_pay, 10000)

	def test_a_change_of_one_amount_is_a_new_salary(self):
		emp = make_employee("2024-01-01").name
		first = make_contract(emp, start_date=add_months(MONTH, -2), salary_structure=ALLOWANCES, base=8000, salary_amounts=rows(**{HOUSING: 3000, TRANSPORT: 500}))
		same = renew(emp, "Change of Terms", effective_from=MONTH, submit=False)
		self.assertEqual([r.action for r in plan.build(same).rows if r.part == "salary"], [""])
		same.salary_amounts[0].amount = 3500
		same.save()
		same.submit()
		self.assertEqual(self.amounts(emp), ((3000, 500, 8000), (3500, 500, 8000)))
		self.assertEqual(slip(emp).gross_pay, 11500)
		same.reload()
		frappe.delete_doc("Salary Slip", frappe.db.get_value("Salary Slip", {"employee": emp}), force=True)
		same.cancel()
		self.assertEqual(self.amounts(emp), ((3000, 500, 8000),))
		self.assertEqual(first.docstatus, 1)

	def test_an_amount_missing_from_the_contract_is_not_erased(self):
		"""A draft from before the field was added, or an import without the table."""
		emp = make_employee("2024-01-01").name
		make_contract(emp, start_date=add_months(MONTH, -2), salary_structure=ALLOWANCES, base=8000, salary_amounts=rows(**{HOUSING: 3000, TRANSPORT: 500}))
		renew(emp, "Change of Terms", effective_from=MONTH, base=9000, salary_amounts=[])
		self.assertEqual(self.amounts(emp)[-1], (3000, 500, 9000))
		doc = make_contract(make_employee("2024-01-01").name, submit=False, salary_amounts=rows(**{HOUSING: 10}))
		self.assertEqual(doc.salary_amounts, [])  # no salary in the contract

	def test_an_amount_no_formula_reads_is_said(self):
		emp = make_employee("2024-01-01").name
		doc = make_contract(emp, submit=False, salary_structure=ALLOWANCES, base=8000, salary_amounts=rows(**{HOUSING: 3000, TRANSPORT: 500}))
		notes = [n for n in plan.build(doc).notes if "not paid yet" in n]
		self.assertEqual(len(notes), 1)
		self.assertIn(TRANSPORT, notes[0])

	# --------------------------------------------------------------- the day the salary starts

	def test_first_salary_inside_a_month_can_be_paid(self):
		"""Hired before the system, and the contract is entered in the middle of a month."""
		emp = make_employee("2020-01-01").name
		doc = make_contract(emp, start_date=MONTH, effective_from=MIDDLE, salary_structure=STRUCTURE, base=8000)
		self.assertEqual([getdate(s.from_date) for s in salaries(emp)], [MONTH])
		self.assertEqual(slip(emp).gross_pay, 8000)
		self.assertEqual({getdate(r.from_date) for r in doc.changes if r.part == "salary"}, {MONTH})

		joined = getdate(add_days(MONTH, 4))
		new = make_employee(joined).name
		make_contract(new, start_date=joined, effective_from=MIDDLE, salary_structure=STRUCTURE, base=8000)
		self.assertEqual([getdate(s.from_date) for s in salaries(new)], [joined])
		self.assertGreater(slip(new).gross_pay, 0)

	def test_raise_inside_a_month_is_paid_from_the_next(self):
		emp = make_employee("2024-01-01").name
		assign_salary(emp, 5000)
		before = getdate(add_months(MONTH, -1))
		middle = getdate(add_days(before, 14))
		doc = make_contract(emp, submit=False, start_date=before, effective_from=middle, salary_structure=STRUCTURE, base=6000)
		built = plan.build(doc)
		self.assertEqual(built.problems, [])
		self.assertIn("old salary", " ".join(built.notes))
		doc.submit()
		self.assertEqual([getdate(s.from_date) for s in salaries(emp)][-1], middle)
		self.assertEqual((slip(emp, before).gross_pay, slip(emp).gross_pay), (5000, 6000))
		# the slip of the month of the change was paid on the old salary, so it doesn't stop the cancellation
		frappe.db.set_value("Salary Slip", {"employee": emp, "start_date": before}, "docstatus", 1)
		doc.reload()
		doc.cancel()
		self.assertEqual([s.base for s in salaries(emp)], [5000])

	def test_other_structure_inside_a_month_is_refused(self):
		emp = make_employee("2024-01-01").name
		assign_salary(emp, 5000)
		doc = make_contract(emp, submit=False, start_date=MONTH, effective_from=MIDDLE, salary_structure=ALLOWANCES, base=6000)
		self.assertIn("refuses the salary slip", " ".join(plan.build(doc).problems))
		self.assertRaises(frappe.ValidationError, doc.submit)
		doc.reload()
		doc.effective_from = MONTH
		self.assertEqual(plan.build(doc).problems, [])

	# ------------------------------------------------------------ only the contracts running now

	def test_importing_the_current_contracts_changes_only_the_dates(self):
		"""What a sheet holds for a running employee: the employee, the dates, and how often it was renewed."""
		emp = make_employee("2021-03-10", notice_number_of_days=30)
		assign_salary(emp.name, 7000)
		doc = make_contract(emp.name, start_date=getdate(add_months(MONTH, -3)), renewal_no=2, first_contract_start="2021-03-10")
		self.assertEqual([r.part for r in doc.changes], ["dates"])
		self.assertEqual((getdate(doc.first_contract_start), doc.renewal_no), (getdate("2021-03-10"), 2))
		self.assertEqual(len(salaries(emp.name)), 1)
		emp.reload()
		self.assertEqual(getdate(emp.date_of_joining), getdate("2021-03-10"))
		after = screen.prefill(emp.name)
		self.assertEqual((after["contract_action"], after["renewal_no"], after["base"]), ("Renewal", 3, 7000))
		self.assertTrue(frappe.get_meta(CONTRACT).allow_import)
