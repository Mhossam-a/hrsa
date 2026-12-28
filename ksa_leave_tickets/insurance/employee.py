"""The nationality and the ID number of an employee: their checks, and the nationality group read from
them when nobody chose one."""

import re

import frappe
from frappe import _
from frappe.utils import cint, flt

from ksa_leave_tickets.contracts.company import address_note, tidy
from ksa_leave_tickets.insurance import GCC, NON_SAUDI, SAUDI

# Saudi national IDs start with 1 and Iqama numbers with 2; both have ten digits
FIRST_DIGIT = {"1": SAUDI, "2": NON_SAUDI}
SAUDI_ARABIA = "Saudi Arabia"
GCC_COUNTRIES = ("United Arab Emirates", "Kuwait", "Bahrain", "Oman", "Qatar")


def group_from_id(number) -> str:
	number = re.sub(r"\s", "", str(number or ""))
	return FIRST_DIGIT.get(number[0], "") if re.fullmatch(r"\d{10}", number) else ""


def group_from_country(country) -> str:
	return SAUDI if country == SAUDI_ARABIA else GCC if country in GCC_COUNTRIES else NON_SAUDI if country else ""


def last_digit_fits(number) -> bool:
	"""The last digit of an ID is made from the other nine (Luhn), so one wrong digit shows."""
	total = 0
	for at, digit in enumerate(number):
		n = int(digit) * (1 if at % 2 else 2)
		total += n - 9 if n > 9 else n
	return total % 10 == 0


def validate(doc, method=None):
	by_country = group_from_country(doc.get("ksa_nationality"))
	if by_country and not doc.get("ksa_nationality_group"):
		doc.ksa_nationality_group = by_country
	elif by_country and doc.ksa_nationality_group != by_country and doc.has_value_changed("ksa_nationality"):
		frappe.msgprint(
			_("Check the nationality: it is {0}, and the nationality group is {1}.").format(_(doc.ksa_nationality), _(doc.ksa_nationality_group)),
			alert=True,
			indicator="orange",
		)
	doc.ksa_national_address = tidy(doc.get("ksa_national_address"))
	if doc.has_value_changed("ksa_national_address") and address_note(doc.ksa_national_address):
		frappe.msgprint(address_note(doc.ksa_national_address), alert=True, indicator="orange")
	number = doc.get("ksa_id_number")
	if number:
		doc.ksa_id_number = str(number).strip()
		by_number = group_from_id(number)
		if by_number and not doc.get("ksa_nationality_group"):
			doc.ksa_nationality_group = by_number
		if doc.has_value_changed("ksa_id_number"):
			for text in number_notes(doc.ksa_id_number, doc.get("ksa_nationality_group"), doc.name):
				frappe.msgprint(text, alert=True, indicator="orange")
	if doc.get("ksa_nationality_group") != SAUDI:
		doc.ksa_gosi_new_system = 0
	if cint(doc.get("ksa_gosi_exception")):
		for field in ("ksa_gosi_employee_rate", "ksa_gosi_employer_rate"):
			if not 0 <= flt(doc.get(field)) <= 100:
				frappe.throw(_("{0} must be between 0 and 100").format(_(doc.meta.get_label(field))))


def number_notes(number, group, employee=None) -> list[str]:
	"""What looks wrong in an ID number. Reminders only: HR may have to save one that is still being corrected."""
	out = []
	by_number = group_from_id(number)
	if group == GCC:
		pass  # a number of the home country, with its own rules
	elif not by_number or by_number != (group or by_number):
		out.append(_("Check the ID number: a Saudi national ID has 10 digits and starts with 1, and an Iqama number starts with 2."))
	elif not last_digit_fits(re.sub(r"\s", "", number)):
		out.append(_("Check the ID number: its last digit does not fit the others, so one of the digits may be wrong."))
	other = frappe.db.get_value(
		"Employee", {"ksa_id_number": number, "name": ("!=", employee or ""), "status": ("!=", "Left")}, ["name", "employee_name"], as_dict=True
	)
	if other:
		out.append(_("{0} ({1}) has the same ID number.").format(other.employee_name, other.name))
	return out
