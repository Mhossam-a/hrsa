"""The basic and the variable moved into the salary table of the contract: add their rows to the
contracts made before, so a submitted one still shows them."""

import frappe
from frappe import _
from frappe.utils import flt

CONTRACT, ROW = "KSA Employment Contract", "KSA Contract Salary Amount"


def execute():
	have = set(frappe.get_all(ROW, filters={"parenttype": CONTRACT, "amount_field": "base"}, pluck="parent"))
	contracts = frappe.get_all(
		CONTRACT, filters={"salary_structure": ("is", "set")}, fields=["name", "base", "variable", "docstatus"]
	)
	for doc in contracts:
		if doc.name in have:
			continue
		new = [("base", _("Basic Salary (Base)"), doc.base)]
		if flt(doc.variable):
			new.append(("variable", _("Variable"), doc.variable))
		for row in frappe.get_all(ROW, filters={"parenttype": CONTRACT, "parent": doc.name}, fields=["name", "idx"]):
			frappe.db.set_value(ROW, row.name, "idx", row.idx + len(new), update_modified=False)
		for idx, (field, label, amount) in enumerate(new, 1):
			frappe.get_doc(
				{
					"doctype": ROW,
					"parenttype": CONTRACT,
					"parentfield": "salary_amounts",
					"parent": doc.name,
					"idx": idx,
					"docstatus": doc.docstatus,
					"amount_field": field,
					"amount_name": label,
					"amount": flt(amount),
				}
			).db_insert()
