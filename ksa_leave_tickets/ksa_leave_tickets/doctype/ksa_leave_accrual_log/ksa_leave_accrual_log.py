from frappe.model.document import Document


class KSALeaveAccrualLog(Document):
	"""Written only by the accrual engine (see ksa_leave_tickets.accrual.engine)."""
