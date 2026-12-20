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

scheduler_events = {
	"daily_long": [
		"ksa_leave_tickets.accrual.engine.scheduled_run",
		"ksa_leave_tickets.tickets.entitlements.scheduled_generate",
	],
}

doc_events = {
	"Leave Allocation": {
		"on_cancel": "ksa_leave_tickets.accrual.events.on_allocation_cancel",
	},
	"Leave Application": {
		"on_submit": "ksa_leave_tickets.accrual.events.on_leave_application_change",
		"on_cancel": "ksa_leave_tickets.accrual.events.on_leave_application_change",
	},
	"Attendance": {
		"on_submit": "ksa_leave_tickets.accrual.events.on_attendance_change",
		"on_cancel": "ksa_leave_tickets.accrual.events.on_attendance_change",
	},
	"Employee": {
		"on_update": "ksa_leave_tickets.accrual.events.on_employee_update",
	},
}

permission_query_conditions = {
	"KSA Leave Accrual Log": "ksa_leave_tickets.permissions.accrual_log_query",
	"KSA Ticket Entitlement": "ksa_leave_tickets.permissions.entitlement_query",
	"KSA Ticket Request": "ksa_leave_tickets.permissions.ticket_request_query",
}

has_permission = {
	"KSA Leave Accrual Log": "ksa_leave_tickets.permissions.employee_has_permission",
	"KSA Ticket Entitlement": "ksa_leave_tickets.permissions.employee_has_permission",
	"KSA Ticket Request": "ksa_leave_tickets.permissions.own_request_permission",
}

# the log keeps its history after an allocation is cancelled and deleted
ignore_links_on_delete = ["KSA Leave Accrual Log"]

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
