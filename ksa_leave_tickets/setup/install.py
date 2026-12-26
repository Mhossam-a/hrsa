import os

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


def get_custom_fields():
	return {
		"Employee": [
			{
				"fieldname": "ksa_leave_section",
				"fieldtype": "Section Break",
				"label": "KSA Leave",
				"insert_after": "holiday_list",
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
				"fieldname": "ksa_ticket_section",
				"fieldtype": "Section Break",
				"label": "KSA Travel Tickets",
				"insert_after": "ksa_service_start_date",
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
			{
				"fieldname": "ksa_id_number",
				"fieldtype": "Data",
				"label": "ID Number",
				"insert_after": "date_of_birth",
				"length": 20,
				"description": "National ID (Saudi) or Iqama number (expatriate), one field for both.",
			},
			{
				"fieldname": "ksa_nationality",
				"fieldtype": "Link",
				"label": "Nationality",
				"options": "Country",
				"insert_after": "date_of_birth",
				"description": "Pick the country. Saudi Arabia counts as Saudi; any other country counts as non-Saudi (the Article 40 return ticket applies to non-Saudis only).",
			},
			{
				"fieldname": "ksa_residence_number",
				"fieldtype": "Data",
				"label": "Residence (Iqama) Number",
				"insert_after": "ksa_id_number",
				"length": 20,
				"description": "Residence permit number of an expatriate employee.",
			},
			{
				"fieldname": "ksa_residence_expiry",
				"fieldtype": "Date",
				"label": "Residence Expiry Date",
				"insert_after": "ksa_residence_number",
			},
		],
		"Leave Application": [
			{
				"fieldname": "ksa_pay_salary_in_advance",
				"fieldtype": "Check",
				"label": "Pay My Salary in Advance",
				"insert_after": "description",
				"description": "Ask HR to pay this month's salary before the leave starts.",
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


def after_install():
	after_migrate()


def remove_old_fields():
	"""Nationality used to be a Saudi / Non-Saudi list; it is now a link to Country."""
	name = "Employee-ksa_nationality_group"
	if frappe.db.exists("Custom Field", name):
		frappe.delete_doc("Custom Field", name, ignore_permissions=True, force=True)


def after_migrate():
	remove_old_fields()
	create_custom_fields(get_custom_fields(), ignore_validate=True, update=True)
	frappe.clear_cache(doctype="Employee")
	ensure_ticket_workflow()
	ensure_leaving_reasons()
	ensure_contract_print_format()


# Starting list for the final return ticket (Article 40). HR owns it (decision 22): it is created only
# while the list is empty, so reasons HR renamed or deleted don't come back.
LEAVING_REASONS = [
	{
		"reason": "End of Contract",
		"initiated_by": "Contract End",
		"legitimate": 0,
		"article": "Article 40, 55",
	},
	{
		"reason": "Termination by Employer",
		"initiated_by": "Employer",
		"legitimate": 0,
		"article": "Article 40, 75, 77",
	},
	{
		"reason": "Dismissal (Article 80)",
		"initiated_by": "Employer",
		"legitimate": 0,
		"article": "Article 40, 80",
	},
	{"reason": "Resignation", "initiated_by": "Employee", "legitimate": 0, "article": "Article 40"},
	{
		"reason": "Resignation for Employer Breach (Article 81)",
		"initiated_by": "Employee",
		"legitimate": 1,
		"article": "Article 40, 81",
	},
]


CONTRACT_PRINT_FORMAT = "KSA Employment Contract"


def contract_leave_rules():
	"""Leave rules shown in the employment contract, read from KSA Leave Settings (for Jinja templates)."""
	s = frappe.get_single("KSA Leave Settings")
	return frappe._dict(
		days_before_threshold=int(s.days_before_threshold or 0),
		days_after_threshold=int(s.days_after_threshold or 0),
		threshold_years=int(s.threshold_years or 0),
		min_service_months=int(s.min_service_months or 0),
	)


def ensure_contract_print_format():
	"""Employment contract print format on Employee (residence, annual leave, sick leave, other policies)."""
	with open(os.path.join(os.path.dirname(__file__), "contract_print_format.html"), encoding="utf-8") as f:
		html = f.read()
	if frappe.db.exists("Print Format", CONTRACT_PRINT_FORMAT):
		pf = frappe.get_doc("Print Format", CONTRACT_PRINT_FORMAT)
		pf.html = html
		pf.disabled = 0
		pf.save(ignore_permissions=True)
		return
	frappe.get_doc(
		{
			"doctype": "Print Format",
			"name": CONTRACT_PRINT_FORMAT,
			"doc_type": "Employee",
			"module": "KSA Leave Tickets",
			"print_format_type": "Jinja",
			"standard": "No",
			"custom_format": 1,
			"disabled": 0,
			"html": html,
		}
	).insert(ignore_permissions=True)


def ensure_leaving_reasons():
	if frappe.db.count("KSA Ticket Leaving Reason"):
		return
	for row in LEAVING_REASONS:
		frappe.get_doc({"doctype": "KSA Ticket Leaving Reason", **row}).insert(ignore_permissions=True)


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


def ensure_ticket_workflow():
	"""HR approves ticket requests (decision 17). Created once; an administrator's own workflow for
	this DocType, or later edits to this one, are left alone."""
	if frappe.db.exists("Workflow", {"document_type": "KSA Ticket Request"}):
		return
	for state, style in STATES.items():
		if not frappe.db.exists("Workflow State", state):
			frappe.get_doc(
				{"doctype": "Workflow State", "workflow_state_name": state, "style": style}
			).insert(ignore_permissions=True)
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
		{
			"state": "Draft",
			"action": "Send for Approval",
			"next_state": "Pending Approval",
			"allowed": role,
			"allow_self_approval": 1,
		}
		for role in ("Employee", "HR User", "HR Manager")
	] + [
		{
			"state": "Pending Approval",
			"action": "Approve",
			"next_state": "Approved",
			"allowed": "HR Manager",
			"allow_self_approval": 0,
		},
		{
			"state": "Pending Approval",
			"action": "Reject",
			"next_state": "Rejected",
			"allowed": "HR Manager",
			"allow_self_approval": 0,
		},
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


def before_uninstall():
	for doctype, fields in get_custom_fields().items():
		for field in fields:
			name = frappe.db.get_value("Custom Field", {"dt": doctype, "fieldname": field["fieldname"]})
			if name:
				frappe.delete_doc("Custom Field", name, ignore_permissions=True, force=True)
