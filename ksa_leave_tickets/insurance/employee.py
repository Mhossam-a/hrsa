"""The nationality group of an employee, read from the ID number when nobody chose one."""

import re

import frappe
from frappe import _
from frappe.utils import cint, flt

from ksa_leave_tickets.insurance import NON_SAUDI, SAUDI

# Saudi national IDs start with 1 and Iqama numbers with 2; both have ten digits
FIRST_DIGIT = {"1": SAUDI, "2": NON_SAUDI}


def group_from_id(number) -> str:
	number = re.sub(r"\s", "", str(number or ""))
	return FIRST_DIGIT.get(number[0], "") if re.fullmatch(r"\d{10}", number) else ""


def validate(doc, method=None):
	number = doc.get("ksa_id_number")
	if number:
		doc.ksa_id_number = str(number).strip()
		by_number = group_from_id(number)
		if by_number and not doc.get("ksa_nationality_group"):
			doc.ksa_nationality_group = by_number
		elif doc.has_value_changed("ksa_id_number") and doc.get("ksa_nationality_group") in FIRST_DIGIT.values() and by_number != doc.ksa_nationality_group:
			frappe.msgprint(
				_("Check the ID number: a Saudi national ID has 10 digits and starts with 1, and an Iqama number starts with 2."),
				alert=True,
				indicator="orange",
			)
	if doc.get("ksa_nationality_group") != SAUDI:
		doc.ksa_gosi_new_system = 0
	if cint(doc.get("ksa_gosi_exception")):
		for field in ("ksa_gosi_employee_rate", "ksa_gosi_employer_rate"):
			if not 0 <= flt(doc.get(field)) <= 100:
				frappe.throw(_("{0} must be between 0 and 100").format(_(doc.meta.get_label(field))))
