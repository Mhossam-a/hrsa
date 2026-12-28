"""The employment contract: one screen that sets an employee's terms.

``plan`` compares the contract with what the employee has now and says what would change (the form's
preview uses it), ``apply`` makes the changes when the contract is submitted and undoes them when it
is cancelled, ``daily`` keeps the statuses, applies what was waiting for its date and sends the
alerts. The records are the usual HRMS ones, so payroll, leave and attendance work as before."""

from frappe.utils import add_days, add_months, cint, date_diff, getdate

CONTRACT = "KSA Employment Contract"

NEW, RENEWAL, CHANGE = "New Contract", "Renewal", "Change of Terms"
FIXED, OPEN = "Fixed Term", "Open-Ended"
FAMILY, ALONE, NO_TICKETS = "Employee and Family", "Employee Only", "No Tickets"
DONE, WAITING, UNDONE, LEFT = "Done", "Waiting", "Undone", "Left As Is"


def last_day_to_refuse(end, notice_days):
	"""A contract that renews by itself: the last day one side can still say no."""
	return getdate(add_days(end, -cint(notice_days)))


def same_length_after(start, end, new_start):
	"""The end of a new term as long as ``start``-``end``: whole months stay whole months."""
	start, end, new_start = getdate(start), getdate(end), getdate(new_start)
	months = (end.year - start.year) * 12 + end.month - start.month
	for n in (months, months + 1):
		if n > 0 and getdate(add_days(add_months(start, n), -1)) == end:
			return getdate(add_days(add_months(new_start, n), -1))
	return getdate(add_days(new_start, date_diff(end, start)))


def term_on(start, end, on):
	"""The term a contract that renews by itself is in on a date: (start, end)."""
	start, end = getdate(start), getdate(end)
	while end < getdate(on):
		after = getdate(add_days(end, 1))
		start, end = after, same_length_after(start, end, after)
	return start, end
