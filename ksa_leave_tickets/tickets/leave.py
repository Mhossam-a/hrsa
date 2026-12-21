"""Proof of leave: a ticket (or its cash) is given only for an annual leave the employee takes.

The ticket request links to the Leave Application. When the link is left empty the server picks
the leave that covers the departure date, so the mobile app needs nothing extra. The request can
be saved while the leave is still waiting for approval, but it can't be approved before the leave
is approved. If HR amends the leave, the request moves to the amended one."""

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate

REQUEST = "KSA Ticket Request"
ACTIVE_LEAVE = ("Open", "Approved")


def ticket_leave_types():
	"""The leave types that can carry a ticket: the annual type of KSA Leave Settings, or any paid type."""
	annual = frappe.db.get_single_value("KSA Leave Settings", "annual_leave_type")
	if annual:
		return [annual]
	return frappe.get_all("Leave Type", filters={"is_lwp": 0, "is_compensatory": 0}, pluck="name")


def get_leave(name):
	leave = frappe.db.get_value(
		"Leave Application",
		name,
		["name", "employee", "leave_type", "from_date", "to_date", "total_leave_days", "docstatus", "status"],
		as_dict=True,
	)
	if not leave:
		frappe.throw(_("Leave Application {0} not found").format(name))
	return leave


def active_requests(leave_application, exclude=None):
	filters = {
		"leave_application": leave_application,
		"docstatus": ("<", 2),
		"status": ("not in", ("Rejected", "Cancelled")),
	}
	if exclude:
		filters["name"] = ("!=", exclude)
	return frappe.get_all(REQUEST, filters=filters, pluck="name")


def margin(policy):
	return cint(policy.leave_margin_days) if policy.get("leave_margin_days") is not None else 2


def find_leave(req):
	"""The employee's annual leave for this request: the one covering the departure date, or with
	no departure date (cash in lieu) the first one that hasn't ended by the request date."""
	filters = {
		"employee": req.employee,
		"leave_type": ("in", ticket_leave_types() or [""]),
		"docstatus": ("<", 2),
		"status": ("in", ACTIVE_LEAVE),
	}
	if req.travel_date:
		day = getdate(req.travel_date)
		filters["from_date"] = ("<=", add_days(day, margin(req.policy)))
		filters["to_date"] = (">=", day)
	else:
		filters["to_date"] = (">=", getdate(req.posting_date))
	rows = frappe.get_all(
		"Leave Application",
		filters=filters,
		fields=["name", "status", "from_date"],
		order_by="from_date",
		ignore_permissions=True,  # the employee's own leaves; the link is checked again below
	)
	# approved leaves first, then the earliest; skip leaves another request already uses
	rows.sort(key=lambda r: (r.status != "Approved", getdate(r.from_date)))
	for row in rows:
		if not active_requests(row.name, exclude=req.name if not req.is_new() else None):
			return row.name
	if req.travel_date:
		frappe.throw(
			_(
				"There is no annual leave for {0} that covers the departure date {1}. Apply for the annual leave first, then request the ticket."
			).format(req.employee_name or req.employee, frappe.format(req.travel_date, "Date")),
			title=_("Annual Leave Needed"),
		)
	frappe.throw(
		_("There is no upcoming annual leave for {0}. Apply for the annual leave first, then request the ticket.").format(
			req.employee_name or req.employee
		),
		title=_("Annual Leave Needed"),
	)


def check_leave(req, leave, approved=False):
	if leave.employee != req.employee:
		frappe.throw(_("Leave Application {0} belongs to another employee").format(leave.name))
	if leave.docstatus == 2 or leave.status in ("Rejected", "Cancelled"):
		frappe.throw(
			_("Leave Application {0} is {1}. Link the employee's current annual leave.").format(leave.name, _(leave.status))
		)
	if approved and (leave.docstatus != 1 or leave.status != "Approved"):
		frappe.throw(_("Leave Application {0} must be approved and submitted first").format(leave.name))
	if leave.leave_type not in ticket_leave_types():
		frappe.throw(_("Leave Application {0} is {1}. Tickets are given with the annual leave.").format(leave.name, leave.leave_type))
	min_days = cint(req.policy.get("min_leave_days"))
	if min_days and flt(leave.total_leave_days) < min_days:
		frappe.throw(
			_("Leave Application {0} is {1} days. Ticket Policy {2} gives a ticket only with an annual leave of at least {3} days.").format(
				leave.name, f"{flt(leave.total_leave_days):g}", req.policy.name, min_days
			)
		)
	ent = req.entitlement_doc
	if ent.due_date and getdate(leave.to_date) < getdate(ent.due_date):
		frappe.throw(
			_("Leave Application {0} ended before entitlement {1} fell due on {2}").format(
				leave.name, ent.name, frappe.format(ent.due_date, "Date")
			)
		)
	days = margin(req.policy)
	start, end = getdate(leave.from_date), getdate(leave.to_date)
	if req.travel_date and not (add_days(start, -days) <= getdate(req.travel_date) <= end):
		frappe.throw(
			_("The departure date {0} is outside the leave ({1} to {2}).").format(
				frappe.format(req.travel_date, "Date"), frappe.format(start, "Date"), frappe.format(end, "Date")
			)
		)
	if req.return_date and getdate(req.return_date) > add_days(end, days):
		frappe.throw(
			_("The return date {0} is after the leave ends on {1}. Extend the leave or change the return date.").format(
				frappe.format(req.return_date, "Date"), frappe.format(end, "Date")
			)
		)
	other = active_requests(leave.name, exclude=req.name)
	if other:
		frappe.throw(_("Leave Application {0} already has ticket request {1}").format(leave.name, other[0]))


# ---------------------------------------------------------------------- Leave Application events


def _comment(request, text):
	frappe.get_doc(
		{
			"doctype": "Comment",
			"comment_type": "Info",
			"reference_doctype": REQUEST,
			"reference_name": request,
			"content": text,
		}
	).insert(ignore_permissions=True)


def on_leave_cancel(doc, method=None):
	requests = active_requests(doc.name)
	if not requests:
		return
	# Frappe refuses to cancel a document that a submitted one links to. Amending a leave (to change
	# its dates) needs the cancel, so allow it and move the request to the amended leave on submit.
	doc.ignore_linked_doctypes = (*(doc.get("ignore_linked_doctypes") or ()), REQUEST)
	for name in requests:
		_comment(
			name,
			_("Leave Application {0} was cancelled. If it is amended, this request moves to the amended leave.").format(doc.name),
		)
	frappe.msgprint(
		_("Ticket request {0} is linked to this leave. Amend the leave to keep it, or review the request.").format(
			", ".join(requests)
		),
		indicator="orange",
		alert=True,
	)


def on_leave_submit(doc, method=None):
	if doc.amended_from:
		for name in active_requests(doc.amended_from):
			frappe.db.set_value(
				REQUEST,
				name,
				{"leave_application": doc.name, "leave_from_date": doc.from_date, "leave_to_date": doc.to_date},
			)
			_comment(name, _("Moved from Leave Application {0} to the amended {1}.").format(doc.amended_from, doc.name))
			req = frappe.db.get_value(REQUEST, name, ["travel_date", "ticket_policy"], as_dict=True)
			days = margin(frappe.get_cached_doc("KSA Ticket Policy", req.ticket_policy))
			if req.travel_date and not (
				add_days(getdate(doc.from_date), -days) <= getdate(req.travel_date) <= getdate(doc.to_date)
			):
				text = _("Ticket request {0}: the departure date {1} is now outside the leave. Review the request.").format(
					name, frappe.format(req.travel_date, "Date")
				)
				_comment(name, text)
				frappe.msgprint(text, indicator="orange")
	if doc.status != "Approved":
		for name in active_requests(doc.name):
			_comment(name, _("Leave Application {0} was {1}. This request can't be approved.").format(doc.name, _(doc.status)))


@frappe.whitelist()
def get_for_leave(leave_application):
	"""Ticket requests of a leave, and whether the employee can still request one (for the leave form)."""
	leave = frappe.get_doc("Leave Application", leave_application)
	leave.check_permission("read")
	requests = frappe.get_all(
		REQUEST,
		filters={"leave_application": leave.name, "docstatus": ("<", 2)},
		fields=["name", "status", "settlement", "travel_date", "total_amount", "currency"],
		order_by="creation",
	)
	entitlement = None
	if leave.docstatus < 2 and leave.status in ACTIVE_LEAVE and leave.leave_type in ticket_leave_types():
		rows = frappe.get_all(
			"KSA Ticket Entitlement",
			filters={
				"employee": leave.employee,
				"status": "Available",
				"expiry_date": (">=", getdate()),
				"due_date": ("<=", leave.to_date),
			},
			pluck="name",
			order_by="due_date",
			limit=1,
		)
		entitlement = rows[0] if rows else None
	active = [r for r in requests if r.status not in ("Rejected", "Cancelled")]
	return {"requests": requests, "entitlement": entitlement if not active else None}
