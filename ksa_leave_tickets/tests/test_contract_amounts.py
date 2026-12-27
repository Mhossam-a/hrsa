"""Contracts and the salary: the amounts HR added to the Salary Structure Assignment, the first salary
of an employee hired before the system, and the month HRMS pays when a salary changes inside it. The
salary slips here are real ones, because the point is what HRMS does with the assignment."""

from unittest.mock import patch

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import add_days, add_months, fmt_money, get_first_day, get_last_day, getdate, today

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
DEDUCTIONS = "_KSA Deductions"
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


def ensure_deductions():
	"""9.75% of the gross, as many structures write GOSI, and a fixed amount."""
	ensure_component("_KSA GOSI Formula", "_KGF", type="Deduction")
	ensure_component("_KSA Fixed Deduction", "_KFD", type="Deduction")
	if not frappe.db.exists("Salary Structure", DEDUCTIONS):
		doc = frappe.copy_doc(frappe.get_doc("Salary Structure", ALLOWANCES))
		doc.name = doc.__newname = DEDUCTIONS
		doc.docstatus = 0
		doc.append("deductions", {"salary_component": "_KSA GOSI Formula", "abbr": "_KGF", "amount_based_on_formula": 1, "formula": "gross_pay * 0.0975"})
		doc.append("deductions", {"salary_component": "_KSA Fixed Deduction", "abbr": "_KFD", "amount": 100})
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
		self.assertEqual(screen.prefill(emp)["salary_amounts"], [])  # no salary structure yet, so nothing to type

		doc = make_contract(emp, submit=False, salary_structure=ALLOWANCES, base=8000, salary_amounts=rows(**{HOUSING: 3000}))
		self.assertEqual([(r.amount_field, r.amount) for r in doc.salary_amounts], [("base", 8000), (HOUSING, 3000)])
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
		self.assertEqual([r.amount_field for r in same.salary_amounts], ["base", HOUSING, TRANSPORT])
		same.salary_amounts[1].amount = 3500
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

	# ------------------------------------------------------------- one table, by the structure

	def on_screen(self, employee, **values):
		data = {"employee": employee, "contract_type": "Fixed Term", "start_date": str(MONTH), "end_date": str(add_months(MONTH, 12)), **values}
		return screen.preview(data)

	def test_the_rows_follow_the_salary_structure(self):
		emp = make_employee("2024-01-01").name
		fields = lambda out: [(r["amount_field"], r["amount"]) for r in out["amounts"]]  # noqa: E731
		out = self.on_screen(emp, salary_structure=ALLOWANCES, base=8000, salary_amounts=rows(**{HOUSING: 3000}))
		self.assertEqual(fields(out), [("base", 8000), (HOUSING, 3000)])
		self.assertEqual([x["field"] for x in out["salary"]["not_read"]], [TRANSPORT])  # said under the table
		out = self.on_screen(emp, salary_structure=STRUCTURE, base=8000, salary_amounts=rows(**{HOUSING: 0}))
		self.assertEqual(fields(out), [("base", 8000)])
		# money in a field nothing reads is not hidden
		out = self.on_screen(emp, salary_structure=STRUCTURE, base=8000, variable=100, salary_amounts=rows(**{TRANSPORT: 500}))
		self.assertEqual(fields(out), [("base", 8000), ("variable", 100), (TRANSPORT, 500)])
		self.assertEqual(self.on_screen(emp)["amounts"], [])

	def test_earnings_and_deductions_are_those_of_the_salary_slip(self):
		ensure_deductions()
		emp = make_employee("2024-01-01").name
		values = {"salary_structure": DEDUCTIONS, "base": 8000, "salary_amounts": rows(**{HOUSING: 2000})}
		shown = self.on_screen(emp, **values)["salary"]
		self.assertEqual(shown["error"], "")
		doc = make_contract(emp, **values)
		paid = slip(emp)
		self.assertEqual((paid.gross_pay, paid.total_deduction, paid.net_pay), (10000, 975 + 100, 8925))
		money = lambda amount: fmt_money(amount, currency="SAR")  # noqa: E731
		self.assertEqual([x["amount"] for x in shown["earnings"]], [money(r.amount) for r in paid.earnings])
		self.assertEqual([x["amount"] for x in shown["deductions"]], [money(r.amount) for r in paid.deductions])
		self.assertEqual((shown["gross"], shown["deducted"], shown["net"]), (money(10000), money(1075), money(8925)))
		self.assertEqual(screen.result(doc.name)["salary"], shown)

	def test_a_component_outside_the_total_is_shown_and_not_deducted(self):
		ensure_component("_KSA GOSI Company", "_KGC", type="Deduction", do_not_include_in_total=1, do_not_include_in_accounts=1)
		name = "_KSA Shown Only"
		doc = frappe.copy_doc(frappe.get_doc("Salary Structure", ALLOWANCES))
		doc.update({"name": name, "__newname": name, "docstatus": 0})
		doc.append("deductions", {"salary_component": "_KSA GOSI Company", "abbr": "_KGC", "amount_based_on_formula": 1, "formula": "gross_pay * 0.02", "do_not_include_in_total": 1, "do_not_include_in_accounts": 1})
		doc.insert()
		doc.submit()
		emp = make_employee("2024-01-01").name
		shown = self.on_screen(emp, salary_structure=name, base=8000, salary_amounts=rows(**{HOUSING: 2000}))["salary"]
		money = lambda amount: fmt_money(amount, currency="SAR")  # noqa: E731
		self.assertEqual([(x["amount"], x["outside"]) for x in shown["deductions"]], [(money(200), 1)])
		self.assertEqual((shown["deducted"], shown["net"]), (money(0), money(10000)))

	def test_the_automatic_insurance_is_shown_on_its_components(self):
		from ksa_leave_tickets.insurance import AUTOMATIC

		ensure_component("_KSA GOSI Share", "_KGS", type="Deduction")
		emp = make_employee("2024-01-01").name
		frappe.db.set_value("Employee", emp, "ksa_nationality_group", "Saudi")
		settings = frappe.get_doc("KSA HR Settings")
		settings.update({"gosi_deduct": AUTOMATIC, "gosi_component": "_KSA GOSI Share"})
		values = {"salary_structure": ALLOWANCES, "base": 8000, "salary_amounts": rows(**{HOUSING: 2000})}
		for wanted, due in (([BASIC], 780), ([BASIC, "_KSA Housing"], 975)):
			settings.set("gosi_components", [{"salary_component": c} for c in wanted])
			with patch("ksa_leave_tickets.insurance.calc.get_settings", return_value=settings):
				line = self.on_screen(emp, **values)["salary"]["deductions"][-1]
			self.assertEqual((line["gosi"], line["amount"]), (1, fmt_money(due, currency="SAR")))

	def test_a_wrong_formula_is_said_and_stops_nothing(self):
		emp = make_employee("2024-01-01").name
		with patch("ksa_leave_tickets.ksa_end_of_service.calculation._safe_eval", side_effect=NameError("housng")):
			out = self.on_screen(emp, salary_structure=ALLOWANCES, base=8000)
		self.assertIn("housng", out["salary"]["error"])
		self.assertTrue(out["rows"])

	def test_a_month_without_a_fiscal_year_is_calculated_quietly(self):
		emp = make_employee("2024-01-01").name
		frappe.clear_messages()
		out = self.on_screen(emp, start_date="2091-01-01", end_date="2091-12-31", salary_structure=ALLOWANCES, base=8000)
		self.assertEqual(out["salary"]["gross"], fmt_money(10000, currency="SAR"))
		self.assertEqual(frappe.get_message_log(), [])

	def test_older_contracts_get_the_basic_in_the_table(self):
		from ksa_leave_tickets.patches import contract_salary_table

		doc = make_contract(make_employee("2024-01-01").name, salary_structure=ALLOWANCES, base=8000, variable=50, salary_amounts=rows(**{HOUSING: 3000}))
		frappe.db.delete("KSA Contract Salary Amount", {"parent": doc.name, "amount_field": ("in", ["base", "variable"])})
		frappe.db.set_value("KSA Contract Salary Amount", {"parent": doc.name}, "idx", 1)
		for _again in range(2):
			contract_salary_table.execute()
			doc.reload()
			self.assertEqual(
				[(r.idx, r.amount_field, r.amount, r.docstatus) for r in doc.salary_amounts],
				[(1, "base", 8000, 1), (2, "variable", 50, 1), (3, HOUSING, 3000, 1)],
			)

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
