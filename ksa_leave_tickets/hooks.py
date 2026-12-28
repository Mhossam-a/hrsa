from frappe import __version__ as _frappe_version

app_name = "ksa_leave_tickets"
app_title = "KSA HR"
app_publisher = "Mhossam-a"
app_description = "Saudi HR on top of ERPNext HRMS: annual leave accrual, travel tickets, salary in advance, end of service, and an employee mobile app"
app_email = "noreply@example.com"
app_license = "mit"

required_apps = ["frappe/erpnext", "frappe/hrms"]

after_install = "ksa_leave_tickets.setup.install.after_install"
after_migrate = "ksa_leave_tickets.setup.install.after_migrate"
before_uninstall = "ksa_leave_tickets.setup.install.before_uninstall"
after_app_uninstall = [
	"ksa_leave_tickets.ksa_end_of_service.setup.after_other_app_uninstall",
	"ksa_leave_tickets.ksa_mobile_app.setup.after_other_app_uninstall",
]

if int(_frappe_version.split(".")[0]) >= 16:
	app_include_css = ["/assets/ksa_leave_tickets/css/rtl_charts.css"]  # its bar charts stretch an Arabic page

doctype_js = {
	"Leave Application": "public/js/leave_application.js",
	"Employee": "public/js/employee.js",
	"Salary Component": "public/js/salary_component.js",
	"Gratuity": "public/js/gratuity.js",
	"KSA HR Settings": ["public/js/mobile_settings.js", "public/js/paper.js"],
	"KSA Employment Contract": ["public/js/paper.js", "public/js/salary_box.js"],
	"Job Offer": ["public/js/paper.js", "public/js/salary_box.js", "public/js/job_offer.js"],
	"EOSB Provision Settings": "public/js/moved_settings.js",
	"ESS Hub Settings": "public/js/moved_settings.js",
}

# for the print formats (templates/print)
jinja = {
	"methods": [
		"ksa_leave_tickets.printing.ksa_print_font",
		"ksa_leave_tickets.printing.ksa_print_page",
		"ksa_leave_tickets.contracts.document.ksa_contract",
		"ksa_leave_tickets.offers.document.ksa_job_offer",
	]
}

# the years of the Saudi rule and the award by reason for leaving (KSA HR Settings)
override_doctype_class = {"Gratuity": "ksa_leave_tickets.ksa_end_of_service.award.KSAGratuity"}

# Navigation. v15: the workspace is a page under HR. v16: a "KSA HR" entry inside Frappe HR
# (desktop_icon/ and workspace_sidebar/ before 16.50, dock/ and the module's sidebar/ after it).
# KSA My Page has its own entry. The other two modules have no sidebar of their own; their screens are in the KSA HR one.
code_only_modules = {"KSA End of Service": ["KSA Leave Tickets"], "KSA Mobile App": ["KSA Leave Tickets"]}

# My Page: an employee without other work in the desk lands on it (KSA HR Settings, My Page tab)
on_session_creation = "ksa_leave_tickets.ksa_my_page.setup.on_session_creation"
boot_session = "ksa_leave_tickets.ksa_my_page.setup.boot_session"

# The mobile app: /ess (shell, manifest, service worker), without any www files.
page_renderer = ["ksa_leave_tickets.ksa_mobile_app.renderer.ESSPageRenderer"]

# v15 shows it on the apps page. On v16 this app is an entry of Frappe HR and has no slot of its own,
# and a route outside the desk would only send every user to the apps page after login; there the
# KSA HR menu opens it.
if _frappe_version.split(".")[0] == "15":
	add_to_apps_screen = [
		{
			"name": app_name,
			"logo": "/assets/ksa_leave_tickets/mobile/icons/icon-192.png",
			"title": "Mobile App",
			"route": "/ess",
		}
	]

# The mobile app was the stand-alone ess_hub app. Phones that still have its page open, and its page
# while it is still installed, call these names.
override_whitelisted_methods = {
	f"ess_hub.api.{method}": f"ksa_leave_tickets.ksa_mobile_app.api.{method}"
	for method in (
		"admin.get_config",
		"admin.save_config",
		"admin.form_fields",
		"admin.discover",
		"admin.add_doctypes",
		"admin.restore_defaults",
		"approvals.pending",
		"approvals.count",
		"approvals.act",
		"attendance.state",
		"attendance.checkin",
		"attendance.month",
		"attendance.holidays",
		"core.public_boot",
		"core.bootstrap",
		"core.dashboard",
		"core.notifications",
		"core.mark_notification_read",
		"core.profile",
		"custody.overview",
		"engine.meta",
		"engine.records",
		"engine.get",
		"engine.save",
		"engine.action",
		"engine.add_comment",
		"engine.remove_attachment",
		"engine.link_search",
		"leave.overview",
		"leave.preview",
		"leave.apply",
		"payroll.slips",
		"payroll.slip",
	)
}
# HRMS 16: the break-up of a job offer, with the amounts of the offer's own table
override_whitelisted_methods["hrms.hr.doctype.job_offer.job_offer.get_compensation_details"] = (
	"ksa_leave_tickets.offers.events.get_compensation_details"
)

# the app's documents in the Connections of the HRMS forms
override_doctype_dashboards = {
	"Employee": "ksa_leave_tickets.connections.employee",
	"Leave Application": "ksa_leave_tickets.connections.leave_application",
}

scheduler_events = {
	"daily_long": [
		"ksa_leave_tickets.accrual.engine.scheduled_run",
		"ksa_leave_tickets.tickets.entitlements.scheduled_generate",
		"ksa_leave_tickets.residency.alerts.run",
		"ksa_leave_tickets.ksa_end_of_service.doctype.eosb_provision.eosb_provision.auto_create",
	],
}

_ADVANCE = "ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_leave_salary_advance.ksa_leave_salary_advance"

doc_events = {
	"DocType": {
		"after_insert": "ksa_leave_tickets.ksa_mobile_app.discovery.on_doctype_created",
		"on_trash": "ksa_leave_tickets.ksa_mobile_app.discovery.on_doctype_trashed",
	},
	"Leave Allocation": {
		"on_cancel": "ksa_leave_tickets.accrual.events.on_allocation_cancel",
	},
	"Leave Application": {
		"validate": [
			"ksa_leave_tickets.accrual.usage.validate_leave_application",
			"ksa_leave_tickets.leaves.rules.validate",
		],
		"on_submit": [
			"ksa_leave_tickets.accrual.events.on_leave_application_change",
			"ksa_leave_tickets.tickets.leave.on_leave_submit",
			f"{_ADVANCE}.on_leave_approved",
		],
		"on_cancel": [
			"ksa_leave_tickets.accrual.events.on_leave_application_change",
			"ksa_leave_tickets.tickets.leave.on_leave_cancel",
		],
	},
	"Leave Type": {
		"validate": "ksa_leave_tickets.leaves.rules.validate_type",
	},
	"Attendance": {
		"on_submit": "ksa_leave_tickets.accrual.events.on_attendance_change",
		"on_cancel": "ksa_leave_tickets.accrual.events.on_attendance_change",
	},
	"Employee": {
		"validate": [
			"ksa_leave_tickets.accrual.events.validate_employee_categories",
			"ksa_leave_tickets.insurance.employee.validate",
			"ksa_leave_tickets.residency.documents.validate_employee",
		],
		"on_update": "ksa_leave_tickets.accrual.events.on_employee_update",
	},
	"Job Offer": {
		"validate": "ksa_leave_tickets.offers.events.validate",
	},
	"Journal Entry": {
		"validate": "ksa_leave_tickets.ksa_end_of_service.events.journal_entry_validate",
		"on_submit": "ksa_leave_tickets.ksa_end_of_service.events.journal_entry_on_submit",
		"before_cancel": "ksa_leave_tickets.ksa_end_of_service.events.journal_entry_before_cancel",
		"on_trash": "ksa_leave_tickets.ksa_end_of_service.events.journal_entry_on_trash",
	},
	"Gratuity Rule": {
		"on_update": "ksa_leave_tickets.ksa_end_of_service.setup.remember_ksa_rules",
	},
	"Payroll Entry": {
		"validate": f"{_ADVANCE}.remove_advanced_employees",
		"on_cancel": f"{_ADVANCE}.allow_payroll_cancel",
		"on_trash": f"{_ADVANCE}.on_payroll_entry_trash",
	},
	"Salary Slip": {
		"get_emp_and_working_day_details": "ksa_leave_tickets.leaves.slip.on_details",  # asked by the form
		"before_validate": "ksa_leave_tickets.leaves.slip.before_validate",
		"validate": [
			"ksa_leave_tickets.leaves.slip.on_validate",  # first: it changes the payment days
			"ksa_leave_tickets.insurance.slip.on_validate",
		],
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

# in the mobile app; any other app can publish its own DocTypes with the same hook (see
# ksa_mobile_app.setup.publish_hook_doctypes)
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
