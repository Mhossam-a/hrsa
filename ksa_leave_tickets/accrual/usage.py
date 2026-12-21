"""Rules for using annual leave (earning it is in engine.py).

* Minimum service: an annual leave can start only N months after the service start
  (KSA Leave Settings > Using Annual Leave). HR Managers get a warning instead, for exceptions.
* After an end-of-service settlement is submitted the balance has been paid in cash, so a new
  annual leave for that employee would be paid twice.
"""

import frappe
from frappe import _
from frappe.utils import add_months, cint, getdate

SETTINGS = "KSA Leave Settings"
OVERRIDE_ROLES = ("HR Manager", "System Manager")


def validate_leave_application(doc, method=None):
	if doc.docstatus == 2 or doc.status in ("Rejected", "Cancelled") or not doc.leave_type:
		return
	settings = frappe.get_cached_doc(SETTINGS)
	if not settings.annual_leave_type or doc.leave_type != settings.annual_leave_type:
		return
	check_not_settled(doc)
	if cint(settings.min_service_months) > 0 and _dates_changed(doc):
		check_min_service(doc, cint(settings.min_service_months))


def _dates_changed(doc):
	"""Check new requests and changed dates only, so an approver who opens an exception that HR
	already accepted can still approve it."""
	before = doc.get_doc_before_save()
	if doc.is_new() or not before:
		return True
	# the form sends dates as text, the saved copy has date objects
	return (
		doc.employee != before.employee
		or doc.leave_type != before.leave_type
		or getdate(doc.from_date) != getdate(before.from_date)
	)


def earliest_annual_leave(employee, months):
	emp = frappe.db.get_value(
		"Employee", employee, ["date_of_joining", "ksa_service_start_date"], as_dict=True
	)
	start = emp and (emp.ksa_service_start_date or emp.date_of_joining)
	if not start:
		return None, None
	start = getdate(start)
	return start, getdate(add_months(start, months))


def check_min_service(doc, months):
	start, earliest = earliest_annual_leave(doc.employee, months)
	if not earliest or getdate(doc.from_date) >= earliest:
		return
	message = _(
		"Annual leave can start from {0}: {1} months of service are needed, counted from {2}."
	).format(frappe.bold(frappe.format(earliest, "Date")), months, frappe.format(start, "Date"))
	if can_override():
		frappe.msgprint(
			message + " " + _("Saved because you are an HR Manager (exception)."),
			title=_("Minimum Service"),
			indicator="orange",
		)
		return
	frappe.throw(message, title=_("Minimum Service"))


def can_override():
	return bool(set(OVERRIDE_ROLES) & set(frappe.get_roles()))


def check_not_settled(doc):
	settlement = frappe.db.get_value(
		"KSA Leave Settlement", {"employee": doc.employee, "docstatus": 1}, "name"
	)
	if settlement:
		frappe.throw(
			_(
				"The annual leave balance of {0} was paid in cash by {1}. Cancel the settlement first if this leave must be taken."
			).format(doc.employee, frappe.get_desk_link("KSA Leave Settlement", settlement)),
			title=_("Leave Already Settled"),
		)
