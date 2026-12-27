"""Makes the changes of a contract, and undoes them when it is cancelled.

Everything happens inside the submission, so one error leaves nothing behind. Each change is kept in
the contract's Changes table with what is needed to undo it. A value somebody changed later is not
touched by the undo (its row says Left As Is)."""

import json

import frappe
from frappe import _
from frappe.utils import add_days, get_link_to_form, getdate, today

from ksa_leave_tickets.contracts import CONTRACT, DONE, LEFT, UNDONE, WAITING
from ksa_leave_tickets.contracts import current as now
from ksa_leave_tickets.contracts.plan import build, day, plain
from ksa_leave_tickets.leaves import policy


def apply(doc):
	# two contracts of one employee can't be applied at the same moment
	frappe.db.get_value("Employee", doc.employee, "name", for_update=True)
	plan = build(doc)
	if plan.problems:
		frappe.throw("<br>".join(plan.problems), title=_("The contract can't be submitted yet"))
	doc.set("changes", [])
	doc.waiting_from = None
	entries = []
	for row in plan.rows:
		if not row.action:
			continue
		entry = doc.append(
			"changes",
			{"part": row.part, "item": row.item, "old_text": row.old, "new_text": row.new, "from_date": row.from_date},
		)
		entry.docstatus = doc.docstatus
		if row.do.get("dated") and row.from_date > getdate(today()):
			# a field of the Employee has no date of its own: the daily job fills it on that day
			entry.result, doc.waiting_from = WAITING, row.from_date
		else:
			entries.append((entry, row.do))
	run(doc, entries)


def run(doc, entries):
	emp = frappe.get_doc("Employee", doc.employee)
	touched = False
	for entry, do in entries:
		touched |= DO[do["kind"]](doc, emp, entry, frappe._dict(do))
		entry.result = DONE
	if touched:
		save(emp)


def save(doc, submit=False):
	doc.flags.ignore_permissions = True  # the permission to submit the contract is the one that counts
	doc.save()
	if submit:
		doc.submit()
	return doc


def created(entry, doc, **undo):
	entry.reference_doctype, entry.reference_name = doc.doctype, doc.name
	entry.undo = json.dumps(undo) if undo else None


# --------------------------------------------------------------------------------------- apply


def stored(emp, field):
	"""The value of an Employee field in the form kept in ``undo``."""
	value = emp.get(field)
	if field == "ksa_dependents":
		return plain(now.family_rows(value))
	if value and emp.meta.get_field(field).fieldtype == "Date":
		return str(getdate(value))
	return value or None


def write(emp, field, value):
	if field == "ksa_dependents":
		value = [dict(zip(now.FAMILY_FIELDS, (v or None for v in row), strict=True)) for row in value or []]
		value = [row | {"ticket_eligible": row["ticket_eligible"] or 0} for row in value]
	emp.set(field, value)


def complete(emp, field, value):
	"""A contract from before a family field was added kept shorter rows: the rest comes from the
	employee's own row of the same person, so cancelling neither loses it nor sees it as a change."""
	if field != "ksa_dependents":
		return value
	size = len(now.FAMILY_FIELDS)
	have = {tuple(row[:2]): row for row in stored(emp, field)}
	return [row + have.get(tuple(row[:2]), [""] * size)[len(row) :] for row in value or []]


def set_employee(doc, emp, entry, do):
	values = do["values"]
	old = {field: stored(emp, field) for field in values}
	for field, value in values.items():
		write(emp, field, value)
	entry.reference_doctype, entry.reference_name = "Employee", emp.name
	entry.undo = json.dumps({"new": values, "old": old})
	return True


def add_category(doc, emp, entry, do):
	on = getdate(doc.effective_from)
	row = next((r for r in emp.get(now.CATEGORIES) or [] if r.from_date and getdate(r.from_date) == on), None)
	if not row:
		row = emp.append(now.CATEGORIES, {"from_date": on})
	row.leave_category = doc.leave_category
	row.reason = _("Contract {0}").format(doc.name)
	entry.reference_doctype, entry.reference_name = "Employee", emp.name
	entry.undo = json.dumps({"category": doc.leave_category, "from_date": str(on), "replaces": do.replaces})
	return True


def give_leaves(doc, emp, entry, do):
	"""HRMS makes the balance of each leave of the policy from one assignment."""
	created(entry, policy.assign(doc.employee, doc.company, doc.leave_policy, entry.from_date, do.end))
	return False


def make_salary(doc, emp, entry, do):
	"""A copy of the running assignment (accounts, cost centers, other fields) with the new salary."""
	old = frappe.get_doc(now.ASSIGNMENT, do.copy_from) if do.copy_from else None
	if old and old.company == doc.company:
		new = frappe.copy_doc(old)
		new.docstatus = 0
		if old.salary_structure != doc.salary_structure:
			for field in ("employee_benefits", "max_benefits", "leave_encashment_amount_per_day"):
				if new.meta.has_field(field):
					new.set(field, [] if field == "employee_benefits" else 0)
	else:
		new = frappe.new_doc(now.ASSIGNMENT)
	new.update(
		{
			"employee": doc.employee,
			"company": doc.company,
			"salary_structure": doc.salary_structure,
			"from_date": entry.from_date,
			"base": doc.base,
			"variable": doc.variable,
			**do.amounts,
			"currency": doc.currency,
			"income_tax_slab": doc.income_tax_slab or (old and old.income_tax_slab),
			"tax_deducted_till_date": 0,
			"taxable_earnings_till_date": 0,
			"amended_from": None,
		}
	)
	created(entry, save(new, submit=True))
	return False


def make_shift(doc, emp, entry, do):
	ended = []
	for name in do.ends or []:
		old = frappe.get_doc(now.SHIFT, name)
		ended.append({"name": name, "end_date": str(old.end_date) if old.end_date else None, "status": old.status})
		old.end_date = add_days(doc.effective_from, -1)
		save(old)
	new = frappe.new_doc(now.SHIFT)
	new.update(
		{
			"employee": doc.employee,
			"company": doc.company,
			"shift_type": doc.shift_type,
			"shift_location": doc.shift_location,
			"start_date": doc.effective_from,
			"end_date": do.end_date,
			"status": "Active",
		}
	)
	created(entry, save(new, submit=True), ended=ended, end_date=str(getdate(add_days(doc.effective_from, -1))))
	return False


def make_holidays(doc, emp, entry, do):
	new = frappe.new_doc(now.HOLIDAYS)
	new.update(
		{
			"applicable_for": "Employee",
			"assigned_to": doc.employee,
			"holiday_list": doc.holiday_list,
			"from_date": entry.from_date,
		}
	)
	created(entry, save(new, submit=True))
	return False


DO = {
	"employee": set_employee,
	"category": add_category,
	"policy": give_leaves,
	"salary": make_salary,
	"shift": make_shift,
	"holidays": make_holidays,
}


def apply_waiting(name):
	"""The parts that waited for their date: compared again with the employee as of that day."""
	doc = frappe.get_doc(CONTRACT, name)
	waiting = {row.part: row for row in doc.changes if row.result == WAITING}
	plan = build(doc, parts=list(waiting))
	if plan.problems:
		frappe.throw("<br>".join(plan.problems))
	rows = {row.part: row for row in plan.rows}
	entries = []
	for part, entry in waiting.items():
		row = rows.get(part)
		entry.result = DONE
		if row and row.action:
			entry.old_text, entry.new_text = row.old, row.new
			entries.append((entry, row.do))
	run(doc, entries)
	for entry in waiting.values():
		entry.db_update()
	doc.db_set("waiting_from", None, update_modified=False)


# ---------------------------------------------------------------------------------------- undo


def undo(doc):
	done = [row for row in doc.changes if row.result == DONE]
	problems = [p for row in done if row.reference_doctype in IN_USE for p in IN_USE[row.reference_doctype](row.reference_name)]
	if problems:
		problems.append(_("To change the terms from another date, use Change Terms instead of cancelling."))
		frappe.throw("<br>".join(problems), title=_("The contract is already in use"))

	emp = frappe.get_doc("Employee", doc.employee)
	touched = False
	for row in reversed(doc.changes):
		if row.result == DONE:
			if row.reference_doctype == "Employee":
				back = undo_category(emp, row) if row.part == "leave" else undo_employee(emp, row)
				touched |= back
			elif row.reference_doctype == policy.ASSIGNMENT:
				back = undo_leaves(row)
			else:
				back = undo_document(row)
			row.result = UNDONE if back else LEFT
		elif row.result == WAITING:
			row.result = UNDONE
	doc.waiting_from = None
	if touched:
		save(emp)


def undo_employee(emp, row):
	data = json.loads(row.undo or "{}")
	back = False
	for field, new in (data.get("new") or {}).items():
		if (stored(emp, field) or None) == (complete(emp, field, new) or None):
			write(emp, field, complete(emp, field, data["old"][field]))
			back = True
	return back


def undo_category(emp, row):
	data = json.loads(row.undo or "{}")
	on = getdate(data["from_date"])
	for r in emp.get(now.CATEGORIES) or []:
		if r.from_date and getdate(r.from_date) == on and r.leave_category == data["category"]:
			if data.get("replaces"):
				r.leave_category, r.reason = data["replaces"], None
			else:
				emp.remove(r)
			return True
	return False


def undo_leaves(row):
	"""The balances go with the assignment, unless a leave was taken from them."""
	leave = policy.used(row.reference_name)
	if leave:
		frappe.msgprint(
			_("The other leaves from {0} stay as they are: {1} was taken from them.").format(
				day(row.from_date), get_link_to_form(policy.APPLICATION, leave)
			),
			alert=True,
			indicator="blue",
		)
	return not leave and policy.withdraw(row.reference_name)


def undo_document(row):
	if frappe.db.get_value(row.reference_doctype, row.reference_name, "docstatus") != 1:
		return False  # cancelled or deleted by hand before
	new = frappe.get_doc(row.reference_doctype, row.reference_name)
	new.flags.ignore_permissions = True
	new.cancel()
	data = json.loads(row.undo or "{}")
	for old in data.get("ended") or []:
		values = frappe.db.get_value(now.SHIFT, old["name"], ["docstatus", "end_date"], as_dict=True)
		if values and values.docstatus == 1 and str(values.end_date) == data["end_date"]:
			before = frappe.get_doc(now.SHIFT, old["name"])
			before.end_date, before.status = old["end_date"], old["status"]  # HRMS marks an ended one Inactive
			save(before)
	return True


def salary_in_use(name):
	row = frappe.db.get_value(now.ASSIGNMENT, name, ["employee", "from_date", "docstatus"], as_dict=True)
	if not row or row.docstatus != 1:
		return []
	later = frappe.db.get_value(
		now.ASSIGNMENT,
		{"employee": row.employee, "docstatus": 1, "from_date": (">", row.from_date)},
		"from_date",
		order_by="from_date",
	)
	slips = frappe.get_all(
		"Salary Slip",
		filters={"employee": row.employee, "docstatus": 1, "end_date": (">=", row.from_date)},
		fields=["name", "start_date"],
		order_by="end_date",
	)
	joined = getdate(frappe.db.get_value("Employee", row.employee, "date_of_joining"))
	for slip in slips:
		# HRMS pays the slip on the salary that ran on its first day, or on the date of joining
		on = max(getdate(slip.start_date), joined)
		if getdate(row.from_date) <= on and (not later or on < getdate(later)):
			used = slip
			break
	else:
		used = None
	return [_("Salary Slip {0} was paid on this salary.").format(get_link_to_form("Salary Slip", used.name))] if used else []


def shift_in_use(name):
	row = frappe.db.get_value(now.SHIFT, name, ["employee", "shift_type", "start_date", "end_date", "docstatus"], as_dict=True)
	if not row or row.docstatus != 1:
		return []
	end = row.end_date or "2199-12-31"
	base = {"employee": row.employee, "shift": row.shift_type}
	attendance = frappe.db.get_value(
		"Attendance", {**base, "docstatus": 1, "attendance_date": ("between", [row.start_date, end])}, ["name", "attendance_date"], as_dict=True
	)
	if attendance:
		return [
			_("Attendance {0} ({1}) is recorded on this shift.").format(
				get_link_to_form("Attendance", attendance.name), day(attendance.attendance_date)
			)
		]
	checkin = frappe.db.get_value("Employee Checkin", {**base, "time": ("between", [f"{row.start_date} 00:00:00", f"{end} 23:59:59"])}, "name")
	return [_("Employee Checkin {0} is recorded on this shift.").format(get_link_to_form("Employee Checkin", checkin))] if checkin else []


IN_USE = {now.ASSIGNMENT: salary_in_use, now.SHIFT: shift_in_use}
