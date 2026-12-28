"""The sick pay on the salary slip. HRMS pays a sick leave in full, so the unpaid part of its days is added
to the slip's Leave Without Pay, and HRMS works out every component from its Payment Days as usual.

It is done on the slip's events and not by replacing the class of Salary Slip: another app may
have replaced it already, and only one replacement works."""

from frappe.utils import cint, flt

from ksa_leave_tickets.leaves import sick

UNPAID, NOTE, IN_FULL = "ksa_sick_unpaid_days", "ksa_sick_note", "ksa_sick_in_full"


def before_validate(doc, method=None):
	"""HRMS compares Leave Without Pay with its own count on every save, so ours comes out first."""
	if flt(doc.get(UNPAID)):
		doc.leave_without_pay = max(flt(flt(doc.leave_without_pay) - flt(doc.get(UNPAID)), 6), 0)
	doc.set(UNPAID, 0)


def on_details(doc, method=None):
	"""The form asks HRMS again when the employee or the dates change, before anything is saved. Its Leave
	Without Pay is a new one then, without our days."""
	doc.set(UNPAID, 0)
	on_validate(doc)


def on_validate(doc, method=None):
	doc.set(NOTE, None)
	if not doc.employee or not (doc.start_date and doc.end_date) or cint(doc.salary_slip_based_on_timesheet):
		return
	found = sick.for_slip(doc)
	if not found:
		return
	if cint(doc.get(IN_FULL)):
		found.unpaid = 0
	doc.set(NOTE, sick.slip_note(found))
	if not found.unpaid:
		return
	doc.set(UNPAID, found.unpaid)
	doc.leave_without_pay = flt(doc.leave_without_pay) + found.unpaid
	doc.payment_days = max(flt(doc.payment_days) - found.unpaid, 0)
	doc.calculate_net_pay()
	doc.compute_year_to_date()
	doc.compute_month_to_date()
	doc.compute_component_wise_year_to_date()
