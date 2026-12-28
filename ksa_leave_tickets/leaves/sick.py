"""The pay of a sick leave (Article 117): the first 30 days in full, the next 60 at three quarters, then
30 without pay, in a year that starts with the first sick day.

The days are counted from the approved Leave Applications, so one leave type is enough and nobody
splits a request where the pay changes. The steps are a table in KSA HR Settings. An official holiday
inside the leave is paid in full (Article 24 of the executive regulations)."""

from datetime import timedelta

import frappe
from frappe import _
from frappe.utils import add_years, cint, flt, getdate

from ksa_leave_tickets import ksa_law
from ksa_leave_tickets.leaves import APPLICATION, SETTINGS, SICK, kind_of, types_of

# ------------------------------------------------------------------------- the calculation


def pay_share(used, part, steps) -> float:
	"""The share of the wage (0 to 1) for a day, or half a day, after ``used`` sick days of the year."""
	paid = start = 0.0
	for days, percent in steps:
		end = start + days
		paid += max(min(used + part, end) - max(used, start), 0) * percent / 100
		start = end
	return paid / part


def follow(days, steps) -> list:
	"""Each sick day with its share of the wage. ``days``: [(date, 1 or 0.5)] in order."""
	out, year, used = [], None, 0.0
	for day, part in days:
		if year is None or day >= getdate(add_years(year, 1)):
			year, used = day, 0.0
		out.append(frappe._dict(day=day, part=part, share=pay_share(used, part, steps), year=year, used=used + part))
		used += part
	return out


def used_on(days, on, steps):
	"""(sick days used on ``on``, in the year that started with the first one; pay of the next day)"""
	last = follow([d for d in days if d[0] <= on], steps)[-1:]
	used = last[0].used if last and on < getdate(add_years(last[0].year, 1)) else 0.0
	return used, pay_share(used, 1, steps)


def steps_of(settings=None) -> list:
	rows = (settings or frappe.get_cached_doc(SETTINGS)).get("sick_pay_steps")
	return [(flt(r.days), flt(r.pay_percent)) for r in rows] if rows else list(ksa_law.SICK_PAY)


# ----------------------------------------------------------------------------- the sick days


def holidays(employee, start, end, official=False) -> set:
	"""The dates of the employee's holiday list; ``official``: without the weekly days off."""
	from hrms.hr.utils import get_holidays_for_employee

	rows = get_holidays_for_employee(employee, start, end, raise_exception=False, only_non_weekly=official)
	return {getdate(r.holiday_date) for r in rows}


def dates(row, until=None):
	"""[(date, 1 or 0.5)] of a leave application, up to ``until``."""
	day, last = getdate(row.from_date), getdate(row.to_date)
	half = getdate(row.half_day_date or row.from_date) if cint(row.half_day) else None
	last = min(last, until) if until else last
	skip = set()
	if last >= day and not cint(frappe.get_cached_value("Leave Type", row.leave_type, "include_holiday")):
		skip = holidays(row.employee, day, last)
	out = []
	while day <= last:
		if day not in skip:
			out.append((day, 0.5 if day == half else 1.0))
		day += timedelta(days=1)
	return out


def sick_days(employee, until, extra=None, exclude=None) -> list:
	"""[(date, 1 or 0.5)] of the approved sick leaves until a date, and of ``extra``, a request that is
	still on the screen."""
	if not types_of(SICK):
		return []
	rows = applications([employee], until, exclude).get(employee, [])
	if extra:
		rows = sorted([*rows, extra], key=lambda r: getdate(r.from_date))
	return [day for row in rows for day in dates(row, getdate(until))]


def applications(employees, until, exclude=None) -> dict:
	"""{employee: the approved sick leaves that started by ``until``, the oldest first}"""
	out = {}
	for row in frappe.get_all(
		APPLICATION,
		filters={
			"employee": ("in", employees),
			"leave_type": ("in", types_of(SICK)),
			"docstatus": 1,
			"status": "Approved",
			"from_date": ("<=", until),
			"name": ("!=", exclude or ""),
		},
		fields=["employee", "leave_type", "from_date", "to_date", "half_day", "half_day_date"],
		order_by="from_date",
	):
		out.setdefault(row.employee, []).append(row)
	return out


def for_slip(slip):
	"""The sick days of a salary slip and the days they take off its pay, or None."""
	start, end = getdate(slip.start_date), getdate(slip.end_date)
	days = [x for x in follow(sick_days(slip.employee, end), steps_of()) if x.day >= start]
	if not days:
		return None
	weights = working_days(slip, start, end)
	official = holidays(slip.employee, start, end, official=True)
	half = 1 - (flt(frappe.db.get_single_value("Payroll Settings", "daily_wages_fraction_for_half_day")) or 0.5)
	unpaid = 0.0
	for x in days:
		x.share = 1.0 if x.day in official else x.share
		unpaid += weights.get(x.day, 0) * (half if x.part < 1 else 1) * (1 - x.share)
	return frappe._dict(unpaid=flt(unpaid, 6), days=days)


def working_days(slip, start, end) -> dict:
	"""{date: 1} for the days HRMS counts in the salary of this month (Payroll Settings may leave the
	holidays out, and version 16 has holidays of half a day)."""
	first = max(start, getdate(slip.joining_date or start))
	last = min(end, getdate(slip.relieving_date or end))
	out = {first + timedelta(days=n): 1 for n in range((last - first).days + 1)}
	if not cint(frappe.db.get_single_value("Payroll Settings", "include_holidays_in_total_working_days")):
		half = {getdate(d) for d in slip.get_half_day_holidays_for_employee(start, end)} if hasattr(slip, "get_half_day_holidays_for_employee") else set()
		for day in slip.get_holidays_for_employee(start, end):
			if getdate(day) in out:
				out[getdate(day)] = 0.5 if getdate(day) in half else 0
	return out


# --------------------------------------------------------------------------------- the text


def number(value) -> str:
	return f"{flt(value, 2):g}"


def comma_list(texts) -> str:
	return (_(",") + " ").join(texts)


def pay_text(parts) -> str:
	"""``parts``: [(days, percent)], for example "30 in full, 60 at 75%, 30 unpaid"."""
	texts = []
	for days, percent in parts:
		if percent >= 100:
			texts.append(_("{0} in full").format(number(days)))
		elif percent <= 0:
			texts.append(_("{0} unpaid").format(number(days)))
		else:
			texts.append(_("{0} at {1}%").format(number(days), number(percent)))
	return comma_list(texts)


def by_share(days) -> list:
	"""[(days, percent)] from the best paid to the least."""
	total = {}
	for x in days:
		percent = flt(x.share * 100, 2)
		total[percent] = total.get(percent, 0) + x.part
	return [(total[p], p) for p in sorted(total, reverse=True)]


def slip_note(found) -> str:
	last = found.days[-1]
	return _("Sick days in this salary: {0}. Days taken off the pay: {1}. Sick days since {2}: {3}.").format(
		pay_text(by_share(found.days)), number(found.unpaid), frappe.format(last.year, "Date"), number(last.used)
	)


def request_note(row, name=None) -> str | None:
	"""How the days of a request will be paid. ``row``: employee, leave_type and the dates."""
	if kind_of(row.leave_type) != SICK or not (row.from_date and row.to_date):
		return None
	start, end = getdate(row.from_date), getdate(row.to_date)
	if end < start or (end - start).days > 366:
		return None
	mine = [x for x in follow(sick_days(row.employee, end, extra=row, exclude=name), steps_of()) if start <= x.day <= end]
	if not mine:
		return None
	official = holidays(row.employee, start, end, official=True)
	for x in mine:
		x.share = 1.0 if x.day in official else x.share
	return _("Pay of these days: {0}. Sick days since {1}, these included: {2}.").format(
		pay_text(by_share(mine)), frappe.format(mine[-1].year, "Date"), number(mine[-1].used)
	)


@frappe.whitelist()
def explain(employee, leave_type, from_date, to_date, half_day=0, half_day_date=None, name=None):
	"""The note under the days of a Leave Application, for whoever may see it."""
	if name and frappe.db.exists(APPLICATION, {"name": name, "employee": employee}):
		allowed = frappe.has_permission(APPLICATION, "read", name)
	else:
		own = frappe.db.get_value("Employee", employee, "user_id") == frappe.session.user
		name, allowed = None, own or frappe.has_permission("Employee", "read", employee)
	if not allowed:
		return None
	row = frappe._dict(
		employee=employee, leave_type=leave_type, from_date=from_date, to_date=to_date,
		half_day=cint(half_day), half_day_date=half_day_date,
	)
	return request_note(row, name)
