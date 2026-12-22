"""Where every employee is on a day: on leave, on a day off, absent, checked in, or simply at work.

It reads the approved leave applications, the holiday lists, and the attendance and check-ins when the
company uses them. Without attendance everybody who is not away counts as at work."""

import frappe
from frappe.utils import add_days, cint, date_diff, getdate, today

from ksa_leave_tickets.people import ABSENT, AT_WORK, EXPECTED, IN, LEAVE, OFF

APPLICATION = "Leave Application"
HOLIDAYS = "Holiday List Assignment"  # HRMS v16; on v15 the list is a field of the Employee
NO_DEPARTMENT = ""
# a leave writes attendance of its own (On Leave, Half Day), which says nothing about who came
CAME = ("Present", "Work From Home")


def staff(on, company=None, department=None):
	"""The employees of that day, the ones who left later included. Permissions apply."""
	conditions = {"date_of_joining": ("<=", on), "status": ("in", ["Active", "Left"])}
	if company:
		conditions["company"] = company
	if department:
		conditions["department"] = ("in", [department, *frappe.db.get_descendants("Department", department)])
	rows = frappe.get_list(
		"Employee",
		filters=conditions,
		fields=["name", "employee_name", "image", "company", "department", "designation", "status", "relieving_date", "holiday_list"],
		limit_page_length=0,
		order_by="employee_name",
	)
	return [r for r in rows if (getdate(r.relieving_date) >= on if r.relieving_date else r.status == "Active")]


def leaves_between(employees, start, end, statuses=("Approved",)):
	"""Leave applications that touch the period, the earliest first."""
	if not employees:
		return []
	rows = frappe.get_all(
		APPLICATION,
		filters={"docstatus": ("<", 2), "status": ("in", list(statuses)), "from_date": ("<=", end), "to_date": (">=", start)},
		fields=["name", "employee", "leave_type", "from_date", "to_date", "half_day", "half_day_date", "total_leave_days", "status", "docstatus"],
		order_by="from_date, creation",
	)
	wanted = set(employees)
	return [r for r in rows if r.employee in wanted and (r.docstatus == 1 or r.status == "Open")]


def is_half_day(leave, on):
	return bool(cint(leave.half_day)) and getdate(leave.half_day_date or leave.from_date) == on


def holidays_on(rows, on) -> dict:
	"""{employee: what the day is called} for everybody who has it off."""
	lists = {}
	if frappe.db.exists("DocType", HOLIDAYS):
		assigned = {}
		for r in frappe.get_all(
			HOLIDAYS, filters={"docstatus": 1, "from_date": ("<=", on)}, fields=["assigned_to", "holiday_list"], order_by="from_date"
		):
			assigned[r.assigned_to] = r.holiday_list
		lists = {r.name: assigned.get(r.name) or assigned.get(r.company) for r in rows}
	else:
		company_list = dict(frappe.get_all("Company", fields=["name", "default_holiday_list"], as_list=True))
		lists = {r.name: r.holiday_list or company_list.get(r.company) for r in rows}
	used = {x for x in lists.values() if x}
	if not used:
		return {}
	days = {
		h.parent: h.description or ""
		for h in frappe.get_all("Holiday", filters={"parent": ("in", list(used)), "holiday_date": on}, fields=["parent", "description"])
	}
	return {employee: frappe.utils.strip_html(days[name]) for employee, name in lists.items() if name in days}


def attendance_on(names, on):
	"""({employee: status}, {employees who checked in})"""
	marked = dict(
		frappe.get_all(
			"Attendance", filters={"docstatus": 1, "attendance_date": on, "employee": ("in", names)}, fields=["employee", "status"], as_list=True
		)
	)
	checked = set(
		frappe.get_all(
			"Employee Checkin",
			filters={"employee": ("in", names), "time": ("between", [f"{on} 00:00:00", f"{on} 23:59:59"])},
			pluck="employee",
		)
	)
	return marked, checked


def uses_attendance(names, on) -> bool:
	"""Whether somebody was marked or checked in during the two weeks before; if not, nobody is expected to."""
	since = add_days(on, -14)
	return bool(
		names
		and (
			frappe.db.exists(
				"Attendance",
				{"docstatus": 1, "status": ("in", [*CAME, "Absent"]), "attendance_date": ("between", [since, on]), "employee": ("in", names)},
			)
			or frappe.db.exists("Employee Checkin", {"time": ("between", [f"{since} 00:00:00", f"{on} 23:59:59"]), "employee": ("in", names)})
		)
	)


def back_on(leave, others):
	"""The day after the leave, and after any leave that continues it."""
	day = getdate(add_days(leave.to_date, 1))
	for other in sorted(others, key=lambda r: getdate(r.from_date)):
		if getdate(other.from_date) <= day <= getdate(other.to_date):
			day = getdate(add_days(other.to_date, 1))
	return day


def on_day(on=None, company=None, department=None) -> list:
	"""One row for each employee with ``state`` and, on leave, the leave and the day of return."""
	on = getdate(on or today())
	rows = staff(on, company, department)
	names = [r.name for r in rows]
	if not names:
		return []
	leaves = {}
	for leave in leaves_between(names, on, add_days(on, 120)):
		if leave.docstatus == 1:
			leaves.setdefault(leave.employee, []).append(leave)
	off = holidays_on(rows, on)
	marked, checked = attendance_on(names, on)
	for r in rows:
		mine = leaves.get(r.name, [])
		now = next((x for x in mine if getdate(x.from_date) <= on <= getdate(x.to_date)), None)
		r.half_day = int(bool(now and is_half_day(now, on)))
		if now and not r.half_day:
			r.update(
				state=LEAVE,
				leave=now.name,
				leave_type=now.leave_type,
				from_date=getdate(now.from_date),
				to_date=getdate(now.to_date),
				back_on=back_on(now, mine),
			)
			r.days_left = date_diff(r.back_on, on)
		elif marked.get(r.name) == "On Leave":
			r.state = LEAVE
		elif marked.get(r.name) == "Absent":
			r.state = ABSENT
		elif marked.get(r.name) in CAME or r.name in checked:
			r.state = IN
		elif r.name in off:
			r.state, r.holiday = OFF, off[r.name]
		else:
			r.state = EXPECTED
	return rows


def department_names() -> dict:
	return dict(frappe.get_all("Department", fields=["name", "department_name"], as_list=True))


def by_department(rows) -> list:
	"""The counts of each department, the biggest first."""
	names = department_names()
	out = {}
	for r in rows:
		key = r.department or NO_DEPARTMENT
		d = out.setdefault(
			key, frappe._dict(department=key, label=names.get(key, key), total=0, at_work=0, checked_in=0, on_leave=0, day_off=0, absent=0)
		)
		d.total += 1
		d.at_work += r.state in AT_WORK
		d.checked_in += r.state == IN
		d.on_leave += r.state == LEAVE
		d.day_off += r.state == OFF
		d.absent += r.state == ABSENT
	for d in out.values():
		d.share = round(d.at_work / d.total * 100, 1)
	return sorted(out.values(), key=lambda d: (-d.total, d.label or ""))


def coming_days(names, start, days=30) -> dict:
	"""How many people are away on each of the next days: approved, and still waiting for approval."""
	start = getdate(start)
	end = getdate(add_days(start, days - 1))
	approved, waiting = [set() for _i in range(days)], [set() for _i in range(days)]
	leaves = leaves_between(names, start, end, ("Approved", "Open"))
	for leave in leaves:
		target = approved if leave.docstatus == 1 else waiting
		first = max(date_diff(leave.from_date, start), 0)
		last = min(date_diff(leave.to_date, start), days - 1)
		for i in range(first, last + 1):
			target[i].add(leave.employee)
	return {
		"days": [str(add_days(start, i)) for i in range(days)],
		"approved": [len(x) for x in approved],
		"waiting": [len(w - a) for w, a in zip(waiting, approved, strict=True)],
		"leaves": leaves,
	}
