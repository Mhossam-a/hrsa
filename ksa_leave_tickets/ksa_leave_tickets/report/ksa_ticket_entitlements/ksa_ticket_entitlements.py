"""Every ticket entitlement with its status, request and money."""

import frappe
from frappe import _
from frappe.utils import getdate

from ksa_leave_tickets.reporting import BLUE, GREEN, GREY, ORANGE, RED, card, chart, currency_of, group
from ksa_leave_tickets.tickets.entitlements import shown

STATUS_COLORS = {"Available": GREEN, "Requested": BLUE, "Used": GREY, "Cashed": ORANGE, "Expired": RED, "Cancelled": "#5e64ff"}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	columns = [
		{"fieldname": "name", "label": _("Entitlement"), "fieldtype": "Link", "options": "KSA Ticket Entitlement", "width": 150},
		{"fieldname": "employee", "label": _("Employee"), "fieldtype": "Link", "options": "Employee", "width": 140},
		{"fieldname": "employee_name", "label": _("Employee Name"), "fieldtype": "Data", "width": 160},
		{"fieldname": "ticket_policy", "label": _("Policy"), "fieldtype": "Link", "options": "KSA Ticket Policy", "width": 150},
		{"fieldname": "due_date", "label": _("Due"), "fieldtype": "Date", "width": 115},
		{"fieldname": "expiry_date", "label": _("Expires"), "fieldtype": "Date", "width": 115},
		{"fieldname": "days_left", "label": _("Days Left"), "fieldtype": "Int", "width": 115, "disable_total": 1},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Select", "width": 90},
		{"fieldname": "destination", "label": _("Destination"), "fieldtype": "Link", "options": "KSA Ticket Destination", "width": 150},
		{"fieldname": "travellers_summary", "label": _("Tickets For"), "fieldtype": "Data", "width": 190},
		{"fieldname": "people", "label": _("Number of Tickets"), "fieldtype": "Int", "width": 85},
		{"fieldname": "estimated_amount", "label": _("Estimated"), "fieldtype": "Currency", "options": "currency", "width": 110},
		{"fieldname": "ticket_request", "label": _("Request"), "fieldtype": "Link", "options": "KSA Ticket Request", "width": 150},
		{"fieldname": "settled_amount", "label": _("Approved Fare"), "fieldtype": "Currency", "options": "currency", "width": 115},
		{"fieldname": "settlement", "label": _("Settlement"), "fieldtype": "Select", "width": 120},
		{"fieldname": "currency", "label": _("Currency"), "fieldtype": "Link", "options": "Currency", "hidden": 1},
	]
	conditions = {}
	for key in ("company", "employee", "ticket_policy", "status"):
		if filters.get(key):
			conditions[key] = filters[key]
	if filters.tickets_for:
		conditions["people"] = (">", 1) if filters.tickets_for == "With Family" else ("<=", 1)
	if filters.from_date:
		conditions["due_date"] = (">=", filters.from_date)
	if filters.to_date:
		conditions.setdefault("due_date", ("<=", filters.to_date))
		if filters.from_date:
			conditions["due_date"] = ("between", [filters.from_date, filters.to_date])
	rows = frappe.get_list(
		"KSA Ticket Entitlement",
		filters=conditions,
		fields=[
			"name", "employee", "employee_name", "ticket_policy", "due_date", "expiry_date", "status", "destination",
			"travellers_summary", "people", "partly_used", "estimated_amount", "ticket_request", "currency",
		],
		order_by="due_date asc",
		limit_page_length=0,
	)
	requests = {}
	names = [r.ticket_request for r in rows if r.ticket_request]
	if names:
		for req in frappe.get_all(
			"KSA Ticket Request", filters={"name": ("in", names)}, fields=["name", "total_amount", "settlement", "docstatus"]
		):
			requests[req.name] = req
	today = getdate()
	for r in rows:
		r.travellers_summary = shown(r.travellers_summary)
		if r.partly_used:
			r.travellers_summary = _("Still waiting: {0}").format(r.travellers_summary)
		r.days_left = (getdate(r.expiry_date) - today).days if r.status in ("Available", "Requested") else None
		req = requests.get(r.ticket_request)
		if req:
			r.settled_amount = req.total_amount if req.docstatus == 1 else None
			r.settlement = _(req.settlement)
	return columns, rows, None, get_chart(rows), get_summary(rows, filters)


def get_summary(rows, filters):
	count = lambda *statuses: sum(1 for r in rows if r.status in statuses)  # noqa: E731
	expiring = sum(1 for r in rows if r.days_left is not None and r.days_left <= 30)
	open_value = sum(r.estimated_amount or 0 for r in rows if r.status in ("Available", "Requested"))
	return [
		card(_("Available"), count("Available"), "Int", "Green"),
		card(_("Available, With Family"), sum(1 for r in rows if r.status == "Available" and (r.people or 0) > 1), "Int", "Green"),
		card(_("Requested"), count("Requested"), "Int", "Blue"),
		card(_("Used or Cashed"), count("Used", "Cashed"), "Int", "Grey"),
		card(_("Expired"), count("Expired"), "Int", "Red" if count("Expired") else "Grey"),
		card(_("Expiring in 30 Days"), expiring, "Int", "Orange" if expiring else "Green"),
		card(_("Open Value"), open_value, "Currency", "Blue", currency_of(rows, filters.company)),
	]


def get_chart(rows):
	counts = group(rows, "status")
	return chart(
		[_(k) for k in counts],
		[(_("Entitlements"), counts.values())],
		kind="donut",
		colors=[STATUS_COLORS.get(k, GREY) for k in counts],
	)
