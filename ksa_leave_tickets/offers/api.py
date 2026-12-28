"""What the form of the job offer asks for."""

import frappe
from frappe.utils import cint

from ksa_leave_tickets.contracts import CONTRACT
from ksa_leave_tickets.contracts.salary import breakdown
from ksa_leave_tickets.offers import OFFER, document

AMOUNT_FIELDS = ("amount_field", "amount_name", "amount", "paid_as")


def on_screen(values, ptype="read"):
	"""The draft as it is on the screen, saved or not. A submitted offer is read as it was submitted."""
	values = frappe.parse_json(values)
	if cint(values.get("docstatus")) or not (values.get("__islocal") or values.get("__unsaved")):
		doc = frappe.get_doc(OFFER, values.get("name"))
		doc.check_permission(ptype)
		return doc
	frappe.has_permission(OFFER, "create" if values.get("__islocal") else ptype, throw=True)
	return frappe.get_doc({**values, "doctype": OFFER})


@frappe.whitelist()
def screen(doc: str | dict):
	"""The amounts of the salary structure, the salary of a full month, and what the paper still needs."""
	offer = on_screen(doc)
	if not offer.company:
		return {}
	if offer.get("salary_structure"):
		frappe.has_permission("Salary Structure", doc=offer.salary_structure, throw=True)
	rows = document.amount_rows(offer) if offer.get("salary_structure") else []
	employee = hired(offer) if offer.docstatus == 1 else None
	return {
		"amounts": [{f: r.get(f) for f in AMOUNT_FIELDS} for r in rows],
		"salary": breakdown(document.as_contract(offer)) if offer.get("salary_structure") else None,
		"print": document.state(offer),
		"employee": employee,
		"contract": employee and frappe.db.get_value(CONTRACT, {"employee": employee, "docstatus": ("<", 2)}, "name"),
	}


def hired(offer):
	"""The employee HRMS made from this offer."""
	by_offer = {"job_offer": offer.name} if frappe.get_meta("Employee").has_field("job_offer") else {}
	by_applicant = {"job_applicant": offer.job_applicant} if offer.job_applicant else {}
	for filters in (by_offer, by_applicant):
		if filters and (name := frappe.db.get_value("Employee", filters, "name")):
			return name
	return None


@frappe.whitelist()
def starting_values(company: str):
	frappe.has_permission(OFFER, "create", throw=True)
	frappe.has_permission("Company", "read", company, throw=True)
	return document.starting_values(company)


@frappe.whitelist()
def fill_in(doc: str | dict, values: str | dict):
	"""From the dialog of what is missing: ``values`` by the DocType they belong to."""
	document.fill(on_screen(doc, "write"), frappe.parse_json(values))
