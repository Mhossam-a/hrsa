"""Ticket cost expected in a period: open entitlements plus the ones that will fall due.

Future entitlements are projected from each employee's date of joining and policy, priced with
today's fares and the family that will be eligible on the due date."""

import frappe
from frappe import _
from frappe.utils import add_months, getdate, today

from ksa_leave_tickets.reporting import card, currency_of
from ksa_leave_tickets.tickets.entitlements import ENTITLEMENT, POLICY, due_dates, estimate, shown, summarize


def execute(filters=None):
	filters = frappe._dict(filters or {})
	start = getdate(filters.from_date or today())
	end = getdate(filters.to_date or add_months(start, 12))
	columns = [
		{"fieldname": "employee", "label": _("Employee"), "fieldtype": "Link", "options": "Employee", "width": 140},
		{"fieldname": "employee_name", "label": _("Employee Name"), "fieldtype": "Data", "width": 160},
		{"fieldname": "due_date", "label": _("Due"), "fieldtype": "Date", "width": 115},
		{"fieldname": "month", "label": _("Month"), "fieldtype": "Data", "width": 80},
		{"fieldname": "source", "label": _("Source"), "fieldtype": "Data", "width": 110},
		{"fieldname": "destination", "label": _("Destination"), "fieldtype": "Link", "options": "KSA Ticket Destination", "width": 150},
		{"fieldname": "travellers", "label": _("Travellers"), "fieldtype": "Data", "width": 190},
		{"fieldname": "amount", "label": _("Estimated Cost"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "note", "label": _("Note"), "fieldtype": "Data", "width": 240},
		{"fieldname": "currency", "label": _("Currency"), "fieldtype": "Link", "options": "Currency", "hidden": 1},
	]
	rows = open_entitlements(filters, end) + projected(filters, start, end)
	rows.sort(key=lambda r: (r["due_date"], r["employee"]))
	return columns, rows, None, chart(rows), get_summary(rows, filters)


def open_entitlements(filters, end):
	conditions = {"status": ("in", ["Available", "Requested"]), "due_date": ("<=", end)}
	if filters.company:
		conditions["company"] = filters.company
	out = []
	for e in frappe.get_all(
		ENTITLEMENT,
		filters=conditions,
		fields=["employee", "employee_name", "due_date", "destination", "travellers_summary", "estimated_amount", "currency", "status", "expiry_date"],
	):
		out.append(
			{
				"employee": e.employee,
				"employee_name": e.employee_name,
				"due_date": e.due_date,
				"month": getdate(e.due_date).strftime("%Y-%m"),
				"source": _(e.status),
				"destination": e.destination,
				"travellers": shown(e.travellers_summary),
				"amount": e.estimated_amount,
				"note": _("Expires {0}").format(frappe.format(e.expiry_date, "Date")),
				"currency": e.currency,
			}
		)
	return out


def projected(filters, start, end):
	policies = {n: frappe.get_cached_doc(POLICY, n) for n in frappe.get_all(POLICY, {"disabled": 0}, pluck="name")}
	if not policies:
		return []
	conditions = {"status": "Active", "ksa_ticket_policy": ("in", list(policies))}
	if filters.company:
		conditions["company"] = filters.company
	out = []
	for emp in frappe.get_all(
		"Employee",
		filters=conditions,
		fields=["name", "employee_name", "company", "date_of_joining", "relieving_date", "ksa_ticket_policy", "ksa_ticket_destination"],
	):
		policy = policies[emp.ksa_ticket_policy]
		if policy.company and policy.company != emp.company:
			continue
		currency = frappe.get_cached_value("Company", emp.company, "default_currency")
		for _k, due in due_dates(getdate(emp.date_of_joining), max(int(policy.cycle_years or 1), 1), end):
			if due < start or due < getdate(policy.generate_from):
				continue
			if emp.relieving_date and due > getdate(emp.relieving_date):
				continue
			if frappe.db.exists(ENTITLEMENT, {"employee": emp.name, "due_date": due}):
				continue  # already counted above (or used / expired)
			amount, travellers, missing = estimate(emp.name, policy, emp.ksa_ticket_destination, due)
			note = ""
			if not emp.ksa_ticket_destination:
				note = _("No destination on the employee")
			elif missing:
				note = _("No fare for: {0}").format(", ".join(_(m) for m in missing))
			out.append(
				{
					"employee": emp.name,
					"employee_name": emp.employee_name,
					"due_date": due,
					"month": due.strftime("%Y-%m"),
					"source": _("Projected"),
					"destination": emp.ksa_ticket_destination,
					"travellers": summarize(travellers),
					"amount": amount,
					"note": note,
					"currency": currency,
					"needs_data": 1 if note else 0,
				}
			)
	return out


def chart(rows):
	by_month = {}
	for r in rows:
		by_month[r["month"]] = by_month.get(r["month"], 0) + (r["amount"] or 0)
	if not by_month:
		return None
	months = sorted(by_month)
	return {
		"data": {"labels": months, "datasets": [{"name": _("Estimated Cost"), "values": [by_month[m] for m in months]}]},
		"type": "bar",
		"fieldtype": "Currency",
	}


def get_summary(rows, filters):
	needs = sum(r.get("needs_data", 0) for r in rows)
	projected_rows = sum(1 for r in rows if r["source"] == _("Projected"))
	return [
		card(_("Estimated Cost"), sum(r["amount"] or 0 for r in rows), "Currency", "Blue", currency_of(rows, filters.company)),
		card(_("Open Entitlements"), len(rows) - projected_rows, "Int", "Green"),
		card(_("Will Fall Due"), projected_rows, "Int", "Orange"),
		card(_("Missing Fare or Destination"), needs, "Int", "Red" if needs else "Green"),
	]
