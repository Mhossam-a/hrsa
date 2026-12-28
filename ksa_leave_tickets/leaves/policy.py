"""The leaves a contract gives, with HRMS's own Leave Policy Assignment: one for each leave year.

The leave year is the one of the annual leave (Allocation Period in KSA HR Settings). HRMS refuses two
assignments, or two allocations of one leave type, at the same time, so a policy starts on the first
free day: today for whoever has nothing, and after the running one ends for the others."""

import frappe
from frappe.utils import add_days, cint, date_diff, flt, getdate, today

from ksa_leave_tickets.accrual.engine import allocation_period, get_settings
from ksa_leave_tickets.ksa_law import WOMEN
from ksa_leave_tickets.leaves import APPLICATION, SICK, gender_of, kind_of
from ksa_leave_tickets.leaves.sick import pay_text, steps_of

POLICY = "Leave Policy"
ASSIGNMENT = "Leave Policy Assignment"
ALLOCATION = "Leave Allocation"
LOOK_BACK = 60  # days: a balance that ended this long ago still counts as the last one


def title(name) -> str:
	return (frappe.db.get_value(POLICY, name, "title") or name) if name else ""


def rows_of(name) -> list:
	"""The leaves of a policy that have a balance: leave type, days and kind."""
	rows = frappe.get_all(
		"Leave Policy Detail", filters={"parent": name, "parenttype": POLICY}, fields=["leave_type", "annual_allocation"], order_by="idx"
	)
	rows = [r for r in rows if not cint(frappe.get_cached_value("Leave Type", r.leave_type, "is_lwp"))]
	for r in rows:
		r.kind = kind_of(r.leave_type)
	return rows


def describe(name) -> list:
	"""For the contract's screen: each leave, its days and its pay."""
	out = []
	for r in rows_of(name):
		about = frappe.get_cached_doc("Leave Type", r.leave_type)
		pay = frappe._("Full pay")
		if r.kind == SICK:
			pay = pay_text(steps_of())
		elif cint(about.is_ppl):
			pay = pay_text([(flt(r.annual_allocation), flt(about.fraction_of_daily_salary_per_leave) * 100)])
		out.append({"leave": frappe._(r.leave_type), "days": flt(r.annual_allocation), "pay": pay})
	return out


# ------------------------------------------------------------------------- what is running


def assignments(employee, until=None) -> list:
	"""Submitted assignments that end on ``until`` or later, the first one first."""
	return frappe.get_all(
		ASSIGNMENT,
		filters={"employee": employee, "docstatus": 1, **({"effective_to": (">=", until)} if until else {})},
		fields=["name", "leave_policy", "effective_from", "effective_to", "carry_forward"],
		order_by="effective_from",
	)


def running_on(employee, on):
	on = getdate(on)
	return next((r for r in assignments(employee, on) if getdate(r.effective_from) <= on), None)


def busy(employee, policy, on) -> list:
	"""What stands in the way of this policy from ``on``: other assignments, and allocations of its
	leave types that were made by hand."""
	rows = [
		frappe._dict(start=getdate(r.effective_from), end=getdate(r.effective_to), doctype=ASSIGNMENT, name=r.name, what=title(r.leave_policy))
		for r in assignments(employee, on)
	]
	types = [r.leave_type for r in rows_of(policy)]
	for r in frappe.get_all(
		ALLOCATION,
		filters={"employee": employee, "docstatus": 1, "leave_type": ("in", types or [""]), "to_date": (">=", on)},
		fields=["name", "leave_type", "from_date", "to_date"],
	):
		rows.append(
			frappe._dict(start=getdate(r.from_date), end=getdate(r.to_date), doctype=ALLOCATION, name=r.name, what=frappe._(r.leave_type))
		)
	return sorted(rows, key=lambda r: (r.start, r.end))


def term(emp, policy, on):
	"""{first, start, end, after}: when this policy can start. ``first`` is the wanted day: ``on``, but
	not before the leave year that is running. ``start`` is the first free day from there and
	``after`` what the employee has until then. ``end`` is empty when no Leave Period covers it."""
	settings = get_settings()
	year, _end = allocation_period(settings, emp, getdate(today()))
	first = start = max(getdate(on), year) if year else getdate(on)
	rows, after = busy(emp.name, policy, first), None
	for r in rows:
		if r.start <= start <= r.end:
			start, after = getdate(add_days(r.end, 1)), r
	_first, end = allocation_period(settings, emp, start)
	later = next((r for r in rows if r.start > start), None)
	if end and later:
		end = min(end, getdate(add_days(later.start, -1)))
	return frappe._dict(first=first, start=start, end=end, after=after)


# ------------------------------------------------------------------------- give and take back


def assign(employee, company, policy, start, end, carry_forward=0):
	"""One Leave Policy Assignment; HRMS makes its allocations. Its toasts about each of them are not for
	whoever submits a contract, and an error still shows."""
	said = len(frappe.local.message_log or [])
	doc = frappe.new_doc(ASSIGNMENT)
	doc.update(
		{
			"employee": employee,
			"company": company,
			"leave_policy": policy,
			"effective_from": start,
			"effective_to": end,
			"carry_forward": cint(carry_forward),
		}
	)
	doc.flags.ignore_permissions = True  # the permission to submit the contract is the one that counts
	doc.insert()
	doc.submit()
	del frappe.local.message_log[said:]
	return doc


def allocations(assignment) -> list:
	return frappe.get_all(
		ALLOCATION,
		filters={"leave_policy_assignment": assignment, "docstatus": 1},
		fields=["name", "employee", "leave_type", "from_date", "to_date"],
	)


def used(assignment) -> str | None:
	"""A leave that was taken, or asked for, from the balances of an assignment."""
	for row in allocations(assignment):
		leave = frappe.db.get_value(
			APPLICATION,
			{
				"employee": row.employee,
				"leave_type": row.leave_type,
				"docstatus": ("<", 2),
				"status": ("in", ["Open", "Approved"]),
				"from_date": ("<=", row.to_date),
				"to_date": (">=", row.from_date),
			},
		)
		if leave:
			return leave
	return None


def withdraw(assignment) -> bool:
	"""Cancels the balances, then the assignment. A balance somebody took leave from stays as it is."""
	if frappe.db.get_value(ASSIGNMENT, assignment, "docstatus") != 1 or used(assignment):
		return False
	for row in allocations(assignment):
		cancel(ALLOCATION, row.name)
	cancel(ASSIGNMENT, assignment)
	return True


def cancel(doctype, name):
	doc = frappe.get_doc(doctype, name)
	doc.flags.ignore_permissions = True
	doc.cancel()


# -------------------------------------------------------------------------- the usual policy


def suggested_for(employee):
	"""The policy KSA HR Settings gives to men or to women in a new contract."""
	gender = gender_of(employee)
	if not gender:
		return None
	return get_settings().get("leave_policy_women" if gender == WOMEN else "leave_policy_men") or None


def prefill(employee, on):
	"""What a new contract shows: the last policy of the employee, or else the usual one."""
	rows = assignments(employee, add_days(on, -LOOK_BACK))
	last = rows[-1].leave_policy if rows else None
	excluded = frappe.db.get_value("Employee", employee, "ksa_exclude_from_accrual")
	if last and (excluded or not annual_leave_in(last)):
		return last
	return suggested_for(employee)


def annual_leave_in(policy) -> str | None:
	"""The annual leave type, when the policy gives it and the monthly accrual does too."""
	settings = get_settings()
	annual = settings.annual_leave_type if settings.enabled else None
	return annual if annual and any(r.leave_type == annual for r in rows_of(policy)) else None


def too_many_days(policy, start, end) -> list:
	"""Leave types HRMS would refuse: more days than the time left in the leave year."""
	length = date_diff(end, start) + 1
	return [
		r
		for r in rows_of(policy)
		if flt(r.annual_allocation) > length
		and not cint(frappe.get_cached_value("Leave Type", r.leave_type, "allow_over_allocation"))
		and not cint(frappe.get_cached_value("Leave Type", r.leave_type, "is_earned_leave"))
	]


# ----------------------------------------------------------------------------- every year


def ending(within) -> list:
	"""The last assignment of each employee, when it ends in the next ``within`` days or has just ended."""
	rows = frappe.get_all(
		ASSIGNMENT,
		filters={"docstatus": 1, "effective_to": (">=", add_days(today(), -LOOK_BACK))},
		fields=["name", "employee", "leave_policy", "effective_from", "effective_to", "carry_forward"],
		order_by="effective_from",
	)
	last = {r.employee: r for r in rows}
	return [r for r in last.values() if getdate(r.effective_to) <= getdate(add_days(today(), within))]
