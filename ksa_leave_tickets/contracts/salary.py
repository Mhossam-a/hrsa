"""The salary of a contract on the screen: the amounts HR types, by what the chosen Salary Structure
reads, the component that pays each of them, and the earnings and deductions of a full month that come
out of them. Nothing is saved."""

import re

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, fmt_money, get_first_day, get_last_day, getdate

from ksa_leave_tickets.contracts import current as now
from ksa_leave_tickets.insurance import AUTOMATIC, BASIC_WORDS
from ksa_leave_tickets.insurance import calc as gosi
from ksa_leave_tickets.insurance.employee import group_from_id
from ksa_leave_tickets.ksa_end_of_service import calculation

NOT_PAID = "Not Paid"


def lines_of(structure) -> list:
	return frappe.get_all(
		"Salary Detail",
		filters={"parent": structure, "parenttype": "Salary Structure"},
		fields=[
			"parentfield", "salary_component", "abbr", "condition", "formula", "amount_based_on_formula", "amount",
			"statistical_component", "do_not_include_in_total",
		],
		order_by="parentfield desc, idx",  # the earnings first, as the salary slip calculates them
	)


def formula_of(row) -> str:
	return (row.formula or "") if row.amount_based_on_formula else ""


def text_of(lines) -> str:
	return " ".join(f"{r.condition or ''} {formula_of(r)}" for r in lines)


def is_read(field, formulas) -> bool:
	return bool(re.search(rf"\b{re.escape(field)}\b", formulas))


def rows_for(structure, values) -> list[dict]:
	"""One row for each amount of the salary: the basic, and what the formulas of the structure read.
	An amount nothing reads stays while it is not zero, so it can be seen and corrected."""
	if not structure:
		return []
	lines = lines_of(structure)
	formulas = text_of(lines)
	fields = [("variable", _("Variable"))] + [(df.fieldname, _(df.label)) for df in now.amount_fields()]
	shown = [("base", _("Basic Salary (Base)"))]
	shown += [(field, label) for field, label in fields if flt(values.get(field)) or is_read(field, formulas)]
	out = []
	for field, label in shown:
		amount = flt(values.get(field))
		names = ", ".join(_(name) for name in paid_by(field, amount, lines))
		out.append({"amount_field": field, "amount_name": label, "amount": amount, "paid_as": names or (NOT_PAID if amount else "")})
	return out


def paid_by(field, amount, lines) -> list[str]:
	"""The components an amount ends up in on the salary slip. One that is only calculated (statistical,
	or outside the total) counts for the component that reads it, and the basic salary has to reach an
	earning: a deduction worked out from it doesn't pay it."""
	through, paid, shown = {}, [], []
	for r in lines:
		reads = formula_of(r)
		reads += "".join(f" {more}" for abbr, more in through.items() if is_read(abbr, reads))
		if only_calculated(r):
			through[r.abbr or r.salary_component] = reads
		if is_read(field, reads) and r.parentfield == "earnings" and not only_calculated(r):
			paid.append(r)
		elif is_read(field, f"{reads} {r.condition or ''}") and not r.statistical_component:
			shown.append(r)
	if field == "base":
		shown = []
		fixed = fixed_earnings(lines)
		basic = [r for r in fixed if is_basic(r)]
		exact = [r for r in paid if formula_of(r).strip() == field]
		if exact:
			paid = exact
		elif basic or not paid:
			# a structure of fixed amounts can hold the same salary. A basic that is fixed at another
			# amount doesn't, even when the housing is a part of the base
			paid = [r for r in basic or fixed if amount and flt(r.amount) == amount]
			if not paid and sum(flt(r.amount) for r in fixed) == amount:
				paid = [r for r in fixed if flt(r.amount)]
	return list(dict.fromkeys(r.salary_component for r in paid or shown))


def only_calculated(row) -> bool:
	return bool(row.statistical_component or row.do_not_include_in_total)


def fixed_earnings(lines) -> list:
	return [r for r in lines if r.parentfield == "earnings" and not (formula_of(r) or only_calculated(r))]


def is_basic(row) -> bool:
	return any(word in row.salary_component.casefold() for word in BASIC_WORDS)


def waiting_for(field, lines) -> list:
	"""The earnings that would pay an amount if they had its formula: the fixed basic for the basic
	salary, and for the others what is fixed at 0."""
	fixed = fixed_earnings(lines)
	basic = [r for r in fixed if is_basic(r)]
	if field == "base" and basic:
		return basic
	return [r for r in fixed if not flt(r.amount) and r not in basic]


def not_paid(structure, values, used=None) -> list[dict]:
	"""What is typed and never reaches the salary slip, with what to correct: the components that wait
	for a formula, or the condition the employee doesn't meet. ``used``: the components the employee gets."""
	lines = lines_of(structure)
	named = lambda r: {"name": r.salary_component, "label": _(r.salary_component), "condition": r.condition}  # noqa: E731
	out = []
	for row in rows_for(structure, values):
		names = paid_by(row["amount_field"], row["amount"], lines)
		if not row["amount"] or (names and (used is None or used & set(names))):
			continue
		out.append(
			{
				"field": row["amount_field"],
				"label": row["amount_name"],
				"amount": row["amount"],
				"conditions": [named(r) for r in lines if r.salary_component in names],
				"waiting": [] if names else [named(r) for r in waiting_for(row["amount_field"], lines)],
			}
		)
	return out


def not_read(structure, values) -> list[dict]:
	"""The amounts HR added to the assignment that this structure doesn't use."""
	formulas = text_of(lines_of(structure))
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


def figures(doc, structure=None):
	"""The earnings and deductions of a full month, as the salary slip calculates them. ``doc`` is a
	contract, or a dict with the same fields. ``doc.person``: an Employee that is not hired yet.
	``structure``: the salary structure with other formulas than the saved ones."""
	if not structure:
		# an older HRMS leaves the old formulas in the cache after Update Salary Structures
		frappe.clear_document_cache("Salary Structure", doc.salary_structure)
		structure = frappe.get_cached_doc("Salary Structure", doc.salary_structure)
	employee = doc.get("person") or frappe.get_cached_doc("Employee", doc.employee)
	old = now.assignment_on(doc.employee, getdate(doc.effective_from or doc.start_date)) if doc.employee else None
	assignment = {"base": flt(doc.base), "variable": flt(doc.variable), **now.amounts_in(doc, old)}
	month = month_of(doc)
	out = frappe._dict(structure=structure, assignment=assignment, earnings=[], deductions=[], error="", gross=0, deducted=0)

	try:
		data = calculation.formula_data(structure, employee, assignment, doc.company, month)
		for field in assignment:  # HRMS reads a field with this name on the slip or the employee first
			for owner in ("Salary Slip", "Employee"):
				if frappe.get_meta(owner).has_field(field):
					data[field] = employee.get(field) if owner == "Employee" else None
		earnings = calculation.evaluate_rows(structure, "earnings", data)
		out.gross = sum(amount for row, amount in earnings if not row.do_not_include_in_total)
		data.gross_pay = data.base_gross_pay = out.gross
		deductions = calculation.evaluate_rows(structure, "deductions", data)
	except calculation.FormulaError as e:
		out.error = str(e)
		return out

	def line(row, amount):
		formula = row.formula if row.amount_based_on_formula else ""
		return frappe._dict(
			component=row.salary_component, amount=flt(amount), how=" ".join((formula or "").split()),
			outside=cint(row.do_not_include_in_total),  # shown on the slip, and not in its total
			later=cint(row.variable_based_on_taxable_salary and not amount),  # the tax: worked out in the slip
		)

	out.earnings = [line(row, amount) for row, amount in earnings]
	out.deductions = [line(row, amount) for row, amount in deductions]
	out.deducted = sum(x.amount for x in out.deductions if not (x.outside or x.later))

	settings = gosi.get_settings()
	component = settings.gosi_component
	wanted = gosi.components(settings)
	about = frappe._dict(employee.as_dict(), date_of_joining=None, relieving_date=None)  # a full month
	about.ksa_nationality_group = about.ksa_nationality_group or group_from_id(doc.id_number)
	out.gosi = gosi.contribution(about, sum(x.amount for x in out.earnings if x.component in wanted), month, settings)
	if settings.gosi_deduct == AUTOMATIC and component and component not in [r.salary_component for r in structure.deductions]:
		out.deductions.append(frappe._dict(component=component, amount=out.gosi.employee_share, gosi=1))
		out.deducted += out.gosi.employee_share
	return out


def breakdown(doc):
	"""The same for the contract's screen, with what is typed and never paid."""
	from ksa_leave_tickets.contracts.pay_through import is_allowed

	x = figures(doc)
	structure, assignment = x.structure, x.assignment
	money = lambda amount: fmt_money(amount, currency=structure.currency)  # noqa: E731
	missing = lambda used=None: [{**m, "amount": money(m["amount"])} for m in not_paid(structure.name, assignment, used)]  # noqa: E731
	out = {
		"earnings": [], "deductions": [], "not_read": not_read(structure.name, assignment), "error": x.error,
		"can_correct": cint(is_allowed()),
		"not_paid": missing(None if x.error else {r.component for r in x.earnings + x.deductions if not r.gosi}),
	}
	if x.error:
		return out

	def line(r):
		if r.later:
			return {"name": _(r.component), "amount": "", "how": "", "later": 1}
		if r.gosi:
			how = f"{flt(x.gosi.employee_rate):g}% × {money(x.gosi.wage)}" if x.gosi.employee_share else ""
			return {"name": _(r.component), "amount": money(r.amount), "gosi": 1, "problem": x.gosi.problem, "how": how}
		return {"name": _(r.component), "amount": money(r.amount), "how": r.how, "outside": r.outside}

	out["earnings"] = [line(r) for r in x.earnings]
	out["deductions"] = [line(r) for r in x.deductions]
	out.update(
		gross=money(x.gross), deducted=money(x.deducted), net=money(flt(x.gross) - flt(x.deducted)), empty=cint(not x.gross)
	)
	return out
