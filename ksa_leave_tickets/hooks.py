app_name = "ksa_leave_tickets"
app_title = "KSA Leave & Tickets"
app_publisher = "Mhossam-a"
app_description = "Saudi annual leave accrual, travel tickets and leave salary advance on top of ERPNext HRMS"
app_email = "noreply@example.com"
app_license = "mit"

required_apps = ["frappe/erpnext", "frappe/hrms"]

after_install = "ksa_leave_tickets.setup.install.after_install"
after_migrate = "ksa_leave_tickets.setup.install.after_migrate"
before_uninstall = "ksa_leave_tickets.setup.install.before_uninstall"

doctype_js = {
	"Leave Application": "public/js/leave_application.js",
	"Employee": "public/js/employee.js",
}

scheduler_events = {
	"daily_long": [
		"ksa_leave_tickets.accrual.engine.scheduled_run",
		"ksa_leave_tickets.tickets.entitlements.scheduled_generate",
	],
}

_ADVANCE = "ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_leave_salary_advance.ksa_leave_salary_advance"

doc_events = {
	"Leave Allocation": {
		"on_cancel": "ksa_leave_tickets.accrual.events.on_allocation_cancel",
	},
	"Leave Application": {
		"validate": "ksa_leave_tickets.accrual.usage.validate_leave_application",
		"on_submit": [
			"ksa_leave_tickets.accrual.events.on_leave_application_change",
			"ksa_leave_tickets.tickets.leave.on_leave_submit",
		],
		"on_cancel": [
			"ksa_leave_tickets.accrual.events.on_leave_application_change",
			"ksa_leave_tickets.tickets.leave.on_leave_cancel",
		],
	},
	"Attendance": {
		"on_submit": "ksa_leave_tickets.accrual.events.on_attendance_change",
		"on_cancel": "ksa_leave_tickets.accrual.events.on_attendance_change",
	},
	"Employee": {
		"on_update": "ksa_leave_tickets.accrual.events.on_employee_update",
	},
	"Payroll Entry": {
		"validate": f"{_ADVANCE}.remove_advanced_employees",
		"on_cancel": f"{_ADVANCE}.allow_payroll_cancel",
		"on_trash": f"{_ADVANCE}.on_payroll_entry_trash",
	},
	"Salary Slip": {
		"after_insert": f"{_ADVANCE}.sync_salary_slip",
		"on_submit": f"{_ADVANCE}.sync_salary_slip",
		"on_cancel": f"{_ADVANCE}.sync_salary_slip",
		"on_trash": f"{_ADVANCE}.sync_salary_slip",
	},
}

permission_query_conditions = {
	"KSA Leave Accrual Log": "ksa_leave_tickets.permissions.accrual_log_query",
	"KSA Ticket Entitlement": "ksa_leave_tickets.permissions.entitlement_query",
	"KSA Ticket Request": "ksa_leave_tickets.permissions.ticket_request_query",
	"KSA Leave Salary Advance": "ksa_leave_tickets.permissions.salary_advance_query",
	"KSA Return Ticket Decision": "ksa_leave_tickets.permissions.return_ticket_query",
}

has_permission = {
	"KSA Leave Accrual Log": "ksa_leave_tickets.permissions.employee_has_permission",
	"KSA Ticket Entitlement": "ksa_leave_tickets.permissions.employee_has_permission",
	"KSA Ticket Request": "ksa_leave_tickets.permissions.own_request_permission",
	"KSA Leave Salary Advance": "ksa_leave_tickets.permissions.employee_has_permission",
	"KSA Return Ticket Decision": "ksa_leave_tickets.permissions.employee_has_permission",
}

# the log keeps its history after an allocation is cancelled and deleted; an advance survives the
# deletion of its draft Payroll Entry (it is marked Payroll Cancelled)
ignore_links_on_delete = ["KSA Leave Accrual Log", "KSA Leave Salary Advance"]

# shown in the ESS Hub mobile app when it is installed (ignored otherwise)
ess_hub_doctypes = [
	{
		"doctype": "KSA Leave Accrual Log",
		"label": "Leave Accrual",
		"label_ar": "استحقاق الإجازة",
		"icon": "calendar-plus",
		"group": "HR",
		"scope": "Mine",
		"allow_create": 0,
		"allow_edit": 0,
		"list_fields": "period_start,accrued_days,unpaid_days,status",
	},
	{
		"doctype": "KSA Ticket Request",
		"label": "Travel Tickets",
		"label_ar": "تذاكر السفر",
		"icon": "plane",
		"group": "Requests",
		"scope": "Mine",
		"allow_create": 1,
		"allow_edit": 1,
		"list_fields": "destination,travel_date,total_amount,status",
	},
	{
		"doctype": "KSA Ticket Entitlement",
		"label": "Ticket Entitlements",
		"label_ar": "استحقاق التذاكر",
		"icon": "badge-check",
		"group": "HR",
		"scope": "Mine",
		"allow_create": 0,
		"allow_edit": 0,
		"list_fields": "due_date,expiry_date,status,estimated_amount",
	},
]

# Helpers for Jinja print formats (the employment contract reads leave rules from KSA Leave Settings).
jinja = {"methods": ["ksa_leave_tickets.setup.install.contract_leave_rules"]}
