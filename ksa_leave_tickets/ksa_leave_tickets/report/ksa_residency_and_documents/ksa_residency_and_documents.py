"""Iqamas, work permits, medical insurance and passports with the days left on each one."""

import frappe
from frappe import _

from ksa_leave_tickets.reporting import GREEN, GREY, ORANGE, RED, card, chart
from ksa_leave_tickets.residency import DOCUMENTS, EXPIRED, MISSING, RENEWAL, SOON, STATES, VALID
from ksa_leave_tickets.residency.documents import collect, counts, followed

NEEDS_ACTION = "To Renew"
COLORS = {EXPIRED: RED, SOON: ORANGE, VALID: GREEN, MISSING: GREY}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	everything = [r for r in collect(filters.company, filters.department, filters.employee) if not filters.document or r.document == filters.document]
	show = filters.show or NEEDS_ACTION
	wanted = {NEEDS_ACTION: (EXPIRED, SOON), "All": STATES}.get(show, (show,))
	rows = [r for r in everything if r.state in wanted]
	for r in rows:
		r.document_label, r.state_label = _(r.document), _(r.state)
		r.person = r.dependent or _("The employee")
	return columns(), rows, None, get_chart(everything), summary(everything)


def columns():
	return [
		{"fieldname": "employee", "label": _("Employee"), "fieldtype": "Link", "options": "Employee", "width": 140},
		{"fieldname": "employee_name", "label": _("Employee Name"), "fieldtype": "Data", "width": 180},
		{"fieldname": "department", "label": _("Department"), "fieldtype": "Link", "options": "Department", "width": 150},
		{"fieldname": "document_label", "label": _("Document"), "fieldtype": "Data", "width": 130},
		{"fieldname": "person", "label": _("For"), "fieldtype": "Data", "width": 140},
		{"fieldname": "number", "label": _("Number"), "fieldtype": "Data", "width": 130},
		{"fieldname": "expiry", "label": _("Expiry Date"), "fieldtype": "Date", "width": 115},
		{"fieldname": "days_left", "label": _("Days Left"), "fieldtype": "Int", "width": 115, "disable_total": 1},
		{"fieldname": "state_label", "label": _("Status"), "fieldtype": "Data", "width": 120},
		{"fieldname": "renew", "label": _("Renewal"), "fieldtype": "Data", "width": 110},
	]


def summary(rows):
	n = counts(rows)
	cards = [
		card(_("Expired"), n[EXPIRED], "Int", "Red" if n[EXPIRED] else "Green"),
		card(_("Expires Soon"), n[SOON], "Int", "Orange" if n[SOON] else "Green"),
		card(_("Valid"), n[VALID], "Int", "Green"),
		card(_("No Date"), n[MISSING], "Int", "Grey"),
	]
	cost = renewal_cost()
	if cost:
		cards.append(card(_("Renewals This Year"), cost["amount"], "Currency", "Blue", cost["currency"]))
	return cards


def renewal_cost():
	"""What the company paid this year, in the currency of the user's company."""
	if not frappe.has_permission(RENEWAL, "read"):
		return None
	company = frappe.defaults.get_user_default("Company")
	if not company:
		return None
	year = frappe.utils.getdate().year
	amounts = frappe.get_list(
		RENEWAL,
		filters={"docstatus": 1, "company": company, "renewed_on": ("between", [f"{year}-01-01", f"{year}-12-31"])},
		pluck="cost",
		limit_page_length=0,
	)
	return {"amount": sum(a or 0 for a in amounts), "currency": frappe.get_cached_value("Company", company, "default_currency")}


def get_chart(rows):
	documents = [d for d in DOCUMENTS if d in followed() and any(r.document == d for r in rows)]
	used = [s for s in STATES if any(r.state == s for r in rows)]
	return chart(
		[_(d) for d in documents],
		[(_(s), [sum(1 for r in rows if r.document == d and r.state == s) for d in documents]) for s in used],
		fieldtype="Int",
		colors=[COLORS[s] for s in used],
		barOptions={"stacked": 1},
	)
