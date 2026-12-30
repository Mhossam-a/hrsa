"""The ticket account of an employee: what came in, what went out, and what is left after each line.

Nothing is stored for it. The entitlements and their approved requests are the books, so the ledger can never
differ from them. Everything is counted in tickets, one for each person, and not in entitlements."""

import frappe
from frappe.utils import add_days, cint, flt, getdate, today

from ksa_leave_tickets.accrual import calc
from ksa_leave_tickets.tickets.entitlements import ENTITLEMENT, POLICY, REQUEST, TRAVELLER, shown
from ksa_leave_tickets.tickets.leave import ACTIVE_LEAVE, REFUSED, ticket_leave_types, too_short

DUE, USED, CASHED, EXPIRED, LEFT_OUT, WITHDRAWN = (
	"Due", "Used", "Cashed", "Expired", "Not Taken With the Request", "Cancelled by HR",
)  # fmt: skip
OPENING = "Balance Before"
FIELDS = [
	"name", "employee", "employee_name", "ticket_policy", "status", "due_date", "expiry_date", "destination", "people",
	"partly_used", "cancelled", "travellers_summary", "estimated_amount", "currency", "modified",
]  # fmt: skip


def requests_of(entitlements) -> dict:
	"""{entitlement: its requests that were not refused, oldest first, each with its number of tickets}"""
	rows = frappe.get_all(
		REQUEST,
		filters={"entitlement": ("in", list(entitlements) or [""]), "docstatus": ("<", 2), "status": ("not in", REFUSED)},
		fields=["name", "entitlement", "docstatus", "status", "settlement", "posting_date", "leave_application", "total_amount", "currency"],
		order_by="posting_date, creation",
	)
	tickets = count_tickets([r.name for r in rows])
	out = {}
	for r in rows:
		r.tickets = tickets.get(r.name, 0)
		out.setdefault(r.entitlement, []).append(r)
	return out


def count_tickets(requests) -> dict:
	"""{request: the number of people who travel}"""
	out = {}
	for parent in frappe.get_all(TRAVELLER, filters={"parenttype": REQUEST, "parent": ("in", requests or [""])}, pluck="parent"):
		out[parent] = out.get(parent, 0) + 1
	return out


def split(ent, requests):
	"""One entitlement in numbers of tickets: due = used + waiting + lost + available."""
	used = sum(r.tickets for r in requests if r.docstatus == 1)
	waiting = sum(r.tickets for r in requests if r.docstatus == 0)
	# once somebody has travelled, the entitlement holds those who still wait for theirs
	due = used + cint(ent.people) if cint(ent.partly_used) else max(cint(ent.people), used)
	left = due - used
	closed = ent.status not in ("Available", "Requested")
	if closed:
		waiting = 0
	# a request for some of the people may close the entitlement, so whoever is not in it has no ticket to ask for
	available = max(left - waiting, 0) if ent.status == "Available" or (waiting and separately(ent)) else 0
	return frappe._dict(due=due, used=used, waiting=waiting, lost=left if closed else 0, open=0 if closed else left, available=available)


def separately(ent) -> bool:
	return bool(cint(frappe.get_cached_value(POLICY, ent.ticket_policy, "family_separately")))


def lines(ent, requests, on) -> list:
	"""The movements of one entitlement up to a day: (date, movement, tickets, amount, request)."""
	n, due = split(ent, requests), getdate(ent.due_date)
	approved = [r for r in requests if r.docstatus == 1]
	out = [(due, DUE, n.due, None, None)]
	for r in approved:
		movement = CASHED if r.settlement == "Cash in Lieu" else USED
		out.append((max(getdate(r.posting_date), due), movement, -r.tickets, flt(r.total_amount), r))
	if n.lost:
		ended = getdate(add_days(ent.expiry_date, 1))
		if ent.status == "Cancelled":
			out.append((max(getdate(ent.modified), due), WITHDRAWN, -n.lost, None, None))
		elif not approved or (separately(ent) and ended <= getdate(today())):
			out.append((ended, EXPIRED, -n.lost, None, None))
		else:  # the policy gives the family's tickets together with the employee's, or not at all
			out.append((out[-1][0], LEFT_OUT, -n.lost, None, approved[-1]))
	return [x for x in out if x[0] <= on]


def ledger(company=None, employee=None, from_date=None, to_date=None) -> tuple[list, dict]:
	"""(rows, totals). A row for each movement, with the balance of the employee after it. The rows start with
	the balance of the day before ``from_date``. ``frappe.get_list`` leaves out what the user may not see."""
	start, on = getdate(from_date) if from_date else None, getdate(to_date or today())
	filters = {"due_date": ("<=", on)}
	filters.update({k: v for k, v in {"company": company, "employee": employee}.items() if v})
	entitlements = frappe.get_list(ENTITLEMENT, filters=filters, fields=FIELDS, order_by="employee_name, employee, due_date", limit_page_length=0)
	requests = requests_of([e.name for e in entitlements])
	people = {}
	for ent in entitlements:
		people.setdefault(ent.employee, []).append(ent)

	rows, totals = [], dict.fromkeys((DUE, USED, CASHED, EXPIRED, LEFT_OUT, WITHDRAWN, "balance", "waiting"), 0)
	for mine in people.values():
		moves = [(x[0], at, ent, x) for at, ent in enumerate(mine) for x in lines(ent, requests.get(ent.name, []), on)]
		moves.sort(key=lambda m: (m[0], m[1]))  # one day keeps the order of each entitlement: due before used
		balance, opened = 0, start is None
		for day, _at, ent, (_day, movement, tickets, amount, request) in moves:
			if not opened and day >= start:
				opened = True
				if balance:
					rows.append(opening(ent, start, balance))
			balance += tickets
			if not opened:
				continue
			totals[movement] += abs(tickets)
			rows.append(
				frappe._dict(
					date=day, employee=ent.employee, employee_name=ent.employee_name, movement=movement, tickets=tickets,
					balance=balance, amount=amount, currency=(request or ent).currency or ent.currency, entitlement=ent.name,
					ticket_request=request and request.name, leave_application=request and request.leave_application,
					destination=ent.destination, travellers=shown(ent.travellers_summary) if movement == DUE else None,
					expiry_date=ent.expiry_date if movement == DUE else None,
				)
			)
		if not opened and balance:
			rows.append(opening(mine[-1], start, balance))
		totals["balance"] += balance
		totals["waiting"] += sum(split(e, requests.get(e.name, [])).waiting for e in mine)
	return rows, totals


def opening(ent, start, balance):
	return frappe._dict(
		date=start, employee=ent.employee, employee_name=ent.employee_name, movement=OPENING, balance=balance, currency=ent.currency
	)


# ----------------------------------------------------------------- on the Leave Application


def next_due(employee, on):
	"""The day the next tickets fall due, for an employee whose contract gives them (see ``generate``)."""
	emp = frappe.db.get_value("Employee", employee, ["date_of_joining", "ksa_ticket_policy", "company", "status"], as_dict=True)
	if not emp or not emp.ksa_ticket_policy or not emp.date_of_joining or emp.status != "Active":
		return None
	policy = frappe.get_cached_doc(POLICY, emp.ksa_ticket_policy)
	if cint(policy.disabled) or (policy.company and policy.company != emp.company):
		return None
	joining, years, start = getdate(emp.date_of_joining), max(cint(policy.cycle_years), 1), getdate(policy.generate_from)
	cycle = 1
	while (due := calc.add_years(joining, cycle * years)) <= getdate(on) or due < start:
		cycle += 1
	return due


@frappe.whitelist()
def for_leave(employee, leave_type=None, from_date=None, to_date=None, days=None, name=None):
	"""The tickets on the form of a leave, saved or not: those of the employee that are valid during it, and
	the requests that go with it. None when the leave carries no ticket or the employee has none."""
	application, saved = "Leave Application", None
	if name:
		saved = frappe.db.get_value(application, {"name": name, "employee": employee}, ["name", "docstatus", "status"], as_dict=True)
	if saved:
		allowed = frappe.has_permission(application, "read", name)
	else:
		own = frappe.db.get_value("Employee", employee, "user_id") == frappe.session.user
		allowed = own or frappe.has_permission("Employee", "read", employee)
	if not allowed or leave_type not in ticket_leave_types():
		return None
	start, end = getdate(from_date or today()), getdate(to_date or from_date or today())
	entitlements = frappe.get_all(
		ENTITLEMENT,
		filters={"employee": employee, "due_date": ("<=", end), "expiry_date": (">=", start), "status": ("!=", "Cancelled")},
		fields=FIELDS,
		order_by="due_date",
	)
	asked = requests_of([e.name for e in entitlements])
	rows = [
		{
			"entitlement": e.name,
			"due_date": e.due_date,
			"expiry_date": e.expiry_date,
			"travellers": shown(e.travellers_summary),
			"status": e.status,
			**split(e, asked.get(e.name, [])),
		}
		for e in entitlements
	]
	mine = []
	if saved:
		mine = frappe.get_all(
			REQUEST,
			filters={"leave_application": name, "docstatus": ("<", 2)},
			fields=["name", "status", "settlement", "total_amount", "currency"],
			order_by="creation",
		)
		tickets = count_tickets([r.name for r in mine])
		for r in mine:
			r.tickets = tickets.get(r.name, 0)
	left = [e for e, row in zip(entitlements, rows, strict=True) if row["available"] and getdate(e.expiry_date) >= getdate(today())]
	upcoming = None if any(r["available"] or r["waiting"] for r in rows) else next_due(employee, today())
	if not (rows or mine or upcoming):
		return None  # nobody promised this employee a ticket
	why = too_short(days, frappe.get_cached_doc(POLICY, left[0].ticket_policy)) if left and flt(days) else None
	# one request for each leave, while the leave stands
	can_ask = saved and saved.docstatus < 2 and saved.status in ACTIVE_LEAVE and all(r.status in REFUSED for r in mine)
	return {
		"rows": rows,
		"requests": mine,
		"available": sum(r["available"] for r in rows),
		"next_due": upcoming,
		"why": why,
		"entitlement": left[0].name if left and can_ask and not why else None,
	}
