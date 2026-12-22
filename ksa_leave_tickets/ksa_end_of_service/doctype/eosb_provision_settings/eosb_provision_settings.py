# Copyright (c) 2026
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from ksa_leave_tickets.ksa_end_of_service import calculation as calc

ACCOUNT_FIELDS = (
	"default_expense_account",
	"default_provision_account",
	"leave_expense_account",
	"leave_provision_account",
	"opening_counter_account",
)


class EOSBProvisionSettings(Document):
	def validate(self):
		leave_post = calc.leave_mode(self) == calc.LEAVE_POST
		opening_post = calc.opening_mode(self) == calc.OPENING_POST
		seen = set()
		for row in self.company_accounts or []:
			if row.company in seen:
				frappe.throw(_("Row {0}: company {1} is listed more than once").format(row.idx, row.company))
			seen.add(row.company)

			for field in ACCOUNT_FIELDS:
				account = row.get(field)
				if not account:
					continue
				info = frappe.db.get_value("Account", account, ["company", "is_group"], as_dict=True)
				if not info or info.company != row.company:
					frappe.throw(_("Row {0}: account {1} does not belong to company {2}").format(row.idx, account, row.company))
				if info.is_group:
					frappe.throw(_("Row {0}: account {1} is a group account").format(row.idx, account))

			if bool(row.default_expense_account) != bool(row.default_provision_account):
				frappe.throw(
					_("Row {0}: set both the default EOSB expense account and the default EOSB provision account, or neither").format(
						row.idx
					)
				)
			if leave_post and not (row.leave_expense_account and row.leave_provision_account):
				frappe.throw(
					_("Row {0}: Leave Expense Account and Leave Provision Account are required because leave is set to Calculate and post").format(
						row.idx
					)
				)
			if opening_post and not row.opening_counter_account:
				frappe.throw(
					_("Row {0}: Opening Counter Account is required because the opening provision is set to Post entry").format(
						row.idx
					)
				)
