"""Every employee's leave balance on one screen: the annual leave in detail, the sick days and what the
next one is paid, what is left of the other leaves, and who needs attention.

On a date ahead it adds the days the monthly accrual will have given by then."""

import frappe
from frappe import _
from frappe.utils import add_months, add_years, flt, getdate, today
from frappe.utils.jinja_globals import is_rtl

from ksa_leave_tickets.accrual.balance import FIELDS, LeaveBalances
from ksa_leave_tickets.accrual.engine import get_settings
from ksa_leave_tickets.leaves import HAJJ, SICK, kind_of, place_of, rules, sick, types_of
from ksa_leave_tickets.leaves.sick import number
from ksa_leave_tickets.reporting import BLUE, card, chart, good_or_bad, total

EVERYONE, ATTENTION = "Everyone", "Needs Attention"
NEGATIVE = "Below Zero"
TOO_MANY = "Asked for More Than the Balance"
LOST = "Days That End Soon"
OLD = "More Than a Year's Days"
NOT_TAKEN = "No Leave for a Year"
NO_BALANCE = "Without a Balance"
WAITING = "Waiting for Approval"
YEARS_AHEAD = 2
BANDS = (0, 10, 20, 30, 60)


def execute(filters=None):
	filters = frappe._dict(filters or {})
	settings = get_settings()
	leave_type = filters.leave_type or settings.annual_leave_type
	if not leave_type:
		frappe.throw(_("Set the Annual Leave Type in KSA HR Settings or choose a Leave Type"))
	on = getdate(filters.as_on or today())
	if on > getdate(add_years(today(), YEARS_AHEAD)):
		frappe.throw(_("Choose a date in the next two years."))

	staff = employees(filters, on)
	balances = LeaveBalances(staff, leave_type, on, settings)
	found = balances.rows()
	rows = [row_of(emp, found[emp.name], balances) for emp in staff]
	sick_types = [t for t in types_of(SICK) if t != leave_type]
	if sick_types:
		add_sick_days(rows, on)
	others = add_other_leaves(rows, on, {leave_type, *sick_types}) if filters.other_leaves else []

	columns = get_columns(rows, balances, bool(sick_types), others)
	shown = [r for r in rows if chosen(r, filters.show or EVERYONE)]
	main = "expected" if balances.ahead else "balance"
	return columns, shown, None, get_chart(shown, main), get_summary(shown, rows, main)


def employees(filters, on):
	"""Everybody who works on that day and whose balance was not paid out. Permissions apply."""
	conditions = {"status": ("in", ["Active", "Left"]), "date_of_joining": ("<=", on)}
	if filters.company:
		conditions["company"] = filters.company
	if filters.department:
		conditions["department"] = ("in", [filters.department, *frappe.db.get_descendants("Department", filters.department)])
	if filters.employee:
		conditions["name"] = filters.employee
	rows = frappe.get_list(
		"Employee",
		filters=conditions,
		fields=[*FIELDS, "employee_name", "department", "status"],
		order_by="employee_name",
		limit_page_length=0,
	)
	settled = set(frappe.get_all("KSA Leave Settlement", filters={"docstatus": 1}, pluck="employee"))
	return [
		r for r in rows
		if r.name not in settled and (getdate(r.relieving_date) >= on if r.relieving_date else r.status == "Active")
	]


def row_of(emp, b, balances):
	row = frappe._dict(
		employee=emp.name, employee_name=emp.employee_name, department=emp.department,
		# for the links of the days
		company=emp.company, leave_type=balances.leave_type, live=b.live,
		period_from=b.allocation and b.allocation.from_date, period_to=b.until,
	)
	for field in (
		"yearly", "carried", "added", "taken", "lapsed", "balance", "to_earn", "to_lapse", "expected", "booked", "available",
		"waiting", "last_leave", "next_leave",
	):  # fmt: skip
		row[field] = b.get(field)
	row.flags = dict(worth_a_look(emp, b, balances))
	row.attention = " | ".join(row.flags.values())
	return row


def worth_a_look(emp, b, balances):
	"""What HR should look at, the most urgent first: (kind, text)."""
	on, left = balances.on, b.available
	year_ago = getdate(add_years(on, -1))
	if left is not None and left < -0.001:
		yield NEGATIVE, _("{0} days below zero").format(number(-left))
	if b.waiting and b.waiting > max(left or 0, 0) + 0.001:
		yield TOO_MANY, _("Asked for {0} days, and {1} are left").format(number(b.waiting), number(max(left or 0, 0)))
	lost = balances.lost_soon(b)
	if lost:
		yield LOST, _("{0} days end after {1}").format(number(lost[0]), frappe.format(lost[1], "Date"))
	if balances.older_than_a_year(b):
		yield OLD, _("More than a year's days")
	# only for somebody whose annual leave has been on the system for a year
	if b.yearly and b.known_since and getdate(b.known_since) <= year_ago and not b.next_leave and (not b.last_leave or b.last_leave < year_ago):
		yield NOT_TAKEN, _("No leave for a year")
	if not b.allocation and not b.expected and not emp.ksa_exclude_from_accrual and getdate(emp.date_of_joining) <= getdate(add_months(on, -1)):
		yield NO_BALANCE, _("No balance on this date")


def chosen(row, show):
	if show == EVERYONE:
		return True
	if show == WAITING:
		return bool(row.waiting)
	return bool(row.flags) if show == ATTENTION else show in row.flags


def add_sick_days(rows, on):
	leaves = sick.applications([r.employee for r in rows], on)
	steps = sick.steps_of()
	for row in rows:
		days = [day for leave in leaves.get(row.employee, []) for day in sick.dates(leave, on)]
		row.sick_used, share = sick.used_on(days, on, steps)
		row.sick_pay = flt(share * 100, 1) if row.sick_used else None


def add_other_leaves(rows, on, shown):
	"""What is left of every other leave with an allocation on that date, in the order of the law. A leave
	the employee can't take on that date (Hajj) stays empty."""
	from hrms.hr.doctype.leave_application.leave_application import get_leave_balance_on

	about = {r.employee: r for r in rows}
	given, touched = other_allocations(list(about), on)
	types = sorted({t for _e, t in given if t not in shown}, key=lambda t: (place_of(t), t))
	columns = {t: f"leave_{i}" for i, t in enumerate(types)}
	for (employee, leave_type), days in given.items():
		if leave_type not in columns:
			continue
		if kind_of(leave_type) == HAJJ and rules.hajj_problem(employee, on):
			continue
		left = get_leave_balance_on(employee, leave_type, on, to_date=on) if (employee, leave_type) in touched else days
		about[employee][columns[leave_type]] = flt(left, 3)
	return [(field, leave_type) for leave_type, field in columns.items()]


def other_allocations(names, on):
	"""{(employee, leave type): days given}, and the pairs HRMS has to work out because something was taken,
	carried over or ended. The rest, most of them, need no query of their own."""
	if not names:
		return {}, set()
	ledger = frappe.get_all(
		"Leave Ledger Entry",
		filters={"employee": ("in", names), "docstatus": 1, "is_lwp": 0, "from_date": ("<=", on), "to_date": (">=", on)},
		fields=["employee", "leave_type", "leaves", "transaction_type", "is_carry_forward", "is_expired"],
	)
	given = {}
	for r in ledger:
		if r.transaction_type == "Leave Allocation" and not r.is_expired:
			given[r.employee, r.leave_type] = given.get((r.employee, r.leave_type), 0) + flt(r.leaves)
	touched = {(r.employee, r.leave_type) for r in ledger if r.is_carry_forward or r.transaction_type != "Leave Allocation"}
	touched |= {
		tuple(r)
		for r in frappe.get_all(
			"Leave Ledger Entry",
			filters={"employee": ("in", names), "docstatus": 1, "leaves": ("<", 0)},
			fields=["employee", "leave_type"],
			distinct=True,
			as_list=True,
		)
	}
	return given, touched


# ----------------------------------------------------------------------------- what the screen shows


def get_columns(rows, balances, has_sick, others):
	# the side is given because the table decides it from the first row, and that cell may be empty
	start = "right" if is_rtl() else "left"
	days = lambda field, label, width, **extra: {  # noqa: E731
		"fieldname": field, "label": label, "fieldtype": "Float", "precision": 2, "width": width, "align": "right", **extra,
	}
	any_of = lambda field: any(flt(r.get(field)) for r in rows)  # noqa: E731
	columns = [
		{"fieldname": "employee", "label": _("Employee"), "fieldtype": "Link", "options": "Employee", "width": 140},
		{"fieldname": "employee_name", "label": _("Employee Name"), "fieldtype": "Data", "width": 160},
		{"fieldname": "department", "label": _("Department"), "fieldtype": "Link", "options": "Department", "width": 135},
		# the answer first
		days("balance", _("Leave Balance"), 130),
	]
	if balances.ahead:
		columns.append(days("expected", _("Expected Balance"), 150))
	columns += [
		days("available", _("Left to Book"), 115),
		days("waiting", _("Waiting for Approval"), 170),
		{"fieldname": "attention", "label": _("Needs Attention"), "fieldtype": "Data", "width": 320, "align": start},
	]
	# then what the balance is made of
	if any_of("yearly"):
		columns.append(days("yearly", _("Yearly Entitlement"), 155, disable_total=1))
	columns += [
		days("carried", _("Carried Forward"), 140),
		days("added", _("Days Added"), 115),
		days("taken", _("Days Taken"), 115),
	]
	if any_of("lapsed"):
		columns.append(days("lapsed", _("Days Ended"), 115))
	if balances.ahead:
		columns.append(days("to_earn", _("To Be Added by Then"), 175))
		if any_of("to_lapse"):
			columns.append(days("to_lapse", _("Not Carried Over"), 140))
	columns += [
		days("booked", _("Booked Ahead"), 130),
		{"fieldname": "last_leave", "label": _("Last Leave Ended On"), "fieldtype": "Date", "width": 165, "align": start},
		{"fieldname": "next_leave", "label": _("Next Leave"), "fieldtype": "Date", "width": 125, "align": start},
	]
	if has_sick:
		columns += [
			days("sick_used", _("Sick Days Used"), 140),
			{"fieldname": "sick_pay", "label": _("Pay of the Next Sick Day"), "fieldtype": "Percent", "width": 190, "align": "right", "disable_total": 1},
		]
	return columns + [days(field, _(leave_type), min(max(9 * len(_(leave_type)) + 30, 120), 280)) for field, leave_type in others]


def get_summary(shown, rows, main):
	look = sum(1 for r in rows if r.flags)
	waiting = total(shown, "waiting", 2)
	balance = total(shown, main, 2)
	# as text: Frappe would write the days with three decimals
	return [
		card(_("Employees"), len(shown), "Int"),
		card(_("Leave Balance (Days)") if main == "balance" else _("Expected Balance (Days)"), balance, "Data"),
		card(_("Average per Employee (Days)"), flt(balance / len(shown), 1) if shown else 0, "Data"),
		card(_("Waiting for Approval (Days)"), waiting, "Data", "Orange" if waiting else "Green"),
		card(_("Needs Attention"), look, "Int", good_or_bad(look, bad="Orange")),
	]


def get_chart(rows, main):
	"""How many employees have how many days."""
	counts = [0] * (len(BANDS) + 1)
	for r in rows:
		counts[sum(1 for band in BANDS if flt(r[main]) >= band)] += 1
	labels = [
		_(NEGATIVE),
		*(_("{0} to {1} days").format(a, b) for a, b in zip(BANDS, BANDS[1:], strict=False)),
		_("{0} days or more").format(BANDS[-1]),
	]
	if not counts[0]:
		labels, counts = labels[1:], counts[1:]
	return chart(labels, [(_("Employees"), counts)], fieldtype="Int", colors=[BLUE]) if rows else None

