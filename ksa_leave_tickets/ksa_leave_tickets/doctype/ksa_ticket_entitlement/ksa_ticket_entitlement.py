import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

from ksa_leave_tickets.tickets.entitlements import derive_status


class KSATicketEntitlement(Document):
	def validate(self):
		if getdate(self.expiry_date) < getdate(self.due_date):
			frappe.throw(_("Expires On can't be before the Due Date"))
		if frappe.db.exists(
			self.doctype, {"employee": self.employee, "due_date": self.due_date, "name": ("!=", self.name)}
		):
			frappe.throw(_("Employee {0} already has an entitlement due on {1}").format(self.employee, self.due_date))
		self.status, self.ticket_request = derive_status(self)
