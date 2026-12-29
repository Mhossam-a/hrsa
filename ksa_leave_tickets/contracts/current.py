"""What an employee has on a date, read from the HRMS records and the Employee."""

import frappe
from frappe.utils import cint, flt, getdate

from ksa_leave_tickets.contracts import ALONE, CONTRACT, FAMILY

ASSIGNMENT = "Salary Structure Assignment"
SHIFT = "Shift Assignment"
HOLIDAYS = "Holiday List Assignment"  # HRMS v16; on v15 the list is a field of the Employee
CATEGORIES = "ksa_leave_categories"
# a new one goes to the end: contracts that were submitted before it keep shorter rows (see apply.complete)
FAMILY_FIELDS = ("dependent_name", "relation", "date_of_birth", "id_number", "ticket_eligible", "iqama_expiry", "passport_number", "passport_expiry")
FAMILY_DATES = ("date_of_birth", "iqama_expiry", "passport_expiry")


AMOUNTS = ("Currency", "Float", "Int", "Percent")


def amount_fields():
	"""The amounts HR added to the Salary Structure Assignment (housing, transport, ...). HRMS gives
	them to the formulas of the salary structure by their field names."""
	return [
		df
		for df in frappe.get_meta(ASSIGNMENT).fields
		if df.get("is_custom_field")
		and df.fieldtype in AMOUNTS
		and not (df.hidden or df.read_only)
		and not (df.fetch_from and not df.fetch_if_empty)  # filled by the system on every save
	]


def amounts_in(doc, salary):
	"""{field: amount} of a contract. An amount the contract doesn't list yet stays as it is."""
	typed = {r.amount_field: flt(r.amount) for r in doc.get("salary_amounts") or []}
	return {df.fieldname: typed.get(df.fieldname, flt((salary or {}).get(df.fieldname))) for df in amount_fields()}


def assignment_on(employee, on):
	rows = frappe.get_all(
		ASSIGNMENT,
		filters={"employee": employee, "docstatus": 1, "from_date": ("<=", on)},
		fields=["name", "salary_structure", "base", "variable", "from_date", "income_tax_slab", "currency"]
		+ [df.fieldname for df in amount_fields()],
		order_by="from_date desc, creation desc",
		limit=1,
	)
	return rows[0] if rows else None


def shifts_from(employee, on):
	"""Active shift assignments that still run on ``on`` or start after it."""
	rows = frappe.get_all(
		SHIFT,
		filters={"employee": employee, "docstatus": 1, "status": "Active"},
		fields=["name", "shift_type", "shift_location", "start_date", "end_date"],
		order_by="start_date",
	)
	return [r for r in rows if not r.end_date or getdate(r.end_date) >= getdate(on)]


def has_holiday_assignments():
	return bool(frappe.db.exists("DocType", HOLIDAYS))


def holiday_list_on(assigned_to, on, field=("Employee", "holiday_list")):
	"""(list, from date, document) of an employee or a company, not looking further than that one."""
	if not has_holiday_assignments():
		return frappe.db.get_value(field[0], assigned_to, field[1]), None, None
	rows = frappe.get_all(
		HOLIDAYS,
		filters={"assigned_to": assigned_to, "docstatus": 1, "from_date": ("<=", on)},
		fields=["name", "holiday_list", "from_date"],
		order_by="from_date desc",
		limit=1,
	)
	return (rows[0].holiday_list, getdate(rows[0].from_date), rows[0].name) if rows else (None, None, None)


def company_holiday_list_on(company, on):
	return holiday_list_on(company, on, ("Company", "default_holiday_list"))[0]


def category_on(rows, on):
	"""The row of the employee's Annual Leave Category table that counts on ``on``."""
	active = [r for r in rows if r.from_date and getdate(r.from_date) <= getdate(on)]
	return max(active, key=lambda r: getdate(r.from_date)) if active else None


def family_rows(rows):
	return [
		frappe._dict({f: (r.get(f) or None) for f in FAMILY_FIELDS} | {"ticket_eligible": cint(r.get("ticket_eligible"))})
		for r in rows or []
	]


def tickets_for(policy, family):
	"""Who the employee's tickets are for today; empty when the employee has no ticket policy."""
	if not policy:
		return ""
	covers = frappe.db.get_value("KSA Ticket Policy", policy, ["covers_spouse", "covers_children"])
	return FAMILY if covers and any(covers) and any(r.ticket_eligible for r in family) else ALONE


def terms_on(employee, on):
	"""The contract fields filled with what the employee has on ``on``. A new employee gets the
	salary of the Employee Grade."""
	from ksa_leave_tickets.contracts.salary import rows_for
	from ksa_leave_tickets.leaves import policy

	emp = frappe.get_doc("Employee", employee)
	salary = assignment_on(employee, on)
	if not salary and emp.get("grade"):
		grade = frappe.db.get_value(
			"Employee Grade", emp.grade, ["default_salary_structure", "default_base_pay"], as_dict=True
		)
		if grade and grade.default_salary_structure:
			salary = frappe._dict(salary_structure=grade.default_salary_structure, base=grade.default_base_pay)
	salary = salary or frappe._dict()
	category = category_on(emp.get(CATEGORIES) or [], on)
	family = family_rows(emp.get("ksa_dependents"))
	running = [s for s in shifts_from(employee, on) if getdate(s.start_date) <= getdate(on)]
	shift = running[0] if len(running) == 1 else frappe._dict()
	if not running:
		shift = frappe._dict(shift_type=emp.get("default_shift"))
	return {
		"nationality_group": emp.get("ksa_nationality_group"),
		"id_number": emp.get("ksa_id_number"),
		"iqama_expiry": emp.get("ksa_iqama_expiry"),
		"salary_structure": salary.salary_structure,
		"base": flt(salary.base),
		"variable": flt(salary.variable),
		"salary_amounts": rows_for(salary.salary_structure, salary),
		"income_tax_slab": salary.income_tax_slab,
		"leave_category": category.leave_category if category else None,
		"leave_policy": policy.prefill(employee, on),
		"tickets_for": tickets_for(emp.get("ksa_ticket_policy"), family),
		"ticket_policy": emp.get("ksa_ticket_policy"),
		"ticket_destination": emp.get("ksa_ticket_destination"),
		"family": family,
		"shift_type": shift.shift_type,
		"shift_location": shift.shift_location,
		"holiday_list": holiday_list_on(employee, on)[0],
	}


def next_contract(name):
	"""The submitted contract that renews or changes ``name``."""
	return frappe.db.get_value(
		CONTRACT, {"previous_contract": name, "docstatus": 1}, ["name", "effective_from", "contract_action"], as_dict=True
	)


def latest_contract(employee, exclude=None):
	"""The employee's last submitted contract (nothing renews or changes it)."""
	rows = frappe.get_all(
		CONTRACT,
		filters={"employee": employee, "docstatus": 1, "name": ("!=", exclude or "")},
		fields=["*"],
		order_by="start_date desc, effective_from desc, creation desc",
	)
	replaced = {r.previous_contract for r in rows if r.previous_contract}
	return next((r for r in rows if r.name not in replaced), None)
