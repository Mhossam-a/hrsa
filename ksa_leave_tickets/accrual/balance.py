"""The balance of one leave type for many employees, on any day.

* A day the allocation covers: HRMS's own figures, the ones the leave request checks.
* A day still ahead: the same figures, plus the days the monthly accrual will have added by then, minus
  the days that are not carried over a new year."""

import frappe
from frappe.utils import add_days, add_years, cint, date_diff, flt, getdate, today

from ksa_leave_tickets.accrual import calc
from ksa_leave_tickets.accrual.engine import (
	MANAGED_FIELD,
	get_settings,
	get_timelines,
	is_live_for,
	unposted_accruals,
)

APPLICATION = "Leave Application"
# what every function here needs to know about an employee
FIELDS = ("name", "company", "date_of_joining", "relieving_date", "ksa_service_start_date", "ksa_exclude_from_accrual")
PRECISION = 3


class LeaveBalances:
	"""``rows()`` gives {employee: balance} on ``on``. ``staff``: Employee rows with ``FIELDS``."""

	def __init__(self, staff, leave_type, on, settings=None):
		self.staff, self.leave_type, self.on = staff, leave_type, getdate(on)
		self.settings = settings or get_settings()
		self.names = [e.name for e in staff]
		self.ahead = self.on > getdate(today())
		self.rules = frappe.db.get_value(
			"Leave Type",
			leave_type,
			["is_carry_forward", "maximum_carry_forwarded_leaves", "expire_carry_forwarded_leaves_after_days", "is_earned_leave"],
			as_dict=True,
		)

	def rows(self) -> dict:
		if not self.staff:
			return {}
		allocations = self.allocations()
		leaves = self.leaves()
		timelines = get_timelines(self.names) if self.leave_type == self.settings.annual_leave_type else {}
		out = {}
		for emp in self.staff:
			mine = allocations.get(emp.name, [])
			row = frappe._dict(
				known_since=mine[0].from_date if mine else None,
				live=is_live_for(emp, self.settings, self.leave_type),
				**self.posted(emp.name, self.allocation_for(mine)),
				**self.requests(leaves.get(emp.name, [])),
			)
			row.yearly = self.days_a_year(emp, row, timelines.get(emp.name))
			out[emp.name] = row
		if self.ahead:
			self.add_the_days_to_come(out)
		for row in out.values():
			after = row.expected if self.ahead else row.balance
			row.available = None if after is None else flt(after - row.booked, PRECISION)
		return out

	# ------------------------------------------------------------------ what HRMS has

	def allocations(self) -> dict:
		out = {}
		for row in frappe.get_all(
			"Leave Allocation",
			filters={"employee": ("in", self.names), "leave_type": self.leave_type, "docstatus": 1},
			fields=["name", "employee", "from_date", "to_date", "new_leaves_allocated", "leave_policy_assignment", MANAGED_FIELD],
			order_by="from_date",
		):
			out.setdefault(row.employee, []).append(row)
		return out

	def allocation_for(self, allocations):
		"""The allocation of the day; for a day after the last one, the allocation that runs today."""
		for day in (self.on, getdate(today())) if self.ahead else (self.on,):
			for row in reversed(allocations):
				if getdate(row.from_date) <= day <= getdate(row.to_date):
					return row
		return None

	def posted(self, employee, allocation) -> dict:
		from hrms.hr.doctype.leave_application.leave_application import (
			get_leave_allocation_records,
			get_leave_balance_on,
			get_leaves_for_period,
		)

		out = dict.fromkeys(("carried", "added", "taken", "lapsed", "balance", "booked", "carried_left"), 0.0)
		out.update(allocation=allocation, until=None, carried_until=None)
		if not allocation:
			return out
		until = getdate(allocation.to_date)
		day = min(self.on, until)
		found = get_leave_allocation_records(employee, day, self.leave_type).get(self.leave_type)
		if not found:  # the first days of the year are not posted yet
			return out | {"until": until}
		used = lambda start, end: -flt(get_leaves_for_period(employee, self.leave_type, start, end)) if start <= end else 0.0  # noqa: E731
		start = getdate(found.from_date)
		carried, added, taken = flt(found.unused_leaves), flt(found.new_leaves_allocated), used(start, day)
		booked = used(getdate(add_days(day, 1)), until)
		balance = flt(get_leave_balance_on(employee, self.leave_type, day, to_date=day))
		days = cint(self.rules.expire_carry_forwarded_leaves_after_days)
		last = min(getdate(add_days(allocation.from_date, days - 1)), until) if days and carried > 0 else None
		if last and last <= day:
			balance += booked  # from the end of the carried days on, HRMS takes the booked leaves off as well
		elif last and last < until:
			out.update(carried_until=last, carried_left=flt(max(carried - used(start, last), 0), PRECISION))
		out.update(
			until=until,
			carried=flt(carried, PRECISION),
			added=flt(added, PRECISION),
			taken=flt(taken, PRECISION),
			balance=flt(balance, PRECISION),
			lapsed=flt(carried + added - taken - balance, PRECISION),
			booked=flt(booked, PRECISION),
		)
		return out

	def leaves(self) -> dict:
		out = {}
		for row in frappe.get_all(
			APPLICATION,
			filters={
				"employee": ("in", self.names), "leave_type": self.leave_type, "docstatus": ("<", 2),
				"status": ("in", ["Approved", "Open"]),
			},
			fields=["employee", "from_date", "to_date", "status", "docstatus", "total_leave_days"],
			order_by="from_date",
		):
			out.setdefault(row.employee, []).append(row)
		return out

	def requests(self, leaves) -> dict:
		"""The last leave, the next one, and the days nobody has answered yet."""
		approved = [r for r in leaves if r.docstatus == 1 and r.status == "Approved"]
		waiting = [r for r in leaves if r.docstatus == 0 and r.status == "Open"]
		started = [getdate(r.to_date) for r in approved if getdate(r.from_date) <= self.on]
		coming = [getdate(r.from_date) for r in approved if getdate(r.from_date) > self.on]
		return {
			"last_leave": max(started, default=None),
			"next_leave": min(coming, default=None),
			"waiting": flt(sum(flt(r.total_leave_days) for r in waiting), PRECISION),
		}

	def days_a_year(self, emp, row, timeline):
		if row.allocation and row.allocation.leave_policy_assignment:
			return flt(row.allocation.new_leaves_allocated)
		if self.leave_type != self.settings.annual_leave_type:
			return None
		days = calc.entitlement_on(self.on, timeline, self.settings.rules)
		start = getdate(emp.ksa_service_start_date or emp.date_of_joining)
		return days.days_after if self.on >= calc.add_years(start, int(days.threshold_years)) else days.days_before

	# ------------------------------------------------------------------ a day still ahead

	def add_the_days_to_come(self, rows):
		"""``to_earn``, ``to_lapse`` and ``expected``. A new year has no allocation yet, so what is left on
		its first day is carried over here the way HRMS will do it."""
		years, stops, earned = {}, {}, {}
		for emp in self.staff:
			ends, end = [], rows[emp.name].until
			while end and end < self.on:
				ends.append(end)
				end = getdate(add_years(end, 1))
			joined = getdate(emp.date_of_joining)
			granted = [calc.granted_through(getdate(add_days(x, 1)), self.settings.timing, joined) for x in ends]
			years[emp.name] = ends
			stops[emp.name] = [min(x, g) for x, g in zip(ends, granted, strict=True)]
			stops[emp.name].append(calc.granted_through(self.on, self.settings.timing, joined))
		for i in range(max(map(len, stops.values()))):
			live = [e for e in self.staff if rows[e.name].live and len(stops[e.name]) > i]
			days = unposted_accruals(live, self.settings, self.leave_type, {e.name: stops[e.name][i] for e in live})
			for emp in live:
				earned.setdefault(emp.name, []).append(days.get(emp.name, (0.0, []))[0])
		for name, row in rows.items():
			if not row.live and (not row.allocation or years[name] or self.rules.is_earned_leave):
				row.update(to_earn=None, to_lapse=None, expected=None)  # nobody has given the days of that time yet
			else:
				row.update(self.follow(row.balance, years[name], earned.get(name) or [0.0]))

	def follow(self, balance, years, earned) -> dict:
		"""``earned``: the days to come until the end of each of ``years``, and until the date."""
		lost = before = 0.0
		for i, days in enumerate(earned):
			balance += days - before
			before = days
			if i < len(years):
				kept = self.carried_over(balance, years[i], years[i + 1] if i + 1 < len(years) else self.on)
				lost += balance - kept
				balance = kept
		return {"to_earn": flt(before, PRECISION), "to_lapse": flt(lost, PRECISION), "expected": flt(balance, PRECISION)}

	def carried_over(self, balance, year_end, on):
		"""What is left of ``balance`` on ``on``, in the year after ``year_end``."""
		if not cint(self.rules.is_carry_forward):
			return 0.0
		most, days = flt(self.rules.maximum_carry_forwarded_leaves), cint(self.rules.expire_carry_forwarded_leaves_after_days)
		if days and date_diff(on, year_end) > days:
			return min(balance, 0.0)
		return min(balance, most) if most else balance

	# ------------------------------------------------------------------ worth a look

	def lost_soon(self, row, within=90):
		"""(days, last day) of the balance that ends in the coming days, or None."""
		if not row.until or (row.available or 0) <= 0:
			return None
		if row.carried_until and row.carried_left and date_diff(row.carried_until, self.on) <= within:
			return min(row.carried_left, row.available), row.carried_until
		if date_diff(row.until, self.on) <= within:
			most = flt(self.rules.maximum_carry_forwarded_leaves)
			kept = (min(row.available, most) if most else row.available) if cint(self.rules.is_carry_forward) else 0
			if row.available - kept > 0.001:
				return flt(row.available - kept, PRECISION), row.until
		return None

	def older_than_a_year(self, row) -> bool:
		"""More days than the employee earns in a year, so some of them are from the year before. The days
		a policy gives in advance, on the first day of its year, are not earned yet."""
		if not row.yearly or row.available is None:
			return False
		advance = 0.0
		if row.allocation and row.until and row.allocation.leave_policy_assignment:
			whole = date_diff(row.until, row.allocation.from_date) + 1
			advance = row.added * max(date_diff(row.until, self.on), 0) / whole
		return row.available - advance > row.yearly + 0.001
