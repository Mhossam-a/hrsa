"""The salary of a contract on the screen: the amounts HR types, by what the chosen Salary Structure
reads, and the earnings and deductions of a full month that come out of them. Nothing is saved."""

import re

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, fmt_money, get_first_day, get_last_day, getdate

from ksa_leave_tickets.contracts import current as now
from ksa_leave_tickets.insurance import AUTOMATIC
from ksa_leave_tickets.insurance import calc as gosi
from ksa_leave_tickets.ksa_end_of_service import calculation


def formulas_of(structure) -> str:
	rows = frappe.get_all(
		"Salary Detail",
		filters={"parent": structure, "parenttype": "Salary Structure"},
		fields=["condition", "formula", "amount_based_on_formula"],
	)
	return " ".join(f"{r.condition or ''} {(r.formula or '') if r.amount_based_on_formula else ''}" for r in rows)


def is_read(field, formulas) -> bool:
	return bool(re.search(rf"\b{re.escape(field)}\b", formulas))


def rows_for(structure, values) -> list[dict]:
	"""One row for each amount of the salary: the basic, and what the formulas of the structure read.
	An amount nothing reads stays while it is not zero, so it can be seen and corrected."""
	if not structure:
		return []
	formulas = formulas_of(structure)
	fields = [("variable", _("Variable"))] + [(df.fieldname, _(df.label)) for df in now.amount_fields()]
	shown = [("base", _("Basic Salary (Base)"))]
	shown += [(field, label) for field, label in fields if flt(values.get(field)) or is_read(field, formulas)]
	return [{"amount_field": field, "amount_name": label, "amount": flt(values.get(field))} for field, label in shown]


def not_read(structure, values) -> list[dict]:
	"""The amounts HR added to the assignment that this structure doesn't use."""
	formulas = formulas_of(structure)
	return [
		{"label": _(df.label), "field": df.fieldname}
		for df in now.amount_fields()
		if not flt(values.get(df.fieldname)) and not is_read(df.fieldname, formulas)
	]


def month_of(doc):
	"""The first whole month on this salary: a part of a month would not show the monthly pay."""
	on = getdate(doc.effective_from or doc.start_date)
	first = getdate(get_first_day(on))
	return first if first == on else getdate(add_days(get_last_day(on), 1))


def breakdown(doc):
	"""The earnings and deductions of a full month, as the salary slip calculates them."""
	structure = frappe.get_cached_doc("Salary Structure", doc.salary_structure)
	employee = frappe.get_cached_doc("Employee", doc.employee)
	old = now.assignment_on(doc.employee, getdate(doc.effective_from or doc.start_date))
	assignment = {"base": flt(doc.base), "variable": flt(doc.variable), **now.amounts_in(doc, old)}
	month = month_of(doc)
	money = lambda amount: fmt_money(amount, currency=structure.currency)  # noqa: E731
	out = {"earnings": [], "deductions": [], "not_read": not_read(structure.name, assignment), "error": ""}

	try:
		data = calculation.formula_data(structure, employee, assignment, doc.company, month)
		for field in assignment:  # HRMS reads a field with this name on the slip or the employee first
			for owner in ("Salary Slip", "Employee"):
				if frappe.get_meta(owner).has_field(field):
					data[field] = employee.get(field) if owner == "Employee" else None
		earnings = calculation.evaluate_rows(structure, "earnings", data)
		gross = sum(amount for row, amount in earnings if not row.do_not_include_in_total)
		data.gross_pay = data.base_gross_pay = gross
		deductions = calculation.evaluate_rows(structure, "deductions", data)
	except calculation.FormulaError as e:
		out["error"] = str(e)
		return out

	def line(row, amount):
		formula = row.formula if row.amount_based_on_formula else ""
		return {
			"name": _(row.salary_component), "amount": money(amount), "how": " ".join((formula or "").split()),
			"outside": cint(row.do_not_include_in_total),  # shown on the slip, and not in its total
		}

	out["earnings"] = [line(row, amount) for row, amount in earnings]
	taken = 0
	for row, amount in deductions:
		if row.variable_based_on_taxable_salary and not amount:
			out["deductions"].append({"name": _(row.salary_component), "amount": "", "how": "", "later": 1})
			continue
		out["deductions"].append(line(row, amount))
		taken += 0 if row.do_not_include_in_total else amount

	settings = gosi.get_settings()
	component = settings.gosi_component
	if settings.gosi_deduct == AUTOMATIC and component and component not in [r.salary_component for r in structure.deductions]:
		wanted = gosi.components(settings)
		wage = sum(amount for row, amount in earnings if row.salary_component in wanted)
		about = frappe._dict(employee.as_dict(), date_of_joining=None, relieving_date=None)  # a full month
		share = gosi.contribution(about, wage, month, settings)
		out["deductions"].append(
			{"name": _(component), "amount": money(share.employee_share), "gosi": 1, "problem": share.problem,
			"how": f"{flt(share.employee_rate):g}% × {money(share.wage)}" if share.employee_share else ""}
		)
		taken += share.employee_share
	out.update(gross=money(gross), deducted=money(taken), net=money(flt(gross) - flt(taken)), empty=cint(not gross))
	return out
