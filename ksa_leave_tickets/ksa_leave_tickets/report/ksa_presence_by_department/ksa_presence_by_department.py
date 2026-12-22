"""How many people are at work and how many are away on a day, by department, or name by name."""

import frappe
from frappe import _
from frappe.utils import getdate, today

from ksa_leave_tickets.people import ABSENT, LEAVE
from ksa_leave_tickets.people.presence import by_department, department_names, on_day, uses_attendance
from ksa_leave_tickets.reporting import BLUE, GREY, ORANGE, RED, card, chart

DEPARTMENTS, AWAY, EVERYBODY = "By Department", "People on Leave", "Everybody"


def execute(filters=None):
	filters = frappe._dict(filters or {})
	on = getdate(filters.date or today())
	people = on_day(on, filters.company, filters.department)
	departments = by_department(people)
	attendance = uses_attendance([r.name for r in people], on)
	show = filters.show or DEPARTMENTS
	if show == DEPARTMENTS:
		rows = departments
		for d in rows:
			d.label = _(d.label) if d.label else _("No Department")
	else:
		names = department_names()
		rows = [r for r in people if show == EVERYBODY or r.state == LEAVE]
		rows.sort(key=lambda r: (str(r.get("back_on") or "9999"), r.employee_name or "") if show == AWAY else (r.department or "", r.employee_name or ""))
		for r in rows:
			r.employee = r.name
			r.department_label = _(names.get(r.department, "")) if r.department else ""
			r.state_label = _(r.state) + (f" ({_('Half Day')})" if r.half_day else "")
			r.leave_type = _(r.leave_type) if r.get("leave_type") else r.get("holiday")
	return columns(show, attendance), rows, None, get_chart(departments), summary(people, attendance)


def columns(show, attendance):
	number = lambda field, label, width=110: {"fieldname": field, "label": label, "fieldtype": "Int", "width": width}  # noqa: E731
	if show == DEPARTMENTS:
		return [
			{"fieldname": "label", "label": _("Department"), "fieldtype": "Data", "width": 220},
			number("total", _("Employees")),
			number("at_work", _("At Work")),
			number("on_leave", _("On Leave")),
			number("day_off", _("Day Off")),
			*([number("checked_in", _("Checked In")), number("absent", _("Absent"))] if attendance else []),
			{"fieldname": "share", "label": _("At Work %"), "fieldtype": "Percent", "precision": 1, "width": 130, "disable_total": 1},
		]
	return [
		{"fieldname": "employee", "label": _("Employee"), "fieldtype": "Link", "options": "Employee", "width": 140},
		{"fieldname": "employee_name", "label": _("Employee Name"), "fieldtype": "Data", "width": 180},
		{"fieldname": "department_label", "label": _("Department"), "fieldtype": "Data", "width": 160},
		{"fieldname": "state_label", "label": _("Status"), "fieldtype": "Data", "width": 120},
		{"fieldname": "leave_type", "label": _("Leave Type"), "fieldtype": "Data", "width": 150},
		{"fieldname": "from_date", "label": _("From"), "fieldtype": "Date", "width": 115},
		{"fieldname": "to_date", "label": _("To"), "fieldtype": "Date", "width": 115},
		{"fieldname": "back_on", "label": _("Back On"), "fieldtype": "Date", "width": 115},
		{"fieldname": "days_left", "label": _("Days Until Back"), "fieldtype": "Int", "width": 115},
		{"fieldname": "leave", "label": _("Leave Application"), "fieldtype": "Link", "options": "Leave Application", "width": 160},
	]


def summary(people, attendance):
	total = by_department([frappe._dict(r, department="all") for r in people])
	t = total[0] if total else frappe._dict(total=0, at_work=0, on_leave=0, day_off=0, checked_in=0, absent=0)
	cards = [
		card(_("Employees"), t.total, "Int", "Grey"),
		card(_("At Work"), t.at_work, "Int", "Blue"),
		card(_("On Leave"), t.on_leave, "Int", "Orange" if t.on_leave else "Grey"),
		card(_("Day Off"), t.day_off, "Int", "Grey"),
	]
	if attendance:
		cards += [card(_("Checked In"), t.checked_in, "Int", "Green"), card(_("Absent"), t.absent, "Int", "Red" if t.absent else "Grey")]
	return cards


def get_chart(departments):
	shown = departments[:15]
	parts = [(_("At Work"), "at_work", BLUE), (_("On Leave"), "on_leave", ORANGE), (_("Day Off"), "day_off", GREY), (_(ABSENT), "absent", RED)]
	used = [p for p in parts if any(d[p[1]] for d in shown)]
	return chart(
		[_(d.label) if d.label else _("No Department") for d in shown],
		[(label, [d[field] for d in shown]) for label, field, _color in used],
		fieldtype="Int",
		colors=[color for *_x, color in used],
		barOptions={"stacked": 1},
	)
