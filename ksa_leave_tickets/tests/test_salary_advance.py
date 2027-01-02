from unittest.mock import patch

import frappe

from ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_leave_salary_advance.ksa_leave_salary_advance import (
	create_for_leave,
	create_from_leave,
	get_plan,
	payable_account_type,
	wrong_payable_accounts,
)
from ksa_leave_tickets.tests.test_contracts import make_contract
from ksa_leave_tickets.tests.utils import (
	ANNUAL,
	COMPANY,
	LWP,
	BaseTestCase,
	assign_salary,
	ensure_basics,
	ensure_structure,
	make_employee,
	make_leave,
)

ADV = "KSA Leave Salary Advance"
ADVANCE = "ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_leave_salary_advance.ksa_leave_salary_advance"


def allocate(employee, days=21):
	doc = frappe.get_doc(
		{
			"doctype": "Leave Allocation",
			"employee": employee,
			"leave_type": ANNUAL,
			"from_date": "2026-01-01",
			"to_date": "2026-12-31",
			"new_leaves_allocated": days,
		}
	).insert()
	doc.submit()


def company_payroll(employees, start="2026-11-01", end="2026-11-30"):
	return frappe.get_doc(
		{
			"doctype": "Payroll Entry",
			"company": COMPANY,
			"posting_date": end,
			"payroll_frequency": "Monthly",
			"start_date": start,
			"end_date": end,
			"currency": "SAR",
			"exchange_rate": 1,
			"payroll_payable_account": frappe.get_cached_value("Company", COMPANY, "default_payroll_payable_account"),
			"cost_center": frappe.get_cached_value("Company", COMPANY, "cost_center"),
			"employees": [{"employee": e} for e in employees],
		}
	).insert()


class TestSalaryAdvance(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()
		ensure_structure()

	def setUp(self):
		frappe.set_user("Administrator")
		# HRMS commits after creating salary slips; keep every test inside its own rollback
		self.no_commit = patch.object(frappe.db, "commit", lambda *a, **k: None)
		self.no_commit.start()
		frappe.db.savepoint("ksa_adv_test")
		frappe.db.set_single_value(
			"Payroll Settings", {"payroll_based_on": "Leave", "consider_unmarked_attendance_as": "Present"}
		)
		self.emp = make_employee("2024-01-01")
		assign_salary(self.emp.name, base=9000)
		allocate(self.emp.name)
		self.leave = make_leave(self.emp.name, "2026-11-10", "2026-11-25", leave_type=ANNUAL)

	def tearDown(self):
		frappe.db.rollback(save_point="ksa_adv_test")
		self.no_commit.stop()

	def advance(self):
		out = create_from_leave(self.leave.name, "2026-11-15")
		return frappe.get_doc(ADV, out["advance"]), frappe.get_doc("Payroll Entry", out["payroll_entry"])

	def test_creates_a_single_employee_payroll_for_the_month(self):
		adv, entry = self.advance()
		self.assertEqual((str(adv.start_date), str(adv.end_date)), ("2026-11-01", "2026-11-30"))
		self.assertEqual(adv.status, "Payroll Entry Created")
		self.assertEqual(entry.docstatus, 0)
		self.assertEqual([r.employee for r in entry.employees], [self.emp.name])
		self.assertEqual((str(entry.start_date), str(entry.end_date), entry.validate_attendance), ("2026-11-01", "2026-11-30", 0))

		entry.submit()  # HRMS creates the salary slip
		adv.reload()
		self.assertEqual(adv.status, "Salary Slip Created")
		slip = frappe.get_doc("Salary Slip", adv.salary_slip)
		self.assertEqual((slip.employee, str(slip.start_date), str(slip.end_date)), (self.emp.name, "2026-11-01", "2026-11-30"))
		self.assertEqual(slip.net_pay, 9000)  # annual leave is paid: full month
		self.assertEqual(adv.net_pay, 9000)

		slip.submit()
		self.assertEqual(frappe.db.get_value(ADV, adv.name, "status"), "Salary Slip Submitted")

	def test_company_payroll_skips_the_advanced_employee(self):
		other = make_employee("2024-01-01")
		assign_salary(other.name, base=7000)
		self.advance()
		entry = company_payroll([self.emp.name, other.name])
		self.assertEqual([r.employee for r in entry.employees], [other.name])
		self.assertEqual(entry.number_of_employees, 1)

	def test_one_advance_per_month(self):
		self.advance()
		with self.assertRaises(frappe.ValidationError):
			create_from_leave(self.leave.name, "2026-11-01")

	def test_month_must_touch_the_leave(self):
		with self.assertRaises(frappe.ValidationError):
			create_from_leave(self.leave.name, "2026-10-01")

	def test_unpaid_leave_has_no_salary_to_advance(self):
		lwp = make_leave(self.emp.name, "2026-10-05", "2026-10-08", leave_type=LWP)
		with self.assertRaises(frappe.ValidationError):
			create_from_leave(lwp.name, "2026-10-01")

	def test_attendance_payroll_with_unmarked_absent_is_refused(self):
		frappe.db.set_single_value(
			"Payroll Settings", {"payroll_based_on": "Attendance", "consider_unmarked_attendance_as": "Absent"}
		)
		with self.assertRaises(frappe.ValidationError):
			create_from_leave(self.leave.name, "2026-11-01")

	def test_existing_slip_blocks_the_advance(self):
		entry = company_payroll([self.emp.name])
		entry.submit()  # regular payroll already made the November slip
		with self.assertRaises(frappe.ValidationError):
			create_from_leave(self.leave.name, "2026-11-01")

	def test_cancel_before_payroll_removes_the_draft_entry(self):
		adv, entry = self.advance()
		adv.cancel()
		self.assertFalse(frappe.db.exists("Payroll Entry", entry.name))
		self.assertEqual(frappe.db.get_value(ADV, adv.name, "status"), "Cancelled")

	def test_cancel_after_slips_needs_the_payroll_cancelled_first(self):
		adv, entry = self.advance()
		entry.submit()
		adv.reload()
		with self.assertRaises(frappe.ValidationError):
			adv.cancel()
		entry.reload()
		entry.cancel()  # HRMS removes the slips; the advance is marked
		self.assertEqual(frappe.db.get_value(ADV, adv.name, "status"), "Payroll Cancelled")
		create_from_leave(self.leave.name, "2026-11-01")  # the month is free again

	def payable(self, **values):
		"""The payroll payable account of the company, with these values."""
		account = frappe.db.get_value("Company", COMPANY, "default_payroll_payable_account")
		if values:
			frappe.db.set_value("Account", account, values)
		return account

	def test_the_type_of_the_payable_account_is_the_one_hrms_accepts(self):
		"""HRMS itself is asked, so a version with another rule shows here."""
		_adv, entry = self.advance()
		for kind in ("Payable", "", None, "Receivable", "Current Liability"):
			account = self.payable(account_type=kind)
			try:
				entry.validate_payroll_payable_account()
				accepted = True
			except frappe.ValidationError:
				accepted = False
			self.assertEqual(wrong_payable_accounts([account]), [] if accepted else [account], kind)
			self.assertEqual(accepted, (kind or "") == payable_account_type(), kind)
		self.assertEqual(wrong_payable_accounts([]), [])

	def test_a_payable_account_of_the_wrong_type_is_refused_early(self):
		before = frappe.db.count(ADV), frappe.db.count("Payroll Entry")
		for wanted, wrong, said in (("Payable", "", "must be Payable"), ("", "Payable", "must be empty")):  # HRMS 16, HRMS 15
			account = self.payable(account_type=wrong)
			with patch(f"{ADVANCE}.payable_account_type", lambda wanted=wanted: wanted):
				with self.assertRaises(frappe.ValidationError) as refused:
					create_from_leave(self.leave.name, "2026-11-01")
				self.assertIn(said, str(refused.exception))
				self.assertIn(frappe.utils.get_link_to_form("Account", account), str(refused.exception))
				stops = get_plan(self.leave.name)[0]["stops"]
				self.assertIn(said, stops["Whole Month"])
				self.assertNotIn(said, stops["Leave Days Only"] or "")  # no payroll entry of its own
				self.payable(account_type=wanted)
				self.assertIsNone(get_plan(self.leave.name)[0]["stops"]["Whole Month"])
		self.assertEqual((frappe.db.count(ADV), frappe.db.count("Payroll Entry")), before)

	def test_the_account_of_the_salary_comes_before_the_one_of_the_company(self):
		"""The payroll is made on the account of the Salary Structure Assignment, so that one has to be right."""
		own = frappe.copy_doc(frappe.get_doc("Account", self.payable()))
		own.update({"account_name": "_KSA Own Payable", "account_type": payable_account_type()})
		own.insert()
		frappe.db.set_value("Salary Structure Assignment", {"employee": self.emp.name}, "payroll_payable_account", own.name)
		wrong = "" if payable_account_type() else "Payable"
		self.payable(account_type=wrong)
		_adv, entry = self.advance()
		self.assertEqual(entry.payroll_payable_account, own.name)
		entry.validate_payroll_payable_account()
		_adv.cancel()
		frappe.db.set_value("Account", own.name, "account_type", wrong)
		self.payable(account_type=payable_account_type())
		with self.assertRaisesRegex(frappe.ValidationError, own.name):
			create_from_leave(self.leave.name, "2026-11-01")

	def test_no_payable_account_at_all(self):
		frappe.db.set_value("Company", COMPANY, "default_payroll_payable_account", None)
		frappe.db.set_value("Salary Structure Assignment", {"employee": self.emp.name}, "payroll_payable_account", None)
		frappe.clear_document_cache("Company", COMPANY)
		self.addCleanup(frappe.clear_document_cache, "Company", COMPANY)
		with self.assertRaisesRegex(frappe.ValidationError, "Choose the Default Payroll Payable Account"):  # not its type
			create_from_leave(self.leave.name, "2026-11-01")

	def test_register_report(self):
		from ksa_leave_tickets.tests.test_reports import report

		adv, entry = self.advance()
		entry.submit()
		_c, rows = report("KSA Leave Salary Advance Register", employee=self.emp.name)
		self.assertEqual(len(rows), 1)
		self.assertEqual((rows[0].month, rows[0].status, rows[0].slips_for_month, rows[0].check), ("2026-11", "Salary Slip Created", 1, ""))


def component_account(component):
	"""The Leave Days Only components need an account for the company (asset account in real use)."""
	doc = frappe.get_doc("Salary Component", component)
	if not any(a.company == COMPANY for a in doc.accounts):
		account = frappe.db.get_value("Account", {"company": COMPANY, "is_group": 0, "root_type": "Asset"}, "name")
		doc.append("accounts", {"company": COMPANY, "account": account})
		doc.save()


def slip_rows(slip, component):
	return [(r.salary_component, r.amount) for t in (slip.earnings, slip.deductions) for r in t if r.salary_component == component]


class TestLeaveDaysOnly(BaseTestCase):
	"""Leave 15 Nov to 14 Dec, back on 15 Dec: November whole month early, December's 14 leave days
	paid with November's salary and taken back from December's."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()
		ensure_structure()

	def setUp(self):
		frappe.set_user("Administrator")
		self.no_commit = patch.object(frappe.db, "commit", lambda *a, **k: None)
		self.no_commit.start()
		self.clock = patch(f"{ADVANCE}.today", lambda: "2026-11-10")  # before the leave
		self.clock.start()
		frappe.db.savepoint("ksa_days_test")
		frappe.db.set_single_value(
			"Payroll Settings", {"payroll_based_on": "Leave", "consider_unmarked_attendance_as": "Present"}
		)
		from ksa_leave_tickets.setup.install import ensure_own_components

		ensure_own_components()
		self.settings = frappe.get_doc("KSA HR Settings")
		for c in (self.settings.advance_earning_component, self.settings.advance_recovery_component):
			component_account(c)
		self.emp = make_employee("2024-01-01")
		assign_salary(self.emp.name, base=9000)
		allocate(self.emp.name, days=30)
		self.leave = make_leave(self.emp.name, "2026-11-15", "2026-12-14", leave_type=ANNUAL)

	def tearDown(self):
		self.clock.stop()
		frappe.db.rollback(save_point="ksa_days_test")
		self.no_commit.stop()

	def plan(self, *rows):
		return create_for_leave(self.leave.name, [{"month": m, "advance_type": t} for m, t in rows])

	def test_whole_november_and_december_leave_days(self):
		plan = get_plan(self.leave.name)
		self.assertEqual([(p["month"], p["advance_type"]) for p in plan], [("2026-11-01", "Whole Month"), ("2026-12-01", "Leave Days Only")])
		self.assertEqual((plan[1]["days"], plan[1]["amount"], plan[1]["paid_with"]), (14, 4200, "2026-11-01"))
		made = self.plan(("2026-12-01", "Leave Days Only"), ("2026-11-01", "Whole Month"))
		self.assertEqual([m["advance_type"] for m in made], ["Whole Month", "Leave Days Only"])  # earliest first
		dec = frappe.get_doc(ADV, made[1]["advance"])
		self.assertEqual((dec.leave_days, dec.monthly_wage, dec.daily_wage, dec.amount), (14, 9000, 300, 4200))
		self.assertEqual((str(dec.paid_with_month), dec.status), ("2026-11-01", "Additional Salary Created"))
		paid = frappe.get_doc("Additional Salary", dec.earning_salary)
		back = frappe.get_doc("Additional Salary", dec.recovery_salary)
		self.assertEqual((paid.docstatus, paid.amount, str(paid.payroll_date)), (1, 4200, "2026-11-01"))
		self.assertEqual((back.docstatus, back.amount, str(back.payroll_date)), (1, 4200, "2026-12-01"))

		# November's own early payroll carries the 4,200
		entry = frappe.get_doc("Payroll Entry", made[0]["payroll_entry"])
		entry.submit()
		nov = frappe.get_doc("Salary Slip", {"payroll_entry": entry.name})
		self.assertEqual(slip_rows(nov, self.settings.advance_earning_component), [(self.settings.advance_earning_component, 4200)])

		# December: the regular payroll keeps the employee and takes the 4,200 back
		dec_entry = company_payroll([self.emp.name], "2026-12-01", "2026-12-31")
		self.assertEqual([r.employee for r in dec_entry.employees], [self.emp.name])
		dec_entry.submit()
		dec_slip = frappe.get_doc("Salary Slip", {"payroll_entry": dec_entry.name})
		self.assertEqual(slip_rows(dec_slip, self.settings.advance_recovery_component), [(self.settings.advance_recovery_component, 4200)])

	def test_draft_slip_picks_up_the_amount(self):
		made = self.plan(("2026-11-01", "Whole Month"))
		entry = frappe.get_doc("Payroll Entry", made[0]["payroll_entry"])
		entry.create_salary_slips()
		nov = frappe.get_doc("Salary Slip", {"payroll_entry": entry.name})
		self.assertEqual(slip_rows(nov, self.settings.advance_earning_component), [])
		dec = frappe.get_doc(ADV, create_from_leave(self.leave.name, "2026-12-01", "Leave Days Only")["advance"])
		nov.reload()
		self.assertEqual(slip_rows(nov, self.settings.advance_earning_component), [(self.settings.advance_earning_component, 4200)])
		dec.cancel()  # cancels both Additional Salaries and takes the row out of the draft slip
		nov.reload()
		self.assertEqual(slip_rows(nov, self.settings.advance_earning_component), [])
		self.assertEqual(frappe.db.get_value("Additional Salary", dec.earning_salary, "docstatus"), 2)
		self.assertEqual(frappe.db.get_value(ADV, dec.name, "status"), "Cancelled")

	def test_refused_when_the_earlier_salary_is_paid(self):
		entry = company_payroll([self.emp.name])
		entry.submit()
		frappe.get_doc("Salary Slip", {"payroll_entry": entry.name}).submit()  # November already paid
		with self.assertRaises(frappe.ValidationError):
			create_from_leave(self.leave.name, "2026-12-01", "Leave Days Only")

	def test_one_advance_per_month_whatever_the_type(self):
		create_from_leave(self.leave.name, "2026-12-01", "Leave Days Only")
		with self.assertRaises(frappe.ValidationError):
			create_from_leave(self.leave.name, "2026-12-01", "Whole Month")

	def test_cancel_blocked_after_the_slip_is_paid(self):
		made = self.plan(("2026-11-01", "Whole Month"), ("2026-12-01", "Leave Days Only"))
		frappe.get_doc("Payroll Entry", made[0]["payroll_entry"]).submit()
		nov = frappe.get_doc("Salary Slip", {"employee": self.emp.name, "start_date": "2026-11-01"})
		nov.submit()
		dec = frappe.get_doc(ADV, made[1]["advance"])
		with self.assertRaises(frappe.ValidationError):
			dec.cancel()

	def test_component_without_account_is_refused(self):
		comp = frappe.get_doc("Salary Component", self.settings.advance_recovery_component)
		comp.set("accounts", [])
		comp.save()
		with self.assertRaises(frappe.ValidationError):
			create_from_leave(self.leave.name, "2026-12-01", "Leave Days Only")

	def test_the_plan_says_what_is_missing(self):
		def stops():
			return [p["stops"] for p in get_plan(self.leave.name)]

		self.assertEqual(stops(), [{"Whole Month": None, "Leave Days Only": None}] * 2)
		comp = frappe.get_doc("Salary Component", self.settings.advance_recovery_component)
		comp.set("accounts", [])
		comp.save()
		before = list(frappe.local.message_log)
		plan = get_plan(self.leave.name)
		self.assertEqual([p["advance_type"] for p in plan], ["Whole Month", "Whole Month"])  # what can still be done
		self.assertIn("has no account", plan[1]["stops"]["Leave Days Only"])
		self.assertEqual(frappe.local.message_log, before)  # told in the dialog only

		company = frappe.db.get_value("Employee", self.emp.name, "company")
		frappe.db.set_value("Company", company, "default_payroll_payable_account", None)
		frappe.db.set_value("Salary Structure Assignment", {"employee": self.emp.name}, "payroll_payable_account", None)
		frappe.clear_document_cache("Company", company)
		self.assertIn("Default Payroll Payable Account", stops()[0]["Whole Month"])
		self.assertEqual([p["advance_type"] for p in get_plan(self.leave.name)], ["", ""])
		with self.assertRaisesRegex(frappe.ValidationError, "Default Payroll Payable Account"):
			create_from_leave(self.leave.name, "2026-11-01", "Whole Month")
		frappe.clear_document_cache("Company", company)

	def test_a_salary_that_was_never_entered(self):
		emp = make_employee("2024-01-01")
		allocate(emp.name, days=30)
		leave = make_leave(emp.name, "2026-12-01", "2026-12-27", leave_type=ANNUAL)
		plan = get_plan(leave.name)
		self.assertEqual((plan[0]["amount"], plan[0]["advance_type"]), (0, ""))
		for kind in ("Whole Month", "Leave Days Only"):
			self.assertIn("No salary is entered", plan[0]["stops"][kind])
			self.assertIn("a new employment contract", plan[0]["stops"][kind])
			with self.assertRaisesRegex(frappe.ValidationError, "No salary is entered"):
				create_from_leave(leave.name, "2026-12-01", kind)
		contract = make_contract(emp.name, start_date="2026-01-01", end_date="2027-12-31")  # for something else than the salary
		said = get_plan(leave.name)[0]["stops"]["Whole Month"]
		self.assertIn("Change Terms", said)
		self.assertIn(contract.name, said)
		assign_salary(emp.name, base=9000)
		self.assertEqual(get_plan(leave.name)[0]["stops"], {"Whole Month": None, "Leave Days Only": None})

	def test_after_payday_the_whole_month(self):
		"""Nothing can be added to the salary of last month when this month's is already due."""
		self.set_rules(payday=20)
		self.assertEqual([p["advance_type"] for p in get_plan(self.leave.name)], ["Whole Month", "Leave Days Only"])
		with patch(f"{ADVANCE}.today", lambda: "2026-12-21"):
			self.assertEqual([p["advance_type"] for p in get_plan(self.leave.name)], ["Whole Month", "Whole Month"])

	def set_rules(self, **values):
		for field, value in values.items():
			frappe.db.set_single_value("KSA HR Settings", field, value)
		frappe.clear_document_cache("KSA HR Settings", "KSA HR Settings")

	def test_payday_decides_the_plan(self):
		self.set_rules(payday=10)  # away on 10 December, not on 10 November
		self.assertEqual([p["advance_type"] for p in get_plan(self.leave.name)], ["Leave Days Only", "Whole Month"])
		self.set_rules(payday=31)  # past the end of November: its last day
		self.assertEqual([p["payday"] for p in get_plan(self.leave.name)], ["2026-11-30", "2026-12-31"])

	def test_plan_leaves_out_months_already_advanced(self):
		self.plan(("2026-11-01", "Whole Month"))
		self.assertEqual([p["month"] for p in get_plan(self.leave.name)], ["2026-12-01"])

	def test_days_in_month_setting(self):
		self.set_rules(wage_days_in_month=28)
		self.assertEqual(get_plan(self.leave.name)[1]["amount"], 4500)  # 9000 x 14 / 28

	# ------------------------------------------------------------- made when the leave is approved

	def approve(self, from_date="2026-09-01", to_date="2026-09-20", leave_type=ANNUAL, asks=0):
		if frappe.db.get_value("Leave Application", self.leave.name, "docstatus") == 1:
			frappe.get_doc("Leave Application", self.leave.name).cancel()  # gives its days back
		doc = frappe.get_doc(
			{
				"doctype": "Leave Application",
				"employee": self.emp.name,
				"leave_type": leave_type,
				"from_date": from_date,
				"to_date": to_date,
				"posting_date": from_date,
				"company": COMPANY,
				"status": "Approved",
				"ksa_pay_salary_in_advance": asks,
			}
		).insert()
		doc.submit()
		return doc, frappe.get_all(ADV, filters={"leave_application": doc.name}, fields=["advance_type", "amount", "docstatus"])

	def test_by_hand_makes_nothing(self):
		self.set_rules(advance_on_approval="By Hand")
		self.assertEqual(self.approve(asks=1)[1], [])

	def test_made_when_the_employee_asks(self):
		self.set_rules(advance_on_approval="When the Employee Asks")
		self.assertEqual(self.approve("2026-07-01", "2026-07-03")[1], [])
		made = self.approve(asks=1)[1]  # back before payday: 20 days x 300
		self.assertEqual([(m.advance_type, m.amount, m.docstatus) for m in made], [("Leave Days Only", 6000, 1)])

	def test_every_annual_leave_from_a_length(self):
		self.set_rules(advance_on_approval="Every Annual Leave", advance_min_leave_days=10, annual_leave_type=ANNUAL)
		self.assertEqual(self.approve("2026-07-01", "2026-07-03")[1], [])
		self.assertEqual(self.approve("2026-08-01", "2026-08-20", leave_type=LWP)[1], [])
		self.assertEqual(len(self.approve()[1]), 1)

	def test_a_problem_does_not_stop_the_approval(self):
		self.set_rules(
			advance_on_approval="Every Annual Leave", advance_recovery_component=None, annual_leave_type=ANNUAL
		)
		leave, made = self.approve()
		self.assertEqual((leave.docstatus, made), (1, []))
		self.assertTrue(
			frappe.db.exists("Comment", {"reference_name": leave.name, "content": ("like", "%salary in advance was not created%")})
		)
