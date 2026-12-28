"""The company on the printed contract and the printed job offer: the first party. Its details are in
KSA HR Settings, because the Company of ERPNext has no place for most of them."""

import re

import frappe
from frappe import _

from ksa_leave_tickets.printing import both, sides

SETTINGS = "KSA HR Settings"
COMPANY = "KSA Company Details"


def company_of(name):
	"""The row of the company in the settings, over what is on the Company itself."""
	about = frappe.get_cached_doc("Company", name)
	row = row_of(frappe.get_cached_doc(SETTINGS), name)
	out = frappe._dict(row.as_dict() if row else {})
	out.names = sides(out.name_ar, out.name_en, about.company_name)
	out.kind = both(out.establishment_type)
	out.phone = out.phone or about.phone_no
	out.email = out.email or about.email
	return out


def row_of(settings, name):
	return next((r for r in settings.get("contract_companies") or [] if r.company == name), None)


def can_fill() -> bool:
	# not ``settings.has_permission``: that one shows whoever has no access a message about it
	allowed = frappe.has_permission(SETTINGS, "write")
	return bool(allowed and frappe.get_cached_doc(SETTINGS).has_permlevel_access_to("contract_companies", permission_type="write"))


def fill(name, values):
	"""What HR typed in the dialog of a contract or a job offer."""
	if not can_fill():
		frappe.throw(_("Only an HR Manager can change the company details."), frappe.PermissionError)
	settings = frappe.get_doc(SETTINGS)
	row = row_of(settings, name) or settings.append("contract_companies", {"company": name})
	row.update({f: v for f, v in values.items() if f != "company" and row.meta.has_field(f)})
	settings.save()


def validate(settings):
	seen = set()
	for row in settings.get("contract_companies") or []:
		if row.company in seen:
			frappe.throw(_("Row {0}: company {1} is listed more than once").format(row.idx, row.company))
		seen.add(row.company)
		row.national_address = tidy(row.national_address)
		row.unified_number = tidy(row.unified_number)
		wrong = [address_note(row.national_address)]
		if row.unified_number and not re.fullmatch(r"7\d{9}", row.unified_number):
			wrong.append(_("The unified national number has 10 digits and starts with 7."))
		for text in filter(None, wrong):
			frappe.msgprint(f"{frappe.bold(row.company)}: {text}", alert=True, indicator="orange")


def tidy(value):
	return re.sub(r"\s", "", value).upper() if value else value


def address_note(value) -> str:
	"""A reminder only: HR may have nothing better at hand."""
	if not value or re.fullmatch(r"[A-Z]{4}\d{4}", value):
		return ""
	return _("The short national address has 4 letters and 4 digits, for example RRRD2929.")
