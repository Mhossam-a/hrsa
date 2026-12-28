"""Before HRMS saves a job offer, and the calculation of HRMS 16 with the amounts of the table."""

import frappe
from frappe import _
from frappe.utils import flt, getdate

from ksa_leave_tickets.contracts import ALONE, FAMILY, OPEN
from ksa_leave_tickets.contracts import current as now
from ksa_leave_tickets.offers import OFFER, document


def validate(doc, method=None):
	drop_unused(doc)
	if doc.get("offer_valid_till") and getdate(doc.offer_valid_till) < getdate(doc.offer_date):
		frappe.throw(_("The offer can't end before its own date."))
	if not doc.get("salary_structure"):
		doc.set("ksa_salary_amounts", [])
		return
	doc.set("ksa_salary_amounts", document.amount_rows(doc))
	if doc.meta.get_field("currency").get("is_custom_field"):
		doc.currency = frappe.get_cached_value("Salary Structure", doc.salary_structure, "currency")
	if extra_amounts(doc) and doc.meta.has_field("ctc_breakup"):
		put(doc, compute(doc))


def drop_unused(doc):
	"""Hidden fields must not keep a value the reader can't see."""
	if doc.get("ksa_contract_type") == OPEN:
		doc.ksa_contract_months = 0
	if doc.get("ksa_tickets_for") not in (FAMILY, ALONE):
		doc.ksa_ticket_policy = doc.ksa_ticket_destination = None
	doc.ksa_id_number = (doc.get("ksa_id_number") or "").strip() or None


# ------------------------------------------------------------------------------------- HRMS 16


def extra_amounts(offer) -> dict:
	"""The amounts of the table that the calculation of HRMS doesn't know."""
	known = {df.fieldname for df in frappe.get_meta(OFFER).fields}
	amounts = now.amounts_in(document.as_contract(offer), None)
	return {field: amount for field, amount in amounts.items() if field not in known and flt(amount)}


def compute(offer) -> dict:
	"""HRMS's own calculation. It gives the formulas the fields that the offer and the Salary Structure
	Assignment both have, so the amounts of the table are shown to it as fields of the offer."""
	from hrms.hr.doctype.job_offer.job_offer import compute_compensation

	amounts = extra_amounts(offer)
	fields = [*frappe.get_meta(OFFER).fields, *(frappe._dict(fieldname=f) for f in amounts)]
	return compute_compensation(frappe._dict(offer.as_dict(), **amounts, meta=frappe._dict(fields=fields)))


def put(offer, details):
	offer.update({"base": details["base"], "ctc": details["ctc"], "gross": details["gross"]})
	offer.set("ctc_breakup", details["components"])


@frappe.whitelist()
def get_compensation_details(offer: str | dict) -> dict:
	"""In place of HRMS's own (``override_whitelisted_methods``), for the same table on the screen."""
	frappe.has_permission(OFFER, throw=True)
	offer = frappe.get_doc({**frappe.parse_json(offer), "doctype": OFFER})
	if offer.salary_structure:
		frappe.has_permission("Salary Structure", doc=offer.salary_structure, throw=True)
	return compute(offer)
