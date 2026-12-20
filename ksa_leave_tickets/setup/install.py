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


def after_migrate():
	create_custom_fields(get_custom_fields(), ignore_validate=True, update=True)
	frappe.clear_cache(doctype="Employee")


def before_uninstall():
	for doctype, fields in get_custom_fields().items():
		for field in fields:
			name = frappe.db.get_value("Custom Field", {"dt": doctype, "fieldname": field["fieldname"]})
			if name:
				frappe.delete_doc("Custom Field", name, ignore_permissions=True, force=True)
