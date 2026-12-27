export default {
	// general
	yes: "Yes", no: "No", cancel: "Cancel", confirm: "Confirm", done: "Done", close: "Close", clear: "Clear",
	choose: "Choose…", search: "Search", retry: "Try again", today: "Today", tomorrow: "Tomorrow",
	nothing_found: "Nothing found", offline: "You are offline", no_employee: "Your user is not linked to an active Employee record. Ask HR to link it.",
	"err.load": "Could not load this page", "err.offline": "No connection. Please try again.",

	// tabs & modules
	"tab.home": "Home", "tab.attendance": "Attendance", "tab.services": "Services", "tab.inbox": "Inbox", "tab.me": "Me",
	"mod.attendance": "Attendance", "mod.leave": "Leaves", "mod.payslips": "Payslips", "mod.custody": "Custody",
	"mod.approvals": "Approvals", "mod.holidays": "Holidays",
	"group.Main": "Main", "group.Requests": "Requests", "group.Finance": "Finance", "group.HR": "HR", "group.Assets": "Assets", "group.Other": "Other",

	// greeting & home
	"hi.night": "Working late?", "hi.morning": "Good morning", "hi.afternoon": "Good afternoon", "hi.evening": "Good evening",
	"home.quick": "Quick access", "home.all": "All services", "home.upcoming": "Coming up", "home.recent": "My recent requests",
	"tile.leave": "Leave balance", "tile.leave_of": "{type} left", "tile.approvals": "Waiting for you", "tile.new": "New",
	"tile.payslip": "{month} payslip", "tile.no_payslip": "No payslip yet", "tile.custody": "Items in my custody",
	"ev.birthday": "{name}'s birthday", "ev.my_birthday": "Your birthday 🎂", "ev.anniv": "{name} · {y} years with us",

	// check-in
	"checkin.in": "Check in", "checkin.out": "Check out", "checkin.working": "Working", "checkin.done_today": "Checked out", "checkin.not_yet": "Not checked in",
	"checkin.since": "In since {time}", "checkin.left_at": "Left at {time}",
	"checkin.sheet_in": "Check in", "checkin.sheet_out": "Check out", "checkin.confirm_in": "Confirm check-in", "checkin.confirm_out": "Confirm check-out",
	"checkin.ok_in": "You're checked in", "checkin.ok_out": "You're checked out", "checkin.outside_flag": "Recorded outside the workplace area",
	"geo.locating": "Finding your location…", "geo.wait": "Keep the app open for a moment", "geo.found": "Location found",
	"geo.inside": "You are at the workplace", "geo.outside": "You are outside the workplace",
	"geo.distance": "{m} m away (limit {r} m)", "geo.accuracy": "accuracy ±{m} m", "geo.blocked": "Check-in is only allowed within {r} m of the workplace.",
	"geo.denied": "Location is unavailable", "geo.optional": "Location is optional", "geo.required_hint": "Allow location access in your browser settings, then try again.",
	"geo.skip_hint": "You can continue without location.", "geo.retry": "Try again",

	// attendance
	"att.present": "Present", "att.absent": "Absent", "att.leave": "On leave", "att.late": "Late", "att.hours": "Hours", "att.hours_short": "Hours",
	"att.request": "Request attendance correction", "att.no_logs": "No check-ins on this day", "att.provisional": "Pending calculation",

	// leave
	"leave.apply": "Apply for leave", "leave.history": "My requests", "leave.none": "No leave requests yet", "leave.none_hint": "Your requests and their status will show up here.",
	"leave.no_alloc": "No leave allocation found for you.", "leave.used_of": "{used} used of {total}", "leave.pending_days": "{n} pending", "leave.days": "{n} days",
	"leave.type": "Leave type", "leave.left": "{n} left", "leave.unpaid": "Unpaid", "leave.from": "From", "leave.to": "To",
	"leave.half_day": "Half day", "leave.half_day_date": "Half-day date", "leave.duration": "Days", "leave.balance_after": "Balance after",
	"leave.overlap": "Overlaps with {name}", "leave.insufficient": "Not enough balance for this leave type.", "leave.reason": "Reason", "leave.reason_ph": "Optional note for your manager",
	"leave.approver": "Will be approved by", "leave.submit": "Send request", "leave.sent": "Request {name} sent for approval",

	// payslips
	"pay.total_year": "Net pay in {y}", "pay.count": "{n} payslips", "pay.none": "No payslips yet", "pay.none_hint": "Published payslips will appear here.",
	"pay.net": "Net pay", "pay.earnings": "Earnings", "pay.deductions": "Deductions", "pay.outside": "Shown only, not in the total", "pay.payment_days": "Payment days", "pay.lwp": "Leave without pay",
	"pay.structure": "Salary structure", "pay.posting": "Posted on", "pay.download": "Download PDF",

	// custody
	"cus.assets": "Assets", "cus.advances": "Cash", "cus.history": "History", "cus.none_assets": "No assets in your custody", "cus.none_assets_hint": "Devices and equipment assigned to you will show up here.",
	"cus.none_adv": "No cash advances", "cus.none_adv_hint": "Petty cash and advances given to you will show up here.", "cus.none_hist": "No movements yet",
	"cus.outstanding": "Outstanding cash with you", "cus.paid": "Received", "cus.claimed": "Settled", "cus.balance": "Balance",
	"mv.Issue": "Issued to you", "mv.Receipt": "Received", "mv.Transfer": "Transferred",

	// inbox
	"inbox.approvals": "To approve", "inbox.notifications": "Notifications", "inbox.none": "All caught up", "inbox.none_hint": "Requests waiting for your decision will appear here.",
	"inbox.approve": "Approve", "inbox.reject": "Reject", "inbox.review": "Review", "inbox.approved": "Approved", "inbox.rejected": "Rejected",
	"inbox.reject_title": "Reject request", "inbox.reason": "Reason (optional)", "inbox.reason_ph": "Tell the employee why", "inbox.no_notes": "No notifications", "inbox.read_all": "Mark all as read",

	// holidays
	"hol.show_offs": "Show weekly days off", "hol.none": "No holidays found", "hol.weekly_off": "Weekly day off", "hol.next": "Next",

	// generic list/form
	"list.mine": "Mine", "list.all": "All", "list.empty": "Nothing here yet", "list.empty_hint": "Tap + to create the first one.", "list.new": "New",
	"form.new": "New {name}", "form.edit": "Edit", "form.save": "Save", "form.create": "Create", "form.submit": "Submit", "form.cancel_doc": "Cancel document", "form.delete": "Delete",
	"form.more": "More", "form.confirm": "Are you sure?", "form.confirm_submit": "This will submit the document for processing.", "form.confirm_cancel": "This will cancel the submitted document.",
	"form.confirm_delete": "This will permanently delete the document.", "form.required": "Please fill the highlighted fields", "form.saved": "Saved", "form.deleted": "Deleted", "form.done": "Done",
	"form.read_only": "You have view-only access", "form.attachments": "Attachments", "form.add_file": "Add attachment", "form.comments": "Comments", "form.comment_ph": "Write a comment…",
	"attach.choose": "Choose a file", "table.add": "Add row", "table.empty": "No rows",

	// login & profile
	"login.sub": "Your work, in your pocket", "login.user": "Username or email", "login.user_ph": "name@company.com", "login.password": "Password", "login.submit": "Sign in",
	"login.invalid": "Wrong username or password", "login.twofa": "Two-factor sign-in isn't supported here yet. Please sign in from the desk first.", "login.note": "Use the same account as your ERPNext.",
	"pro.id": "Employee ID", "pro.department": "Department", "pro.manager": "Reports to", "pro.joined": "Joined", "pro.email": "Email", "pro.phone": "Phone", "pro.branch": "Branch",
	"pro.preferences": "Preferences", "pro.language": "Language", "pro.theme": "Appearance", "pro.auto": "Auto", "pro.light": "Light", "pro.dark": "Dark",
	"pro.account": "Account", "pro.install": "Install the app", "pro.install_ios": "Tap the Share button in Safari, then “Add to Home Screen”.", "pro.install_other": "Open the browser menu and choose “Install app” or “Add to Home screen”.",
	"pro.password": "Change password", "pro.pw_old": "Current password", "pro.pw_new": "New password", "pro.pw_again": "Repeat new password", "pro.pw_short": "Use at least 8 characters",
	"pro.pw_mismatch": "Passwords do not match", "pro.pw_ok": "Password changed", "pro.desk": "Open ERPNext desk", "pro.logout": "Sign out",

	// admin
	"admin.title": "App control center", "admin.title_short": "Control", "admin.modules": "Modules", "admin.look": "Look", "admin.checkin": "Check-in", "admin.privacy": "Rules",
	"admin.modules_hint": "Choose what employees see and in which order. Native permissions still decide who can open what.",
	"admin.new_found": "{n} DocTypes can be published", "admin.new_found_hint": "Tap to review and add them to the app", "admin.add_doctype": "Add a DocType", "admin.search_doctype": "Search any DocType",
	"admin.suggested": "Suggested: linked to Employee or created by you", "admin.employee_linked": "Employee", "admin.custom": "Custom", "admin.added": "{name} added", "admin.builtin": "Built-in screen",
	"admin.save": "Save changes", "admin.saved": "Saved. The app is updated.", "admin.label_en": "Label (English)", "admin.label_ar": "Label (Arabic)", "admin.color": "Color", "admin.icon": "Icon", "admin.group": "Group",
	"admin.scope": "Who sees which records", "admin.scope_mine": "Own records", "admin.scope_all": "All permitted", "admin.scope_mine_hint": "Employees see only their own records.", "admin.scope_all_hint": "Shows everything Frappe permissions allow.",
	"admin.allow_create": "Allow new", "admin.allow_edit": "Allow edit", "admin.list_fields": "Fields on list cards", "admin.list_fields_hint": "Comma-separated field names. Empty = DocType list columns.",
	"admin.role": "Only for role", "admin.role_hint": "Optional. On top of normal permissions.",
	"admin.primary": "Primary color", "admin.accent": "Accent color", "admin.preview": "Preview", "admin.title_en": "App name (English)", "admin.title_ar": "App name (Arabic)", "admin.def_theme": "Default appearance", "admin.def_lang": "Default language",
	"admin.enable_checkin": "Allow check-in from the app", "admin.require_location": "Require location", "admin.geofence": "Limit to the workplace area (geofence)",
	"admin.lat": "Latitude", "admin.lon": "Longitude", "admin.use_location": "Use my current location", "admin.loc_set": "Workplace location set", "admin.radius": "Allowed radius", "admin.m": "m",
	"admin.allow_outside": "Accept outside the area (flagged)", "admin.min_gap": "Seconds between two check-ins", "admin.stale": "Forgotten check-out after (hours)", "admin.stale_hint": "An open check-in older than this is treated as forgotten, so the next tap is a check-in.",
	"admin.p_events": "Colleague birthdays & anniversaries", "admin.p_events_hint": "Shows names and photos even to employees who cannot read Employee records.",
	"admin.p_custody": "Always show own custody", "admin.p_custody_hint": "Even if the role has no read permission on Asset.",
	"admin.p_mask": "Hide salary amounts until tapped", "admin.p_mask_hint": "Protects against shoulder surfing.",
	"admin.p_auto": "Auto-add new DocTypes", "admin.p_auto_hint": "DocTypes created from the UI appear in the app automatically.",

	// statuses
	"st.Open": "Open", "st.Approved": "Approved", "st.Rejected": "Rejected", "st.Cancelled": "Cancelled", "st.Draft": "Draft", "st.Submitted": "Submitted", "st.Paid": "Paid", "st.Unpaid": "Unpaid",
	"st.Present": "Present", "st.Absent": "Absent", "st.On Leave": "On leave", "st.Half Day": "Half day", "st.Holiday": "Holiday", "st.Work From Home": "Remote", "st.No Record": "No record",
	"st.Active": "Active", "st.Issued": "Issued", "st.Returned": "Returned", "st.Claimed": "Claimed", "st.In Use": "In use", "st.In Maintenance": "In maintenance", "st.Scrapped": "Scrapped", "st.Sold": "Sold",
	"st.Partially Depreciated": "Partly depreciated", "st.Fully Depreciated": "Fully depreciated", "st.Closed": "Closed", "st.Pending": "Pending", "st.Replied": "Replied", "st.Resolved": "Resolved",
	"form.period": "Period", "form.details": "Details", "form.activity": "Activity", "tl.created": "Request created", "leave.waiting": "Waiting for approval", "leave.approval": "Approval",
	"admin.forms": "Forms", "admin.forms_hint": "Choose what every request shows: hide fields, rename labels and pick the highlighted facts.",
	"admin.forms_cosmetic": "Hiding is visual only. Who may read a field is still decided by Frappe permissions.", "admin.forms_custom": "Customized", "admin.forms_default": "Default look",
	"admin.forms_customize": "Customize", "admin.forms_other": "Customize another DocType", "admin.fields_search": "Search fields", "admin.field_hidden": "Hidden", "admin.field_auto": "Hidden automatically (technical)",
	"admin.field_required": "Required: cannot be hidden", "admin.highlights": "Highlighted facts", "admin.highlights_hint": "Up to 6 fields shown large at the top. Leave empty for an automatic pick.",
	"admin.form_parts": "Show on the request", "admin.part_timeline": "Activity timeline", "admin.part_comments": "Comments", "admin.part_attachments": "Attachments", "admin.reset_form": "Reset to default",
	"admin.field_label_en": "Label", "admin.field_label_ar": "Arabic label", "admin.fields": "Fields", "admin.n_hidden": "{n} hidden", "admin.pinned": "Highlighted",
	"admin.auto_pick": "(automatic)",
	"leave.balance": "Current balance",
	"leave.adjust": "Adjust length", "leave.less": "One day less", "leave.more": "One day more",
	"admin.tile_style": "Icon tiles", "admin.tile_unified": "Unified (brand color)", "admin.tile_colorful": "Colorful", "admin.tile_style_hint": "Unified keeps every tile in the brand color for a calm, professional look. Colorful uses each module's own color.",
	"admin.home_blocks": "Home screen", "admin.home_checkin": "Check-in card", "admin.home_stats": "Summary tiles", "admin.home_quick": "Quick access", "admin.home_events": "Upcoming (holidays, birthdays)", "admin.home_recent": "Recent requests",
	"leave.zero_days": "These dates contain no leave days (weekend or holiday). Pick other dates.",
	"form.unsaved": "You have unsaved changes. Leave without saving?",
	"err.timeout": "The connection is slow. Please try again.", "form.pdf": "Download PDF",
	"offline.title": "No connection", "offline.hint": "Check your internet connection and try again.",
	back: "Back",
}
