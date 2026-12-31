"""Small fixtures shared by the integration tests. Everything is created inside the test
transaction and rolled back afterwards."""

from contextlib import contextmanager
from datetime import date

import frappe
from frappe.utils import getdate

COMPANY = "_KSA Test Co"
ANNUAL = "_KSA Annual"
LWP = "_KSA Unpaid"
HOLIDAYS = "_KSA Holidays"

try:  # Frappe v16
	from frappe.tests import IntegrationTestCase as BaseTestCase
except ImportError:  # Frappe v15
	from frappe.tests.utils import FrappeTestCase as BaseTestCase


@contextmanager
def as_in_production():
	"""Frappe v15 skips ``only_for`` during tests; here the roles count."""
	before, frappe.flags.in_test, frappe.local.flags.in_test = frappe.flags.in_test, False, False
	try:
		yield
	finally:
		frappe.flags.in_test = frappe.local.flags.in_test = before


def ensure_company():
	if not frappe.db.exists("Gender", "Male"):  # a site that never ran the setup wizard
		frappe.get_doc({"doctype": "Gender", "gender": "Male"}).insert(ignore_permissions=True)
	if not frappe.db.exists("Company", COMPANY):
		frappe.get_doc(
			{
				"doctype": "Company",
				"company_name": COMPANY,
				"abbr": "_KTC",
				"default_currency": "SAR",
				"country": "Saudi Arabia",
				"create_chart_of_accounts_based_on": "Standard Template",
				"chart_of_accounts": "Standard",
			}
		).insert(ignore_permissions=True)
	if not frappe.db.exists("Holiday List", HOLIDAYS):
		frappe.get_doc(
			{
				"doctype": "Holiday List",
				"holiday_list_name": HOLIDAYS,
				"from_date": "2024-01-01",
				"to_date": "2028-12-31",
				"holidays": [{"holiday_date": "2026-09-23", "description": "National Day"}],
			}
		).insert(ignore_permissions=True)
	frappe.db.set_value("Company", COMPANY, "default_holiday_list", HOLIDAYS)
	if frappe.db.exists("DocType", "Holiday List Assignment") and not frappe.db.exists(
		"Holiday List Assignment", {"assigned_to": COMPANY, "docstatus": 1}
	):  # HRMS v16
		frappe.get_doc(
			{
				"doctype": "Holiday List Assignment",
				"applicable_for": "Company",
				"assigned_to": COMPANY,
				"holiday_list": HOLIDAYS,
				"from_date": "2024-01-01",
			}
		).insert(ignore_permissions=True).submit()
		payable = frappe.db.get_value("Company", COMPANY, "default_payroll_payable_account")
		frappe.db.set_value("Account", payable, "account_type", "Payable")  # v16 payroll insists on it


def ensure_leave_type(name, **values):
	if frappe.db.exists("Leave Type", name):
		doc = frappe.get_doc("Leave Type", name)
	else:
		doc = frappe.new_doc("Leave Type")
		doc.leave_type_name = name
	defaults = {
		"is_lwp": 0,
		"is_earned_leave": 0,
		"is_carry_forward": 0,
		"max_leaves_allowed": 0,
		"allow_negative": 0,
		"include_holiday": 1,
	}
	defaults.update(values)
	doc.update(defaults)
	doc.save(ignore_permissions=True)
	return doc


def ensure_basics():
	ensure_company()
	ensure_leave_type(ANNUAL, is_carry_forward=1)
	ensure_leave_type(LWP, is_lwp=1)
	frappe.db.set_single_value(
		"HR Settings",
		{"leave_approver_mandatory_in_leave_application": 0, "send_leave_notification": 0},
	)


_counter = [0]


def make_employee(joining="2024-01-01", **values):
	_counter[0] += 1
	doc = frappe.get_doc(
		{
			"doctype": "Employee",
			"first_name": f"KSA Test {frappe.generate_hash(length=6)}",
			"gender": "Male",
			"date_of_birth": "1990-01-01",
			"date_of_joining": joining,
			"company": COMPANY,
			"status": "Active",
			"holiday_list": HOLIDAYS,
		}
	)
	doc.update(values)
	doc.insert(ignore_permissions=True)
	return doc


def configure(**values):
	data = {
		"enabled": 1,
		"mode": "Live",
		"annual_leave_type": ANNUAL,
		"company": COMPANY,
		"start_month": "2026-01-01",
		"allocation_period": "Calendar Year",
		"accept_existing_allocations": 0,
		"days_before_threshold": 21,
		"days_after_threshold": 30,
		"threshold_years": 5,
		"unpaid_method": "Proportional",
		"unpaid_threshold_days": 0,
		"count_partial_pay_leave": 0,
		"count_absent_as_unpaid": 0,
		"recheck_months": 3,
		"accrual_timing": "End of the Month",
	}
	data.update(values)
	# The settings are one shared document. On a site that already posts accrual to another
	# leave type, the "don't switch leave type after posting" guard would refuse the test
	# setup, so switch it directly first. The test transaction is rolled back afterwards.
	frappe.db.set_single_value("KSA HR Settings", "annual_leave_type", data["annual_leave_type"])
	frappe.clear_document_cache("KSA HR Settings", "KSA HR Settings")
	settings = frappe.get_doc("KSA HR Settings")
	settings.update(data)
	settings.flags.ignore_permissions = True
	settings.save()
	frappe.clear_document_cache("KSA HR Settings", "KSA HR Settings")
	return settings


def make_leave(employee, from_date, to_date, leave_type=LWP, half_day=0, half_day_date=None):
	doc = frappe.get_doc(
		{
			"doctype": "Leave Application",
			"employee": employee,
			"leave_type": leave_type,
			"from_date": from_date,
			"to_date": to_date,
			"half_day": half_day,
			"half_day_date": half_day_date,
			"posting_date": from_date,
			"company": COMPANY,
			"status": "Approved",
		}
	)
	doc.insert(ignore_permissions=True)
	doc.submit()
	return doc


def allocations(employee, leave_type=ANNUAL):
	return frappe.get_all(
		"Leave Allocation",
		filters={"employee": employee, "leave_type": leave_type, "docstatus": 1},
		fields=["*"],
		order_by="from_date",
	)


def ledger_total(allocation):
	return frappe.db.sql(
		"""select ifnull(sum(leaves), 0) from `tabLeave Ledger Entry`
		where transaction_type = 'Leave Allocation' and transaction_name = %s and docstatus = 1 and is_expired = 0""",
		allocation,
	)[0][0]


def balance(employee, on, leave_type=ANNUAL):
	from hrms.hr.doctype.leave_application.leave_application import get_leave_balance_on

	# as the desk shows it on that day. HRMS puts the real day of today in place of an empty to_date, and on the
	# last day of an allocation it counts leaves after ``on`` too, when days were carried forward.
	return get_leave_balance_on(employee, leave_type, getdate(on), to_date=getdate(on))


def logs(employee, **filters):
	return frappe.get_all(
		"KSA Leave Accrual Log",
		filters={"employee": employee, **filters},
		fields=["*"],
		order_by="period_start, creation",
	)


def d(text):
	return date.fromisoformat(text)


# --------------------------------------------------------------------------- payroll

BASIC = "_KSA Basic"
TICKET_ALLOWANCE = "_KSA Ticket Allowance"
STRUCTURE = "_KSA Monthly"
WAGE = "_KSA Basic, Housing and Transport"


def ensure_component(name, abbr, **values):
	if not frappe.db.exists("Salary Component", name):
		frappe.get_doc(
			{
				"doctype": "Salary Component",
				"salary_component": name,
				"salary_component_abbr": abbr,
				"type": "Earning",
				"depends_on_payment_days": 1,
				**values,
			}
		).insert(ignore_permissions=True)


def ensure_structure():
	ensure_component(BASIC, "_KB")
	ensure_component(TICKET_ALLOWANCE, "_KTA", depends_on_payment_days=0)
	if frappe.db.exists("Salary Structure", STRUCTURE):
		return
	doc = frappe.get_doc(
		{
			"doctype": "Salary Structure",
			"name": STRUCTURE,
			"__newname": STRUCTURE,
			"company": COMPANY,
			"payroll_frequency": "Monthly",
			"currency": "SAR",
			"is_active": "Yes",
			"earnings": [
				{"salary_component": BASIC, "abbr": "_KB", "amount_based_on_formula": 1, "formula": "base"},
			],
		}
	)
	doc.insert(ignore_permissions=True)
	doc.submit()


def ensure_wage_structure():
	"""The three parts of a Saudi wage: with a basic of 5,000 the housing is 1,250 and the transport 500."""
	ensure_structure()
	if not frappe.db.exists("Salary Structure", WAGE):
		doc = frappe.copy_doc(frappe.get_doc("Salary Structure", STRUCTURE))
		doc.name = doc.__newname = WAGE
		doc.docstatus = 0
		for name, abbr, formula in (("_KSA Housing", "_KH", "base * 0.25"), ("_KSA Transport", "_KT", "base * 0.1")):
			ensure_component(name, abbr)
			doc.append("earnings", {"salary_component": name, "abbr": abbr, "amount_based_on_formula": 1, "formula": formula})
		doc.insert(ignore_permissions=True)
		doc.submit()
	return WAGE


def assign_salary(employee, base=9000, from_date="2025-01-01"):
	ensure_structure()
	doc = frappe.get_doc(
		{
			"doctype": "Salary Structure Assignment",
			"employee": employee,
			"salary_structure": STRUCTURE,
			"company": COMPANY,
			"from_date": from_date,
			"base": base,
			"currency": "SAR",
		}
	)
	doc.insert(ignore_permissions=True)
	doc.submit()
	return doc


# --------------------------------------------------------------------------- tickets

DESTINATION = "_KSA Cairo"


def ensure_ticket_policy(name="_KSA Staff Tickets", **values):
	if not frappe.db.exists("KSA Ticket Destination", DESTINATION):
		frappe.get_doc({"doctype": "KSA Ticket Destination", "destination_name": DESTINATION, "country": "Egypt"}).insert(
			ignore_permissions=True
		)
	if frappe.db.exists("KSA Ticket Policy", name):
		frappe.delete_doc("KSA Ticket Policy", name, ignore_permissions=True, force=True)
	data = {
		"doctype": "KSA Ticket Policy",
		"policy_name": name,
		"company": COMPANY,
		"cycle_years": 1,
		"validity_months": 12,
		"generate_from": "2025-01-01",
		"travel_class": "Economy",
		"covers_spouse": 1,
		"max_spouses": 1,
		"covers_children": 1,
		"max_children": 2,
		"child_max_age": 18,
		"requires_leave": 0,  # the leave rule has its own tests (test_ticket_leave.py)
		"fares": [
			{"destination": DESTINATION, "traveller_type": "Employee", "travel_class": "Economy", "fare": 2000},
			{"destination": DESTINATION, "traveller_type": "Spouse", "travel_class": "Economy", "fare": 2000},
			{"destination": DESTINATION, "traveller_type": "Child", "travel_class": "Economy", "fare": 1500},
		],
	}
	data.update(values)
	return frappe.get_doc(data).insert(ignore_permissions=True)


def make_ticket_employee(joining="2024-03-10", policy="_KSA Staff Tickets", dependents=None):
	deps = dependents if dependents is not None else [
		{"dependent_name": "Sara", "relation": "Spouse", "date_of_birth": "1992-05-01"},
		{"dependent_name": "Omar", "relation": "Child", "date_of_birth": "2021-02-01"},
		{"dependent_name": "Adam", "relation": "Child", "date_of_birth": "2005-01-01"},  # 21: too old
	]
	return make_employee(
		joining,
		ksa_ticket_policy=policy,
		ksa_ticket_destination=DESTINATION,
		ksa_dependents=deps,
	)
