import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, today

from ksa_leave_tickets.tickets.entitlements import ENTITLEMENT, refresh_status


class KSATicketPolicy(Document):
	def on_update(self):
		if self.has_value_changed("family_separately") and self.get_doc_before_save():
			# the family of an employee who already travelled gets the tickets back, or loses them
			frappe.clear_document_cache(self.doctype, self.name)  # the old choice would be read otherwise
			for name in frappe.get_all(
				ENTITLEMENT,
				filters={"ticket_policy": self.name, "cancelled": 0, "expiry_date": (">=", today()), "ticket_request": ("is", "set")},
				pluck="name",
			):
				refresh_status(name)

	def validate(self):
		if cint(self.cycle_years) < 1:
			frappe.throw(_("Every N Years must be at least 1"))
		if cint(self.validity_months) < 1:
			frappe.throw(_("Valid For must be at least 1 month"))
		if self.covers_spouse and cint(self.max_spouses) < 1:
			frappe.throw(_("Max Spouses must be at least 1 when spouses are covered"))
		if self.covers_children and cint(self.max_children) < 1:
			frappe.throw(_("Max Children must be at least 1 when children are covered"))
		if self.allow_cash_in_lieu and self.cash_component:
			if frappe.db.get_value("Salary Component", self.cash_component, "type") != "Earning":
				frappe.throw(_("Salary Component {0} must be an Earning").format(self.cash_component))

		seen = set()
		for row in self.fares:
			key = (row.destination, row.traveller_type, row.travel_class or "Economy")
			if key in seen:
				frappe.throw(_("Row {0}: fare for {1} / {2} / {3} is entered twice").format(row.idx, *key))
			seen.add(key)
			if flt(row.fare) <= 0:
				frappe.throw(_("Row {0}: fare must be more than zero").format(row.idx))
		if not any((r.travel_class or "Economy") == (self.travel_class or "Economy") for r in self.fares):
			frappe.msgprint(
				_("No fare is entered for class {0} yet; entitlements will show no cost.").format(self.travel_class),
				indicator="orange",
				alert=True,
			)
