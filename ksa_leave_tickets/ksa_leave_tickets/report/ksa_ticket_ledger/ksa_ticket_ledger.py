"""The ticket account of each employee: tickets that fell due, went out or were lost, and the balance after each."""

import frappe
from frappe import _

from ksa_leave_tickets.reporting import card
from ksa_leave_tickets.tickets import ledger as book


def execute(filters=None):
	filters = frappe._dict(filters or {})
	columns = [
		{"fieldname": "date", "label": _("Date"), "fieldtype": "Date", "width": 110},
		{"fieldname": "employee", "label": _("Employee"), "fieldtype": "Link", "options": "Employee", "width": 140},
		{"fieldname": "employee_name", "label": _("Employee Name"), "fieldtype": "Data", "width": 170},
		{"fieldname": "movement", "label": _("Movement"), "fieldtype": "Data", "width": 190},
		{"fieldname": "tickets", "label": _("Tickets"), "fieldtype": "Int", "width": 90},
		{"fieldname": "balance", "label": _("Tickets Left"), "fieldtype": "Int", "width": 120},
		{"fieldname": "travellers", "label": _("Tickets For"), "fieldtype": "Data", "width": 180},
		{"fieldname": "expiry_date", "label": _("Valid Until"), "fieldtype": "Date", "width": 115},
		{"fieldname": "amount", "label": _("Fare"), "fieldtype": "Currency", "options": "currency", "width": 110},
		{"fieldname": "ticket_request", "label": _("Request"), "fieldtype": "Link", "options": "KSA Ticket Request", "width": 150},
		{"fieldname": "leave_application", "label": _("Leave Application"), "fieldtype": "Link", "options": "Leave Application", "width": 165},
		{"fieldname": "entitlement", "label": _("Entitlement"), "fieldtype": "Link", "options": "KSA Ticket Entitlement", "width": 150},
		{"fieldname": "currency", "label": _("Currency"), "fieldtype": "Link", "options": "Currency", "hidden": 1},
	]
	rows, totals = book.ledger(filters.company, filters.employee, filters.from_date, filters.to_date)
	for row in rows:
		row.kind, row.movement = row.movement, _(row.movement)
	return columns, rows, None, None, get_summary(totals)


def get_summary(totals):
	lost = totals[book.EXPIRED] + totals[book.LEFT_OUT] + totals[book.WITHDRAWN]
	return [
		card(_("Tickets Due"), totals[book.DUE], "Int", "Blue"),
		card(_("Used"), totals[book.USED], "Int", "Grey"),
		card(_("Cashed"), totals[book.CASHED], "Int", "Grey"),
		card(_("Expired or Lost"), lost, "Int", "Red" if lost else "Grey"),
		card(_("Tickets Left"), totals["balance"], "Int", "Green"),
		card(_("Asked for, Not Approved Yet"), totals["waiting"], "Int", "Orange" if totals["waiting"] else "Grey"),
	]
