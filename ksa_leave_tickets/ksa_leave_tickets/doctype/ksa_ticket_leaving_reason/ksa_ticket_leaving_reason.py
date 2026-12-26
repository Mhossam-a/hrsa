from frappe.model.document import Document


class KSATicketLeavingReason(Document):
	def validate(self):
		if self.initiated_by != "Employee":
			# Article 40 only asks about a legitimate reason when the employee leaves
			self.legitimate = 0
