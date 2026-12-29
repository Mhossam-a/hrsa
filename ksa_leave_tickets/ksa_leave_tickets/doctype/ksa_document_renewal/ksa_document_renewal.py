"""A renewed document. Submitting writes the new date on the employee (or the family member);
cancelling puts the old one back, unless somebody changed it since."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, today

from ksa_leave_tickets.residency import DOCUMENTS, FAMILY, FAMILY_DOCUMENTS
from ksa_leave_tickets.residency.documents import check_dates


class KSADocumentRenewal(Document):
	def validate(self):
		if self.document not in FAMILY_DOCUMENTS:
			self.dependent = None
		self.currency = frappe.get_cached_value("Company", self.company, "default_currency") if self.company else None
		check_dates([(_(self.document), self.new_expiry)])
		if self.docstatus == 0:
			self.old_expiry = self.current(frappe.get_doc("Employee", self.employee))[0]
			if getdate(self.new_expiry) < getdate(today()):  # allowed: an old renewal, recorded for its cost
				text = _("The new expiry date has already passed, so the document will still show as Expired.")
				frappe.msgprint(text, alert=True, indicator="orange")
		if self.old_expiry and getdate(self.new_expiry) <= getdate(self.old_expiry):
			frappe.throw(
				_("The new expiry date must be after the current one ({0}).").format(frappe.format(self.old_expiry, "Date"))
			)

	def on_submit(self):
		emp = frappe.get_doc("Employee", self.employee)
		self.db_set({"old_expiry": self.current(emp)[0], "old_number": self.current(emp)[1]})
		self.write(emp, self.new_expiry, self.document_number)

	def on_cancel(self):
		emp = frappe.get_doc("Employee", self.employee)
		expiry, number = self.current(emp)
		if expiry and getdate(expiry) == getdate(self.new_expiry):
			self.write(emp, self.old_expiry, self.old_number if self.document_number and number == self.document_number else None)
		else:
			frappe.msgprint(_("The date on the employee was changed after this renewal, so it is left as it is."))

	def place(self, emp):
		"""(record, expiry field, number field) this document is kept in."""
		if self.dependent:
			about = FAMILY_DOCUMENTS[self.document]
			for row in emp.get(FAMILY) or []:
				if row.dependent_name == self.dependent:
					return row, about["expiry"], about["number"]
			frappe.throw(_("{0} is not in the family members of this employee").format(frappe.bold(self.dependent)))
		about = DOCUMENTS[self.document]
		number = about["number"]
		return emp, about["expiry"], number if number and emp.meta.has_field(number) else None

	def current(self, emp):
		record, expiry, number = self.place(emp)
		return record.get(expiry), number and record.get(number)

	def write(self, emp, value, number_value):
		record, expiry, number = self.place(emp)
		record.set(expiry, value)
		if number and number_value:
			record.set(number, number_value)
		emp.flags.ignore_permissions = True  # the permission to submit the renewal is the one that counts
		emp.save()


@frappe.whitelist()
def about(employee: str, document: str, dependent: str | None = None):
	"""The current date, and the family members, for the form."""
	frappe.has_permission("Employee", "read", employee, throw=True)
	emp = frappe.get_doc("Employee", employee)
	doc = frappe.get_doc({"doctype": "KSA Document Renewal", "employee": employee, "document": document})
	doc.dependent = dependent if document in FAMILY_DOCUMENTS else None
	return {
		"old_expiry": doc.current(emp)[0],
		"family": [r.dependent_name for r in emp.get(FAMILY) or []],
	}
