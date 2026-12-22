"""Who travels became a choice on the ticket request, and an entitlement counts its people: fill both
for the documents made before."""

import frappe
from frappe.utils import getdate

from ksa_leave_tickets.tickets.entitlements import (
	ALONE,
	ENTITLEMENT,
	FAMILY,
	POLICY,
	REQUEST,
	TRAVELLER,
	estimate,
)


def execute():
	travellers = {}
	for row in frappe.get_all(TRAVELLER, filters={"parenttype": REQUEST}, fields=["parent", "traveller_type"]):
		travellers.setdefault(row.parent, []).append(row.traveller_type)
	for name, types in travellers.items():
		choice = FAMILY if set(types) - {"Employee"} else ALONE
		if not frappe.db.get_value(REQUEST, name, "travelling"):
			frappe.db.set_value(REQUEST, name, "travelling", choice, update_modified=False)

	for ent in frappe.get_all(
		ENTITLEMENT, filters={"people": 0}, fields=["name", "employee", "ticket_policy", "destination", "due_date", "ticket_request"]
	):
		people = len(travellers.get(ent.ticket_request, []))
		if not people and frappe.db.exists(POLICY, ent.ticket_policy) and frappe.db.exists("Employee", ent.employee):
			policy = frappe.get_cached_doc(POLICY, ent.ticket_policy)
			people = len(estimate(ent.employee, policy, ent.destination, getdate(ent.due_date))[1])
		frappe.db.set_value(ENTITLEMENT, ent.name, "people", people or 1, update_modified=False)
