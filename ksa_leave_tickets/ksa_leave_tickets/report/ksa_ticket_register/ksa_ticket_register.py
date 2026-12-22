"""Every ticket request with its leave, its money, and what needs HR's attention."""

import frappe
from frappe import _
from frappe.utils import flt, fmt_money, getdate, today

from ksa_leave_tickets.reporting import BLUE, ORANGE, card, chart, currency_of, good_or_bad, total
from ksa_leave_tickets.tickets.entitlements import ALONE, FAMILY, FAMILY_ONLY

REQUEST = "KSA Ticket Request"
TRAVELLER = "KSA Ticket Request Traveller"


def execute(filters=None):
	filters = frappe._dict(filters or {})
	rows = get_data(filters)
	return get_columns(), rows, None, get_chart(rows), get_summary(rows, filters)


def get_columns():
	return [
		{"fieldname": "name", "label": _("Request"), "fieldtype": "Link", "options": REQUEST, "width": 135},
		{"fieldname": "employee", "label": _("Employee"), "fieldtype": "Link", "options": "Employee", "width": 140},
		{"fieldname": "employee_name", "label": _("Employee Name"), "fieldtype": "Data", "width": 150},
		{"fieldname": "department", "label": _("Department"), "fieldtype": "Link", "options": "Department", "width": 130},
		{"fieldname": "posting_date", "label": _("Request Date"), "fieldtype": "Date", "width": 115},
		{"fieldname": "settlement", "label": _("Settlement"), "fieldtype": "Data", "width": 120},
		{"fieldname": "destination", "label": _("Destination"), "fieldtype": "Link", "options": "KSA Ticket Destination", "width": 150},
		{"fieldname": "travelling", "label": _("Who Is Travelling"), "fieldtype": "Data", "width": 130},
		{"fieldname": "travellers", "label": _("Number of Tickets"), "fieldtype": "Int", "width": 85},
		{"fieldname": "travel_date", "label": _("Departure Date"), "fieldtype": "Date", "width": 115},
		{"fieldname": "return_date", "label": _("Return Date"), "fieldtype": "Date", "width": 115},
		{"fieldname": "leave_application", "label": _("Leave Application"), "fieldtype": "Link", "options": "Leave Application", "width": 145},
		{"fieldname": "leave_from_date", "label": _("Leave From"), "fieldtype": "Date", "width": 115},
		{"fieldname": "leave_to_date", "label": _("Leave To"), "fieldtype": "Date", "width": 115},
		{"fieldname": "leave_status", "label": _("Leave Status"), "fieldtype": "Data", "width": 120},
		{"fieldname": "total_amount", "label": _("Fare"), "fieldtype": "Currency", "options": "currency", "width": 110},
		{"fieldname": "actual_cost", "label": _("Actual Cost"), "fieldtype": "Currency", "options": "currency", "width": 110},
		{"fieldname": "over_fare", "label": _("Above Fare"), "fieldtype": "Currency", "options": "currency", "width": 105},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 115},
		{"fieldname": "ticket_number", "label": _("Ticket Number"), "fieldtype": "Data", "width": 110},
		{"fieldname": "additional_salary", "label": _("Additional Salary"), "fieldtype": "Link", "options": "Additional Salary", "width": 140},
		{"fieldname": "attention", "label": _("Needs Attention"), "fieldtype": "Data", "width": 320},
		{"fieldname": "currency", "label": _("Currency"), "fieldtype": "Link", "options": "Currency", "hidden": 1},
	]


def get_data(filters):
	conditions = {}
	for key in ("company", "employee", "status", "settlement", "travelling"):
		if filters.get(key):
			conditions[key] = filters[key]
	if filters.status != "Cancelled":
		conditions["docstatus"] = ("<", 2)
	if filters.from_date and filters.to_date:
		conditions["posting_date"] = ("between", [filters.from_date, filters.to_date])
	elif filters.from_date:
		conditions["posting_date"] = (">=", filters.from_date)
	elif filters.to_date:
		conditions["posting_date"] = ("<=", filters.to_date)

	# frappe.get_list applies role permissions and the employee-only row filter
	rows = frappe.get_list(
		REQUEST,
		filters=conditions,
		fields=[
			"name", "employee", "employee_name", "department", "posting_date", "settlement", "travelling", "destination",
			"travel_date", "return_date", "leave_application", "leave_from_date", "leave_to_date",
			"leave_exception", "exception_reason", "ticket_policy", "total_amount", "actual_cost", "status",
			"docstatus", "ticket_number", "additional_salary", "currency",
		],
		order_by="posting_date desc, name desc",
		limit_page_length=0,
	)
	if not rows:
		return []
	names = [r.name for r in rows]
	travellers = dict(
		frappe.db.sql(
			f"select parent, count(*) from `tab{TRAVELLER}` where parenttype = %s and parent in %s group by parent",
			[REQUEST, names],
		)
	)
	leave_names = list({r.leave_application for r in rows if r.leave_application})
	leaves = {}
	if leave_names:
		for lv in frappe.get_all(
			"Leave Application", filters={"name": ("in", leave_names)}, fields=["name", "status", "docstatus"]
		):
			leaves[lv.name] = lv
	policies = dict(frappe.get_all("KSA Ticket Policy", fields=["name", "requires_leave"], as_list=True))
	on = getdate(today())

	out = []
	for r in rows:
		leave = leaves.get(r.leave_application)
		r.travellers = travellers.get(r.name, 0)
		needs_leave = policies.get(r.ticket_policy) and r.travelling != FAMILY_ONLY
		r.leave_status, r.leave_problem = leave_state(r, leave, needs_leave)
		r.over_fare = flt(r.actual_cost) - flt(r.total_amount) if r.actual_cost else 0
		notes = attention(r, leave, needs_leave, on)
		r.attention = "; ".join(notes)
		r.settlement_raw, r.settlement = r.settlement, _(r.settlement)
		r.status_raw, r.status = r.status, _(r.status)
		r.travelling_raw, r.travelling = r.travelling, _(r.travelling or "")
		if filters.only_attention and not notes:
			continue
		out.append(r)
	return out


def leave_state(r, leave, requires_leave):
	if r.leave_exception:
		return _("Exception"), 0
	if not r.leave_application:
		return (_("Missing"), 1) if requires_leave and is_active(r) else ("", 0)
	if not leave:
		return _("Deleted"), 1
	if leave.docstatus == 2 or leave.status in ("Rejected", "Cancelled"):
		return _(leave.status if leave.docstatus != 2 else "Cancelled"), 1 if is_active(r) else 0
	return _(leave.status), 0


def is_active(r):
	return r.docstatus < 2 and r.status not in ("Rejected", "Cancelled")


def attention(r, leave, requires_leave, on):
	"""What HR should look at on an active request."""
	if not is_active(r):
		return []
	notes = []
	if r.leave_exception:
		if not (r.exception_reason or "").strip():
			notes.append(_("Leave exception without a reason"))
	elif not r.leave_application:
		if requires_leave:
			notes.append(_("No annual leave linked"))
	elif not leave or leave.docstatus == 2 or leave.status in ("Rejected", "Cancelled"):
		notes.append(_("The leave is no longer valid: link the amended leave or cancel the request"))
	elif leave.status == "Open" and r.docstatus == 0:
		notes.append(_("Waiting for the leave approval"))
	if (
		r.settlement == "Company Booking"
		and r.docstatus == 1
		and r.status == "Approved"
		and r.travel_date
		and getdate(r.travel_date) <= on
		and not r.ticket_number
	):
		notes.append(_("Departure date passed and no ticket number"))
	if r.actual_cost and flt(r.actual_cost) > flt(r.total_amount):
		notes.append(
			_("Actual cost is {0} above the fare").format(fmt_money(flt(r.actual_cost) - flt(r.total_amount), currency=r.currency))
		)
	return notes


def get_summary(rows, filters):
	approved = [r for r in rows if r.docstatus == 1]
	cash = [r for r in approved if r.settlement_raw == "Cash in Lieu"]
	attention_count = sum(1 for r in rows if r.attention)
	who = lambda choice: sum(1 for r in rows if r.travelling_raw == choice)  # noqa: E731
	family_only = who(FAMILY_ONLY)
	currency = currency_of(rows, filters.company)
	return [
		card(_("Requests"), len(rows), "Int"),
		card(_("Travelling Alone"), who(ALONE), "Int"),
		card(_("With Family"), who(FAMILY), "Int"),
		*([card(_("Family Only"), family_only, "Int")] if family_only else []),
		card(_("Pending Approval"), sum(1 for r in rows if r.status_raw == "Pending Approval"), "Int", "Orange"),
		card(_("Approved Fares"), total(approved, "total_amount", 2), "Currency", "Blue", currency),
		card(_("Paid as Cash"), total(cash, "total_amount", 2), "Currency", "Green", currency),
		card(_("Actual Cost"), total(approved, "actual_cost", 2), "Currency", "Grey", currency),
		card(_("Needs Attention"), attention_count, "Int", good_or_bad(attention_count)),
	]


def get_chart(rows):
	months, booking, cash = {}, {}, {}
	for r in rows:
		if r.docstatus != 1:
			continue
		month = getdate(r.travel_date or r.posting_date).strftime("%Y-%m")
		months[month] = 1
		target = cash if r.settlement_raw == "Cash in Lieu" else booking
		target[month] = target.get(month, 0) + flt(r.total_amount)
	labels = sorted(months)
	return chart(
		labels,
		[(_("Company Booking"), [booking.get(m, 0) for m in labels]), (_("Cash in Lieu"), [cash.get(m, 0) for m in labels])],
		fieldtype="Currency",
		colors=[BLUE, ORANGE],
		barOptions={"stacked": 1},
	)
