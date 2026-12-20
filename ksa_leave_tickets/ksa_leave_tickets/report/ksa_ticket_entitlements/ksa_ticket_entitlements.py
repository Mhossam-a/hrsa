"""Every ticket entitlement with its status, request and money."""

import frappe
from frappe import _
from frappe.utils import getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	columns = [
		{"fieldname": "name", "label": _("Entitlement"), "fieldtype": "Link", "options": "KSA Ticket Entitlement", "width": 140},
		{"fieldname": "employee", "label": _("Employee"), "fieldtype": "Link", "options": "Employee", "width": 120},
		{"fieldname": "employee_name", "label": _("Employee Name"), "fieldtype": "Data", "width": 160},
		{"fieldname": "ticket_policy", "label": _("Policy"), "fieldtype": "Link", "options": "KSA Ticket Policy", "width": 130},
		{"fieldname": "due_date", "label": _("Due"), "fieldtype": "Date", "width": 95},
		{"fieldname": "expiry_date", "label": _("Expires"), "fieldtype": "Date", "width": 95},
		{"fieldname": "days_left", "label": _("Days Left"), "fieldtype": "Int", "width": 80, "disable_total": 1},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 90},
		{"fieldname": "destination", "label": _("Destination"), "fieldtype": "Link", "options": "KSA Ticket Destination", "width": 120},
		{"fieldname": "travellers_summary", "label": _("Travellers"), "fieldtype": "Data", "width": 190},
		{"fieldname": "estimated_amount", "label": _("Estimated"), "fieldtype": "Currency", "options": "currency", "width": 110},
		{"fieldname": "ticket_request", "label": _("Request"), "fieldtype": "Link", "options": "KSA Ticket Request", "width": 130},
		{"fieldname": "settled_amount", "label": _("Approved Fare"), "fieldtype": "Currency", "options": "currency", "width": 115},
		{"fieldname": "settlement", "label": _("Settlement"), "fieldtype": "Data", "width": 120},
		{"fieldname": "currency", "label": _("Currency"), "fieldtype": "Link", "options": "Currency", "hidden": 1},
	]
	conditions = {}
	for key in ("company", "employee", "ticket_policy", "status"):
		if filters.get(key):
			conditions[key] = filters[key]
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
			"travellers_summary", "estimated_amount", "ticket_request", "currency",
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
		r.days_left = (getdate(r.expiry_date) - today).days if r.status in ("Available", "Requested") else None
		req = requests.get(r.ticket_request)
		if req:
			r.settled_amount = req.total_amount if req.docstatus == 1 else None
			r.settlement = _(req.settlement)
	return columns, rows
