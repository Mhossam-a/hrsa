"""The employer share of a month as a draft Journal Entry, by cost center."""

import frappe
from frappe import _
from frappe.utils import flt, get_first_day, get_last_day, getdate

from ksa_leave_tickets.insurance.monthly import month_rows

ENTRY = "Journal Entry"
ROLES = ("HR Manager", "Accounts Manager", "System Manager")


def entry_of(company, month):
	return frappe.db.get_value(ENTRY, {"company": company, "ksa_gosi_month": get_first_day(month), "docstatus": ("<", 2)}, ["name", "docstatus"], as_dict=True)


def last_accounts(company):
	"""What was chosen last time for this company: (expense, payable)."""
	last = frappe.get_all(
		ENTRY, filters={"company": company, "ksa_gosi_month": ("is", "set"), "docstatus": ("<", 2)}, order_by="ksa_gosi_month desc", limit=1, pluck="name"
	)
	if not last:
		return None, None
	rows = frappe.get_all("Journal Entry Account", filters={"parent": last[0]}, fields=["account", "debit", "credit"], order_by="idx")
	return next((r.account for r in rows if flt(r.debit)), None), next((r.account for r in rows if flt(r.credit)), None)


@frappe.whitelist()
def prepare(company: str, month: str):
	frappe.only_for(ROLES)
	frappe.has_permission("Company", "read", company, throw=True)
	expense, payable = last_accounts(company)
	made = entry_of(company, month)
	rows = month_rows(month, company)
	return {
		"entry": made and made.name,
		"amount": flt(sum(r.employer_share for r in rows), 2),
		"employees": sum(1 for r in rows if r.employer_share),
		"problems": sum(r.blocked for r in rows),
		"currency": frappe.get_cached_value("Company", company, "default_currency"),
		"expense_account": expense,
		"payable_account": payable,
	}


@frappe.whitelist()
def create(company: str, month: str, expense_account: str, payable_account: str):
	frappe.only_for(ROLES)
	frappe.has_permission("Company", "read", company, throw=True)
	month = getdate(get_first_day(month))
	made = entry_of(company, month)
	if made:
		frappe.throw(_("The employer share of this month is already in {0}").format(frappe.utils.get_link_to_form(ENTRY, made.name)))
	for account, root in ((expense_account, "Expense"), (payable_account, "Liability")):
		about = frappe.db.get_value("Account", account, ["company", "root_type", "is_group", "account_type"], as_dict=True)
		if not about or about.company != company or about.is_group or about.root_type != root or about.account_type in ("Payable", "Receivable"):
			frappe.throw(_("Choose another account: {0} can't be used here").format(frappe.bold(account)))

	by_center = {}
	default = frappe.get_cached_value("Company", company, "cost_center")
	for row in month_rows(month, company):
		if row.employer_share:
			center = cost_center(row.employee, row.department) or default
			by_center[center] = by_center.get(center, 0) + row.employer_share
	if not by_center:
		frappe.throw(_("There is no employer share for this month."))
	doc = frappe.new_doc(ENTRY)
	doc.update(
		{
			"voucher_type": ENTRY,
			"company": company,
			"posting_date": get_last_day(month),
			"ksa_gosi_month": month,
			"user_remark": _("Social insurance (GOSI), employer share for {0}").format(month.strftime("%m/%Y")),
		}
	)
	for center, amount in sorted(by_center.items(), key=lambda x: str(x[0])):
		doc.append("accounts", {"account": expense_account, "cost_center": center, "debit_in_account_currency": flt(amount, 2)})
	doc.append(
		"accounts",
		{"account": payable_account, "cost_center": default, "credit_in_account_currency": flt(sum(flt(a, 2) for a in by_center.values()), 2)},
	)
	doc.flags.ignore_permissions = True  # HR prepares it; the accountant submits it
	doc.insert()
	return doc.name


def cost_center(employee, department):
	own = frappe.db.get_value("Employee", employee, "payroll_cost_center")
	return own or (department and frappe.get_cached_value("Department", department, "payroll_cost_center"))
