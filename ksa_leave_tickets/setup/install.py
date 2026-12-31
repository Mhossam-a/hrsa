import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from ksa_leave_tickets.insurance import setup as insurance_setup
from ksa_leave_tickets.ksa_end_of_service import setup as eosb_setup
from ksa_leave_tickets.ksa_mobile_app import setup as mobile_setup
from ksa_leave_tickets.ksa_my_page import setup as my_page_setup
from ksa_leave_tickets.leaves import KIND, LEAVES
from ksa_leave_tickets.leaves import setup as leaves_setup
from ksa_leave_tickets.leaves.slip import IN_FULL, NOTE, UNPAID
from ksa_leave_tickets.offers import setup as offers_setup
from ksa_leave_tickets.offers.fields import job_offer_fields


def get_custom_fields():
	return {
		"Employee": [
			# one tab for everything of this app, after Profile
			{
				"fieldname": "ksa_hr_tab",
				"fieldtype": "Tab Break",
				"label": "Saudi HR",
				"insert_after": "internal_work_history",
			},
			{
				"fieldname": "ksa_identity_section",
				"fieldtype": "Section Break",
				"label": "Nationality and Documents",
				"insert_after": "ksa_hr_tab",
			},
			{
				"fieldname": "ksa_nationality",
				"fieldtype": "Link",
				"label": "Nationality",
				"options": "Country",
				"insert_after": "ksa_identity_section",
				"description": "It is printed on the contract, and fills the nationality group.",
			},
			{
				"fieldname": "ksa_nationality_group",
				"fieldtype": "Select",
				"label": "Nationality Group",
				"options": "\nSaudi\nGCC Citizen\nNon-Saudi",
				"length": 20,
				"insert_after": "ksa_nationality",
				"in_standard_filter": 1,
				"description": "Decides the social insurance rates and whether an Iqama is followed. Filled from the nationality or the ID number when it is empty.",
			},
			{
				"fieldname": "ksa_id_number",
				"fieldtype": "Data",
				"label": "National ID or Iqama Number",
				"length": 20,
				"insert_after": "ksa_nationality_group",
			},
			{
				"fieldname": "ksa_identity_column",
				"fieldtype": "Column Break",
				"insert_after": "ksa_id_number",
			},
			{
				"fieldname": "ksa_iqama_expiry",
				"fieldtype": "Date",
				"label": "Iqama Expiry",
				"insert_after": "ksa_identity_column",
				"depends_on": "eval:doc.ksa_nationality_group!='Saudi'",
			},
			{
				"fieldname": "ksa_work_permit_expiry",
				"fieldtype": "Date",
				"label": "Work Permit Expiry",
				"insert_after": "ksa_iqama_expiry",
				"depends_on": "eval:doc.ksa_nationality_group!='Saudi'",
			},
			{
				"fieldname": "ksa_medical_expiry",
				"fieldtype": "Date",
				"label": "Medical Insurance Expiry",
				"insert_after": "ksa_work_permit_expiry",
			},
			{
				"fieldname": "ksa_documents_section",
				"fieldtype": "Section Break",
				"insert_after": "ksa_medical_expiry",
			},
			{
				"fieldname": "ksa_documents_html",
				"fieldtype": "HTML",
				"label": "Documents",
				"insert_after": "ksa_documents_section",
			},
			{
				"fieldname": "ksa_documents_told",
				"fieldtype": "Small Text",
				"label": "Document Alerts Sent",
				"insert_after": "ksa_documents_html",
				"hidden": 1,
				"read_only": 1,
				"no_copy": 1,
				"print_hide": 1,
				"report_hide": 1,
			},
			{
				"fieldname": "ksa_print_section",
				"fieldtype": "Section Break",
				"label": "Printed Contract",
				"insert_after": "ksa_documents_told",
				"collapsible": 1,
			},
			{
				"fieldname": "ksa_other_name",
				"fieldtype": "Data",
				"label": "Name in the Other Language",
				"insert_after": "ksa_print_section",
				"description": "In English if the full name is in Arabic, or the other way round. The contract is printed in both.",
			},
			{
				"fieldname": "ksa_print_column",
				"fieldtype": "Column Break",
				"insert_after": "ksa_other_name",
			},
			{
				"fieldname": "ksa_national_address",
				"fieldtype": "Data",
				"label": "Short National Address",
				"length": 20,
				"insert_after": "ksa_print_column",
				"description": "4 letters and 4 digits, for example RRRD2929.",
			},
			{
				"fieldname": "ksa_gosi_section",
				"fieldtype": "Section Break",
				"label": "Social Insurance (GOSI)",
				"insert_after": "ksa_national_address",
				"collapsible": 1,
			},
			{
				"fieldname": "ksa_gosi_number",
				"fieldtype": "Data",
				"label": "GOSI Subscriber Number",
				"length": 20,
				"insert_after": "ksa_gosi_section",
			},
			{
				"fieldname": "ksa_gosi_new_system",
				"fieldtype": "Check",
				"label": "New System: First Insured on or After 3 July 2024",
				"insert_after": "ksa_gosi_number",
				"depends_on": "eval:doc.ksa_nationality_group=='Saudi'",
				"description": "The pension share of the new system grows every July.",
			},
			{
				"fieldname": "ksa_gosi_wage",
				"fieldtype": "Currency",
				"label": "Wage Registered at GOSI",
				"insert_after": "ksa_gosi_new_system",
				"description": "Only if it is not the same as the basic salary and housing now. Empty: read from the salary.",
			},
			{
				"fieldname": "ksa_gosi_column",
				"fieldtype": "Column Break",
				"insert_after": "ksa_gosi_wage",
			},
			{
				"fieldname": "ksa_gosi_exception",
				"fieldtype": "Check",
				"label": "Own Rates (Exception)",
				"insert_after": "ksa_gosi_column",
				"description": "For a GCC citizen (rates of the home country), or an employee GOSI does not insure (0 and 0).",
			},
			{
				"fieldname": "ksa_gosi_employee_rate",
				"fieldtype": "Percent",
				"label": "Employee %",
				"precision": "2",
				"insert_after": "ksa_gosi_exception",
				"depends_on": "ksa_gosi_exception",
			},
			{
				"fieldname": "ksa_gosi_employer_rate",
				"fieldtype": "Percent",
				"label": "Employer %",
				"precision": "2",
				"insert_after": "ksa_gosi_employee_rate",
				"depends_on": "ksa_gosi_exception",
			},
			{
				"fieldname": "ksa_leave_section",
				"fieldtype": "Section Break",
				"label": "KSA Leave",
				"insert_after": "ksa_gosi_employer_rate",
				"collapsible": 1,
			},
			{
				"fieldname": "ksa_exclude_from_accrual",
				"fieldtype": "Check",
				"label": "Exclude from KSA Leave Accrual",
				"insert_after": "ksa_leave_section",
				"description": "This employee gets annual leave another way (for example a Leave Policy).",
			},
			{
				"fieldname": "ksa_service_start_date",
				"fieldtype": "Date",
				"label": "KSA Service Start Date",
				"insert_after": "ksa_exclude_from_accrual",
				"description": "Counts the years for the 30-day rate. Leave empty to use the Date of Joining.",
			},
			{
				"fieldname": "ksa_leave_categories",
				"fieldtype": "Table",
				"label": "Annual Leave Category",
				"options": "KSA Leave Category History",
				"insert_after": "ksa_service_start_date",
				"description": "Annual leave days from each From Date. Empty: the days in KSA HR Settings (21, then 30 after 5 years). When the category changes, add a new row instead of editing the old one.",
			},
			{
				"fieldname": "ksa_ticket_section",
				"fieldtype": "Section Break",
				"label": "KSA Travel Tickets",
				"insert_after": "ksa_leave_categories",
				"collapsible": 1,
			},
			{
				"fieldname": "ksa_ticket_policy",
				"fieldtype": "Link",
				"label": "Ticket Policy",
				"options": "KSA Ticket Policy",
				"insert_after": "ksa_ticket_section",
			},
			{
				"fieldname": "ksa_ticket_destination",
				"fieldtype": "Link",
				"label": "Ticket Destination",
				"options": "KSA Ticket Destination",
				"insert_after": "ksa_ticket_policy",
			},
			{
				"fieldname": "ksa_dependents",
				"fieldtype": "Table",
				"label": "Dependents",
				"options": "KSA Employee Dependent",
				"insert_after": "ksa_ticket_destination",
				"description": "Family members covered by the ticket policy (as per the contract).",
			},
		],
		"Job Offer": job_offer_fields(),
		"Leave Application": [
			{
				"fieldname": "ksa_pay_salary_in_advance",
				"fieldtype": "Check",
				"label": "Pay My Salary in Advance",
				"insert_after": "description",
				"description": "Ask HR to pay this month's salary before the leave starts.",
			},
			{
				"fieldname": "ksa_tickets_section",
				"fieldtype": "Section Break",
				"label": "Travel Tickets",
				"insert_after": "leave_balance",
				"hidden": 1,  # shown by the form's script for an employee who has tickets
			},
			{"fieldname": "ksa_tickets", "fieldtype": "HTML", "insert_after": "ksa_tickets_section"},
		],
		"Designation": [
			{
				"fieldname": "ksa_other_name",
				"fieldtype": "Data",
				"label": "Name in the Other Language",
				"insert_after": "designation_name",
				"description": "In Arabic if the designation is in English, or the other way round. The contract and the job offer are printed in both.",
			},
		],
		"Leave Type": [
			{
				"fieldname": KIND,
				"fieldtype": "Select",
				"label": "Labor Law Leave",
				"options": "\n".join(["", *LEAVES]),
				"length": 60,
				"insert_after": "leave_type_name",
				"in_standard_filter": 1,
				"description": "Which leave of the Saudi Labor Law this is, whatever its name. The rules of that leave are then checked on each request, and the salary slip works out the sick pay.",
			},
		],
		"Salary Slip": [
			{
				"fieldname": "ksa_sick_section",
				"fieldtype": "Section Break",
				"label": "Sick Leave",
				"insert_after": "payment_days",
				"depends_on": NOTE,
			},
			{
				"fieldname": NOTE,
				"fieldtype": "Small Text",
				"label": "Pay of the Sick Leave",
				"insert_after": "ksa_sick_section",
				"read_only": 1,
			},
			{
				"fieldname": "ksa_sick_column",
				"fieldtype": "Column Break",
				"insert_after": NOTE,
			},
			{
				"fieldname": UNPAID,
				"fieldtype": "Float",
				"label": "Sick Days Without Pay",
				"insert_after": "ksa_sick_column",
				"read_only": 1,
				"print_hide": 1,
				"description": "Part of Leave Without Pay. A day at 75% counts as a quarter.",
			},
			{
				"fieldname": IN_FULL,
				"fieldtype": "Check",
				"label": "Pay the Sick Leave in Full (Exception)",
				"insert_after": UNPAID,
				"print_hide": 1,
			},
		],
		"Gratuity": [
			{
				"fieldname": "ksa_by_reason",
				"fieldtype": "Check",
				"label": "Award by Reason for Leaving",
				"insert_after": "amended_from",
				"hidden": 1,
				"print_hide": 1,
				"no_copy": 1,
			},
			{
				"fieldname": "ksa_leaving_section",
				"fieldtype": "Section Break",
				"label": "Reason for Leaving",
				"insert_after": "ksa_by_reason",
				"depends_on": "ksa_by_reason",
			},
			{
				"fieldname": "ksa_leaving_reason",
				"fieldtype": "Select",
				"label": "Reason for Leaving",
				"insert_after": "ksa_leaving_section",
				"mandatory_depends_on": "ksa_by_reason",
				"description": "The reasons, and how much of the award each one gives, are in KSA HR Settings, End of Service tab.",
			},
			{
				"fieldname": "ksa_award_note",
				"fieldtype": "Small Text",
				"label": "How the Award Was Calculated",
				"insert_after": "ksa_leaving_reason",
				"read_only": 1,
				"no_copy": 1,
			},
			{
				"fieldname": "ksa_leaving_column",
				"fieldtype": "Column Break",
				"insert_after": "ksa_award_note",
			},
			{
				"fieldname": "ksa_full_award",
				"fieldtype": "Currency",
				"label": "Full Award",
				"insert_after": "ksa_leaving_column",
				"read_only": 1,
				"no_copy": 1,
			},
			{
				"fieldname": "ksa_award_share",
				"fieldtype": "Percent",
				"label": "Share of the Award (%)",
				"precision": "2",
				"insert_after": "ksa_full_award",
				"read_only_depends_on": "eval:!doc.ksa_share_by_hand",
			},
			{
				"fieldname": "ksa_award_due",
				"fieldtype": "Currency",
				"label": "Award to Pay",
				"insert_after": "ksa_award_share",
				"read_only": 1,
				"no_copy": 1,
				"bold": 1,
			},
			{
				"fieldname": "ksa_share_by_hand",
				"fieldtype": "Check",
				"label": "Set the Share by Hand (Exception)",
				"insert_after": "ksa_award_due",
				"description": "HR Manager only.",
			},
			{
				"fieldname": "ksa_exception_reason",
				"fieldtype": "Small Text",
				"label": "Reason for the Exception",
				"insert_after": "ksa_share_by_hand",
				"depends_on": "ksa_share_by_hand",
				"mandatory_depends_on": "ksa_share_by_hand",
			},
			# the employee's account with the company (ksa_end_of_service/final_account.py)
			{
				"fieldname": "ksa_account_section",
				"fieldtype": "Section Break",
				"label": "The Employee's Account with the Company",
				"insert_after": "ksa_exception_reason",
				"depends_on": "eval:doc.employee && (!doc.docstatus || (doc.ksa_account_rows || []).length)",
			},
			{
				"fieldname": "ksa_account_rows",
				"fieldtype": "Table",
				"label": "Advances, Custody and Other Balances",
				"options": "KSA Account Balance",
				"insert_after": "ksa_account_section",
				"no_copy": 1,
				"description": "Read from the accounts: every entry on the employee's name. Settle Now is how much of it is settled with the award, and you can change it.",
			},
			{
				"fieldname": "ksa_net_section",
				"fieldtype": "Section Break",
				"label": "What Is Paid",
				"insert_after": "ksa_account_rows",
				"depends_on": "eval:doc.employee && (!doc.docstatus || doc.ksa_award_total || doc.ksa_deducted || doc.ksa_added)",
			},
			{
				"fieldname": "ksa_award_total",
				"fieldtype": "Currency",
				"label": "The Award",
				"insert_after": "ksa_net_section",
				"read_only": 1,
				"no_copy": 1,
			},
			{
				"fieldname": "ksa_added",
				"fieldtype": "Currency",
				"label": "Added: Owed to the Employee",
				"insert_after": "ksa_award_total",
				"read_only": 1,
				"no_copy": 1,
			},
			{
				"fieldname": "ksa_deducted",
				"fieldtype": "Currency",
				"label": "Deducted: Owed by the Employee",
				"insert_after": "ksa_added",
				"read_only": 1,
				"no_copy": 1,
			},
			{
				"fieldname": "ksa_net_pay",
				"fieldtype": "Currency",
				"label": "Net to Pay",
				"insert_after": "ksa_deducted",
				"read_only": 1,
				"no_copy": 1,
				"bold": 1,
			},
			{
				"fieldname": "ksa_net_column",
				"fieldtype": "Column Break",
				"insert_after": "ksa_net_pay",
			},
			{
				"fieldname": "ksa_pay_by",
				"fieldtype": "Select",
				"label": "How It Is Paid",
				"options": "Payment Entry\nSalary Slip",
				"insert_after": "ksa_net_column",
				"no_copy": 1,
				"description": "Payment Entry: a payment of its own. Salary Slip: with the last salary. The accounts and the payroll date are in the Payment and Accounting tab.",
			},
			{
				"fieldname": "ksa_from_salary",
				"fieldtype": "Currency",
				"label": "Taken from the Last Salary",
				"insert_after": "ksa_pay_by",
				"depends_on": "ksa_from_salary",
				"read_only": 1,
				"no_copy": 1,
				"description": "More is deducted than the award, so the rest comes off the last salary.",
			},
			{
				"fieldname": "ksa_still_owed",
				"fieldtype": "Currency",
				"label": "Still Owed by the Employee",
				"insert_after": "ksa_from_salary",
				"read_only": 1,
				"no_copy": 1,
				"description": "After this settlement. To take it from the last salary, choose Salary Slip and raise Settle Now.",
			},
			{
				"fieldname": "ksa_checks_section",
				"fieldtype": "Section Break",
				"label": "Before the Employee Leaves",
				"insert_after": "ksa_still_owed",
				"depends_on": "eval:doc.employee && !doc.docstatus",
			},
			{
				"fieldname": "ksa_checks_html",
				"fieldtype": "HTML",
				"insert_after": "ksa_checks_section",
			},
		],
		"Journal Entry": [
			{
				"fieldname": "ksa_gosi_month",
				"fieldtype": "Date",
				"label": "GOSI Month",
				"insert_after": "user_remark",
				"read_only": 1,
				"no_copy": 1,
				"print_hide": 1,
				"depends_on": "ksa_gosi_month",
			},
		],
		"Leave Allocation": [
			{
				"fieldname": "ksa_accrual_managed",
				"fieldtype": "Check",
				"label": "Managed by KSA Accrual",
				"insert_after": "carry_forward",
				"read_only": 1,
				"no_copy": 1,
				"allow_on_submit": 1,
				"description": "Created by the monthly KSA accrual. Do not edit New Leaves Allocated by hand unless you want to add or remove days.",
			},
		],
	}


def _custom_field_labels():
	"""Never called: lists the custom field texts so the translation extractor finds them."""
	from frappe import _

	return [
		_("Saudi HR"),
		_("Nationality and Documents"),
		_("Nationality"),
		_("It is printed on the contract, and fills the nationality group."),
		_("Nationality Group"),
		_("Saudi"),
		_("GCC Citizen"),
		_("Non-Saudi"),
		_("Decides the social insurance rates and whether an Iqama is followed. Filled from the nationality or the ID number when it is empty."),
		_("National ID or Iqama Number"),
		_("Iqama Expiry"),
		_("Work Permit Expiry"),
		_("Medical Insurance Expiry"),
		_("Documents"),
		_("Document Alerts Sent"),
		_("Printed Contract"),
		_("Name in the Other Language"),
		_("In English if the full name is in Arabic, or the other way round. The contract is printed in both."),
		_("In Arabic if the designation is in English, or the other way round. The contract and the job offer are printed in both."),
		_("Short National Address"),
		_("4 letters and 4 digits, for example RRRD2929."),
		_("Candidate"),
		_("Decides the social insurance and the conditions printed on the offer."),
		_("Empty for a candidate outside the Kingdom."),
		_("In English if the applicant name is in Arabic, or the other way round. The offer is printed in both."),
		_("City of Work"),
		_("Job and Start Date"),
		_("Offer Valid Till"),
		_("Probation Period (Days)"),
		_("Contract Length (Months)"),
		_("Empty: the days in KSA HR Settings."),
		_("Salary Amounts"),
		_("Earnings and Deductions"),
		_("Tickets and Benefits"),
		_("Tickets For"),
		_("Ticket Policy"),
		_("Other Benefits"),
		_("One in each line. To print it in both languages, write the Arabic, then | and the English."),
		_("Printed Offer"),
		_("Before Printing"),
		_("Social Insurance (GOSI)"),
		_("GOSI Subscriber Number"),
		_("New System: First Insured on or After 3 July 2024"),
		_("The pension share of the new system grows every July."),
		_("Wage Registered at GOSI"),
		_("Only if it is not the same as the basic salary and housing now. Empty: read from the salary."),
		_("Own Rates (Exception)"),
		_("For a GCC citizen (rates of the home country), or an employee GOSI does not insure (0 and 0)."),
		_("Employee %"),
		_("Employer %"),
		_("GOSI Month"),
		_("KSA Leave"),
		_("Exclude from KSA Leave Accrual"),
		_("This employee gets annual leave another way (for example a Leave Policy)."),
		_("KSA Service Start Date"),
		_("Counts the years for the 30-day rate. Leave empty to use the Date of Joining."),
		_("Annual Leave Category"),
		_(
			"Annual leave days from each From Date. Empty: the days in KSA HR Settings (21, then 30 after 5 years). When the category changes, add a new row instead of editing the old one."
		),
		_("KSA Travel Tickets"),
		_("Ticket Destination"),
		_("Dependents"),
		_("Family members covered by the ticket policy (as per the contract)."),
		_("Pay My Salary in Advance"),
		_("Ask HR to pay this month's salary before the leave starts."),
		_("Labor Law Leave"),
		_(
			"Which leave of the Saudi Labor Law this is, whatever its name. The rules of that leave are then checked on each request, and the salary slip works out the sick pay."
		),
		*(_("Marriage Leave"), _("Paternity Leave"), _("Maternity Leave"), _("Hajj Leave"), _("Iddah Leave"), _("Exam Leave")),
		_("Bereavement Leave (Spouse, Ascendant or Descendant)"),
		_("Bereavement Leave (Spouse, Parent or Child)"),  # its name before; leave types of live sites still have it
		_("Bereavement Leave (Brother or Sister)"),
		_("Maternity Leave for a Sick Newborn"),
		_("Pay of the Sick Leave"),
		_("Sick Days Without Pay"),
		_("Part of Leave Without Pay. A day at 75% counts as a quarter."),
		_("Pay the Sick Leave in Full (Exception)"),
		_("Award by Reason for Leaving"),
		_("Reason for Leaving"),
		_("The reasons, and how much of the award each one gives, are in KSA HR Settings, End of Service tab."),
		_("How the Award Was Calculated"),
		_("Full Award"),
		_("Share of the Award (%)"),
		_("Award to Pay"),
		_("Set the Share by Hand (Exception)"),
		_("HR Manager only."),
		_("Reason for the Exception"),
		_("Managed by KSA Accrual"),
		_("KSA Labor Law"),
	]


def after_install():
	after_migrate()


def after_migrate():
	new_in_offers = offers_setup.columns_to_come()
	create_custom_fields(get_custom_fields(), ignore_validate=True, update=True)
	offers_setup.nobody_offered(new_in_offers)
	frappe.clear_cache(doctype="Employee")
	place_workspace()
	eosb_setup.after_migrate()
	ensure_ticket_workflow()
	ensure_return_ticket_reasons()
	ensure_own_components()
	mobile_setup.take_over()
	fill_new_settings()
	insurance_setup.after_migrate()
	leaves_setup.after_migrate()
	mobile_setup.after_migrate()  # saves the settings, so after the defaults are in
	my_page_setup.after_migrate()
	offers_setup.after_migrate()


def fill_new_settings():
	"""Frappe applies the defaults of a settings screen only the first time it is saved, so a setting
	added later would stay empty. A value HR cleared has a row in Singles and stays cleared."""
	saved = set(frappe.db.sql_list("select field from `tabSingles` where doctype = %s", (SETTINGS,)))
	for df in frappe.get_meta(SETTINGS).fields:
		if df.default and df.fieldname not in saved:
			frappe.db.set_single_value(SETTINGS, df.fieldname, df.default)
	if "name" not in saved:  # Frappe 16 finds the rows of the tables (screens, accounts) by it
		frappe.db.sql(
			"insert into `tabSingles` (doctype, field, value) values (%s, 'name', %s)", (SETTINGS, SETTINGS)
		)
	frappe.clear_document_cache(SETTINGS, SETTINGS)


SETTINGS = "KSA HR Settings"
WORKSPACE = "KSA Leave Tickets"


def place_workspace():
	"""The workspace ships as a page under HR. v16 has no HR workspace (KSA HR is an entry of the
	Frappe HR app there), and a page under a missing parent would not be listed."""
	parent = frappe.db.get_value("Workspace", WORKSPACE, "parent_page")
	if parent and not frappe.db.exists("Workspace", parent):
		frappe.db.set_value("Workspace", WORKSPACE, "parent_page", "")
		frappe.clear_cache()


PAID_EARLY = "KSA Leave & Tickets: leave days of the next month paid early with the annual leave."
BALANCES = "KSA Leave & Tickets: balances of the employee settled with the end-of-service award."
OWN_COMPONENTS = (
	("advance_earning_component", "Leave Days Paid Early", "LDPE", "Earning", PAID_EARLY),
	("advance_recovery_component", "Leave Days Paid Early Recovery", "LDPR", "Deduction", PAID_EARLY),
	("debts_component", "Balance Owed by the Employee", "BOBE", "Deduction", BALANCES),
	("credits_component", "Balance Owed to the Employee", "BOTE", "Earning", BALANCES),
)


def ensure_own_components():
	"""Plain components (not prorated, not taxed) for amounts that only pass through the salary slip, set in
	KSA HR Settings unless HR already chose others. The account: HR adds it for the leave days, and the
	balances take the account they are on (final_account.component_account)."""
	if not frappe.db.exists("DocType", "Salary Component"):
		return
	for field, name, abbr, kind, about in OWN_COMPONENTS:
		if frappe.db.get_single_value(SETTINGS, field):
			continue
		if not frappe.db.exists("Salary Component", name):
			if frappe.db.exists("Salary Component", {"salary_component_abbr": abbr}):
				continue
			frappe.get_doc(
				{
					"doctype": "Salary Component",
					"salary_component": name,
					"salary_component_abbr": abbr,
					"type": kind,
					"depends_on_payment_days": 0,
					"is_tax_applicable": 0,
					"description": about,
				}
			).insert(ignore_permissions=True)
		frappe.db.set_single_value(SETTINGS, field, name)


WORKFLOW = "KSA Ticket Request Approval"
STATES = {
	"Draft": "",
	"Pending Approval": "Warning",
	"Approved": "Primary",
	"Rejected": "Danger",
	"Issued": "Success",
	"Cancelled": "Inverse",
}
ACTIONS = ["Send for Approval", "Approve", "Reject", "Mark Issued"]


# Starting list for the final return ticket (Article 40). HR owns it: it is created only while the
# list is empty, so reasons HR renamed or deleted don't come back.
RETURN_TICKET_REASONS = [
	("End of Contract", "Contract End", 0, "Article 40, 55"),
	("Termination by Employer", "Employer", 0, "Article 40, 75, 77"),
	("Dismissal (Article 80)", "Employer", 0, "Article 40, 80"),
	("Resignation", "Employee", 0, "Article 40"),
	("Resignation for Employer Breach (Article 81)", "Employee", 1, "Article 40, 81"),
]


def ensure_return_ticket_reasons():
	doctype = "KSA Ticket Leaving Reason"
	if frappe.db.count(doctype):
		return
	for reason, initiated_by, legitimate, article in RETURN_TICKET_REASONS:
		frappe.get_doc(
			{
				"doctype": doctype,
				"reason": reason,
				"initiated_by": initiated_by,
				"legitimate": legitimate,
				"article": article,
			}
		).insert(ignore_permissions=True)


def ensure_ticket_workflow():
	"""HR approves ticket requests (decision 17). Created once; an administrator's own workflow for
	this DocType, or later edits to this one, are left alone."""
	if frappe.db.exists("Workflow", {"document_type": "KSA Ticket Request"}):
		return
	for state, style in STATES.items():
		if not frappe.db.exists("Workflow State", state):
			frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": state, "style": style}).insert(
				ignore_permissions=True
			)
	for action in ACTIONS:
		if not frappe.db.exists("Workflow Action Master", action):
			frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": action}).insert(
				ignore_permissions=True
			)
	states = [
		{"state": "Draft", "doc_status": "0", "allow_edit": role}
		for role in ("Employee", "HR User", "HR Manager")
	] + [
		{"state": "Pending Approval", "doc_status": "0", "allow_edit": "HR Manager"},
		{"state": "Approved", "doc_status": "1", "allow_edit": "HR Manager"},
		{"state": "Rejected", "doc_status": "0", "allow_edit": "HR Manager"},
		{"state": "Issued", "doc_status": "1", "allow_edit": "HR Manager"},
		{"state": "Cancelled", "doc_status": "2", "allow_edit": "HR Manager"},
	]
	transitions = [
		{"state": "Draft", "action": "Send for Approval", "next_state": "Pending Approval", "allowed": role, "allow_self_approval": 1}
		for role in ("Employee", "HR User", "HR Manager")
	] + [
		{"state": "Pending Approval", "action": "Approve", "next_state": "Approved", "allowed": "HR Manager", "allow_self_approval": 0},
		{"state": "Pending Approval", "action": "Reject", "next_state": "Rejected", "allowed": "HR Manager", "allow_self_approval": 0},
		{
			"state": "Approved",
			"action": "Mark Issued",
			"next_state": "Issued",
			"allowed": "HR Manager",
			"allow_self_approval": 1,
			"condition": "doc.settlement == 'Company Booking'",
		},
	]
	frappe.get_doc(
		{
			"doctype": "Workflow",
			"workflow_name": WORKFLOW,
			"document_type": "KSA Ticket Request",
			"workflow_state_field": "status",
			"is_active": 1,
			"send_email_alert": 0,
			"states": states,
			"transitions": transitions,
		}
	).insert(ignore_permissions=True)


def drop_what_frappe_leaves():
	"""The daily jobs would fail every day until the next migrate, and the workflow is of a DocType that goes."""
	for doctype, filters in (
		("Scheduled Job Type", {"method": ("like", "ksa_leave_tickets.%")}),
		("Workflow", {"document_type": "KSA Ticket Request"}),
	):
		for name in frappe.get_all(doctype, filters=filters, pluck="name"):
			frappe.delete_doc(doctype, name, ignore_permissions=True, force=True)


def before_uninstall():
	eosb_setup.before_uninstall()
	mobile_setup.before_uninstall()
	my_page_setup.before_uninstall()
	leaves_setup.before_uninstall()
	offers_setup.before_uninstall()
	drop_what_frappe_leaves()
	for doctype, fields in get_custom_fields().items():
		for field in fields:
			name = frappe.db.get_value("Custom Field", {"dt": doctype, "fieldname": field["fieldname"]})
			if name:
				frappe.delete_doc("Custom Field", name, ignore_permissions=True, force=True)
