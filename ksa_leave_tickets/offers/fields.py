"""The fields of the Job Offer. HRMS 16 has most of what an offer needs and HRMS 15 has the names only,
so there the app adds the same fields under the names of HRMS 16: an upgrade finds what was typed in
its place, and ``drop_standard_ones`` then takes the custom field away and leaves the values.

Some names are those of the Employee: HRMS copies them when it makes the employee from the offer."""

import frappe

from ksa_leave_tickets.contracts import ALONE, FAMILY, FIXED, NO_TICKETS, OPEN
from ksa_leave_tickets.offers import MODULE, OFFER

# as HRMS 16 defines them
STANDARD_LATER = {
	"offer_valid_till": {"fieldtype": "Date", "label": "Offer Valid Till"},
	"date_of_joining": {"fieldtype": "Date", "label": "Date of Joining"},
	"department": {"fieldtype": "Link", "label": "Department", "options": "Department"},
	"reports_to": {"fieldtype": "Link", "label": "Reports To", "options": "Employee"},
	"holiday_list": {"fieldtype": "Link", "label": "Holiday List", "options": "Holiday List"},
	"probation_period_days": {"fieldtype": "Int", "label": "Probation Period (Days)", "default": "90"},
	"working_hours": {"fieldtype": "Float", "label": "Working Hours", "default": "8"},
	"salary_structure": {"fieldtype": "Link", "label": "Salary Structure", "options": "Salary Structure"},
	"currency": {"fieldtype": "Link", "label": "Currency", "options": "Currency", "read_only": 1, "depends_on": "salary_structure"},
	# typed in the table of the amounts, as on the contract
	"base": {"fieldtype": "Currency", "label": "Base", "options": "currency", "hidden": 1},
	"variable": {"fieldtype": "Currency", "label": "Variable", "options": "currency", "hidden": 1},
}
OURS = {
	"ksa_candidate_section": {"fieldtype": "Section Break", "label": "Candidate"},
	"ksa_nationality": {
		"fieldtype": "Link", "label": "Nationality", "options": "Country",
		"description": "Decides the social insurance and the conditions printed on the offer.",
	},
	"ksa_gosi_new_system": {
		"fieldtype": "Check", "label": "New System: First Insured on or After 3 July 2024",
		"depends_on": "eval:doc.ksa_nationality=='Saudi Arabia'",
	},
	"ksa_id_number": {
		"fieldtype": "Data", "label": "National ID or Iqama Number", "length": 20, "description": "Empty for a candidate outside the Kingdom.",
	},
	"ksa_candidate_column": {"fieldtype": "Column Break"},
	"ksa_other_name": {
		"fieldtype": "Data", "label": "Name in the Other Language",
		"description": "In English if the applicant name is in Arabic, or the other way round. The offer is printed in both.",
	},
	"ksa_work_city": {"fieldtype": "Data", "label": "City of Work"},
	"ksa_position_section": {"fieldtype": "Section Break", "label": "Job and Start Date"},
	"ksa_position_column": {"fieldtype": "Column Break"},
	"ksa_contract_section": {"fieldtype": "Section Break", "label": "Contract"},
	"ksa_contract_type": {"fieldtype": "Select", "label": "Contract Type", "options": f"{FIXED}\n{OPEN}", "default": FIXED},
	"ksa_contract_column": {"fieldtype": "Column Break"},
	"ksa_contract_months": {
		"fieldtype": "Int", "label": "Contract Length (Months)", "default": "12", "non_negative": 1,
		"depends_on": f"eval:doc.ksa_contract_type!='{OPEN}'",
	},
	"ksa_salary_section": {"fieldtype": "Section Break", "label": "Salary"},
	"ksa_salary_column": {"fieldtype": "Column Break"},
	"ksa_amounts_section": {"fieldtype": "Section Break", "depends_on": "salary_structure"},
	"ksa_salary_amounts": {"fieldtype": "Table", "label": "Salary Amounts", "options": "KSA Contract Salary Amount"},
	"ksa_breakdown_section": {"fieldtype": "Section Break", "depends_on": "salary_structure"},
	"ksa_salary_html": {"fieldtype": "HTML", "label": "Earnings and Deductions"},
	"ksa_leave_category": {
		"fieldtype": "Link", "label": "Annual Leave Category", "options": "KSA Leave Category",
		"description": "Empty: the days in KSA HR Settings.",
	},
	"ksa_benefits_section": {"fieldtype": "Section Break", "label": "Tickets and Benefits"},
	"ksa_tickets_for": {"fieldtype": "Select", "label": "Tickets For", "options": f"\n{FAMILY}\n{ALONE}\n{NO_TICKETS}"},
	"ksa_ticket_policy": {
		"fieldtype": "Link", "label": "Ticket Policy", "options": "KSA Ticket Policy",
		"depends_on": f"eval:['{ALONE}', '{FAMILY}'].includes(doc.ksa_tickets_for)",
		"mandatory_depends_on": f"eval:['{ALONE}', '{FAMILY}'].includes(doc.ksa_tickets_for)",
	},
	"ksa_ticket_destination": {
		"fieldtype": "Link", "label": "Ticket Destination", "options": "KSA Ticket Destination",
		"depends_on": f"eval:['{ALONE}', '{FAMILY}'].includes(doc.ksa_tickets_for)",
	},
	"ksa_benefits_column": {"fieldtype": "Column Break"},
	"ksa_other_benefits": {
		"fieldtype": "Small Text", "label": "Other Benefits",
		"description": "One in each line. To print it in both languages, write the Arabic, then | and the English.",
	},
	"ksa_print_section": {"fieldtype": "Section Break", "label": "Printed Offer"},
	"ksa_print_html": {"fieldtype": "HTML", "label": "Before Printing"},
}
# Where they go: after the first name of each line, one after the other. In HRMS 16 a section goes to the
# end of the section it is put in, and after the last field of a tab it would land in the next tab.
WITHOUT_TABS = (
	("offer_date", "offer_valid_till"),
	(
		"company",
		"ksa_candidate_section", "ksa_nationality", "ksa_gosi_new_system", "ksa_id_number", "ksa_candidate_column", "ksa_other_name",
		"ksa_position_section", "date_of_joining", "ksa_work_city", "holiday_list", "ksa_position_column", "department", "reports_to",
		"ksa_contract_section", "ksa_contract_type", "ksa_contract_months", "ksa_leave_category", "ksa_contract_column", "probation_period_days",
		"working_hours",
		"ksa_salary_section", "salary_structure", "ksa_salary_column", "currency", "base", "variable",
		"ksa_amounts_section", "ksa_salary_amounts", "ksa_breakdown_section", "ksa_salary_html",
		"ksa_benefits_section", "ksa_tickets_for", "ksa_ticket_policy", "ksa_ticket_destination", "ksa_benefits_column", "ksa_other_benefits",
	),
	("terms", "ksa_print_section", "ksa_print_html"),
)
WITH_TABS = (
	(
		"status",
		"ksa_candidate_section", "ksa_nationality", "ksa_gosi_new_system", "ksa_id_number", "ksa_candidate_column", "ksa_other_name",
		"ksa_work_city",
	),
	("leave_section", "ksa_leave_category"),
	(
		"leave_allocations",
		"ksa_benefits_section", "ksa_tickets_for", "ksa_ticket_policy", "ksa_ticket_destination", "ksa_benefits_column", "ksa_other_benefits",
	),
	("gross", "ksa_amounts_section", "ksa_salary_amounts", "ksa_breakdown_section", "ksa_salary_html"),
	("notice_period_during_probation", "ksa_contract_section", "ksa_contract_type", "ksa_contract_column", "ksa_contract_months"),
	("letter_head", "ksa_print_section", "ksa_print_html"),
)


def job_offer_fields() -> list[dict]:
	"""For ``create_custom_fields``. A field the company itself made under one of these names stays as it is."""
	if not frappe.db.exists("DocType", OFFER):
		return []
	standard = standard_fields()
	made_here = {
		r.fieldname: r.module for r in frappe.get_all("Custom Field", filters={"dt": OFFER}, fields=["fieldname", "module"])
	}
	out = []
	for after, *names in WITH_TABS if "printing_tab" in standard else WITHOUT_TABS:
		for name in names:
			if name not in standard and made_here.get(name, MODULE) == MODULE:
				out.append({"fieldname": name, "insert_after": after, "module": MODULE, **(OURS.get(name) or STANDARD_LATER[name])})
			after = name
	return out


def standard_fields() -> set:
	return set(frappe.get_all("DocField", filters={"parent": OFFER, "parenttype": "DocType"}, pluck="fieldname"))


def drop_standard_ones() -> list:
	"""After an upgrade HRMS has some of them itself. The column and its values stay."""
	dropped = []
	for name in standard_fields() & set(STANDARD_LATER):
		custom = frappe.db.get_value("Custom Field", {"dt": OFFER, "fieldname": name, "module": MODULE})
		if custom:
			frappe.delete_doc("Custom Field", custom, ignore_permissions=True, force=True)
			dropped.append(name)
	return dropped
