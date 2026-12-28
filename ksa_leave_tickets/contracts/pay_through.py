"""One click for an amount that is typed and never paid: the component that should pay it gets the formula
that reads it, on the component itself and in the salary structures with the same mistake. It does what
Sync Formula of HRMS does, after showing what changes for everybody who is paid by those structures."""

import frappe
from frappe import _
from frappe.utils import cint, flt, fmt_money, getdate, today

from ksa_leave_tickets.contracts import current as now
from ksa_leave_tickets.contracts.salary import figures, formula_of, is_read, lines_of, not_paid, paid_by

COMPONENT = "Salary Component"
STRUCTURE = "Salary Structure"


def is_allowed() -> bool:
	return bool(
		frappe.has_permission(COMPONENT, "write")
		and frappe.has_permission(STRUCTURE, "write")
		and frappe.has_permission(now.ASSIGNMENT, "read")
	)


@frappe.whitelist()
def review(doc: str | dict, field: str, component: str):
	"""What the click would change: the structures, and the net salary of whoever is on them."""
	doc = on_screen(doc)
	change = change_of(doc, field, component)
	people, hidden = people_on(doc, change)
	return {
		"component": _(component),
		"component_name": component,
		"now": money(change.own.amount, change.own.name),
		"formula": change.formula,
		"structures": [change.own, *change.same],
		"kept": change.kept,
		"people": [p for p in people if p.changes],
		# they stay as they are because nothing is typed for them
		"empty": [{"name": p.name, "structure": p.structure} for p in people if not p.changes and not p.amount and not p.this],
		"hidden": hidden,
	}


@frappe.whitelist(methods=["POST"])
def correct(doc: str | dict, field: str, component: str, structures: str | list | None = None):
	"""``structures``: the others the user left ticked. The structure of the contract always changes."""
	doc = on_screen(doc)
	change = change_of(doc, field, component)
	names = [change.own.name, *(s.name for s in change.same if s.name in (frappe.parse_json(structures) or []))]
	for name in names:
		frappe.has_permission(STRUCTURE, "write", name, throw=True)
	about = change.component
	if not about.amount_based_on_formula:
		about.update({"amount_based_on_formula": 1, "formula": change.formula})
		muted, frappe.flags.mute_messages = frappe.flags.mute_messages, True  # that it has no account yet
		try:
			about.save()
		finally:
			frappe.flags.mute_messages = muted
	about.update_salary_structures("formula", change.formula, names)
	for name in names:  # an older HRMS writes the formula alone, and leaves the old one in the cache
		row = {"parenttype": STRUCTURE, "parent": name, "parentfield": "earnings", "salary_component": about.name, "formula": change.formula}
		frappe.db.set_value("Salary Detail", row, "amount_based_on_formula", 1)
		frappe.clear_document_cache(STRUCTURE, name)
	return names


def on_screen(values):
	"""The contract or the job offer on the screen, as a contract."""
	from ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_employment_contract import ksa_employment_contract
	from ksa_leave_tickets.offers import OFFER, api, document

	if not is_allowed():
		raise frappe.PermissionError
	values = frappe.parse_json(values)
	is_offer = values.get("doctype") == OFFER
	doc = document.as_contract(api.on_screen(values)) if is_offer else ksa_employment_contract._for_print(values)
	if not doc.salary_structure:
		frappe.throw(_("Choose the salary structure first."))
	frappe.has_permission(STRUCTURE, "read", doc.salary_structure, throw=True)
	return doc


def change_of(doc, field, component):
	"""The formula, the structure of the contract, the others with the same mistake, and the ones that use
	the component and stay as they are."""
	old = now.assignment_on(doc.employee, getdate(doc.effective_from or doc.start_date)) if doc.employee else None
	typed = {"base": flt(doc.base), "variable": flt(doc.variable), **now.amounts_in(doc, old)}
	missing = [m for m in not_paid(doc.salary_structure, typed) if m["field"] == field]
	if not missing or component not in [c["name"] for c in missing[0]["waiting"]]:
		frappe.throw(_("This was corrected already. Reload the page to see the salary as it is now."))
	about = frappe.get_doc(COMPONENT, component)
	about.check_permission("write")
	# a formula that is on the component and not in the structure yet, such as a share of the basic, is the one meant
	ready = formula_of(about)
	formula = ready if is_read(field, ready) else field

	out = frappe._dict(field=field, label=missing[0]["label"], component=about, formula=formula, same=[], kept=[])
	for structure in structures_with(component, doc.salary_structure):
		lines = lines_of(structure.name)
		row, *again = [r for r in lines if r.salary_component == component and r.parentfield == "earnings"]
		line = frappe._dict(name=structure.name, company=structure.company, amount=flt(row.amount))
		if structure.name == doc.salary_structure:
			if again:  # HRMS writes on the first one, which may be right
				frappe.throw(_("{0} is more than once in {1}, each with its condition. Open the structure and correct the right one.").format(_(component), structure.name))
			out.own = line
		elif again:
			out.kept.append({"name": line.name, "why": _("it is there more than once")})
		elif formula_of(row):
			if not is_read(field, formula_of(row)):
				out.kept.append({"name": line.name, "why": _("its formula is {0}").format(formula_of(row))})
		elif line.amount:
			out.kept.append({"name": line.name, "why": _("a fixed amount of {0}").format(money(line.amount, line.name))})
		elif paid_another_way(field, line.name, lines):
			out.kept.append({"name": line.name, "why": _("another component pays it")})
		else:
			line.ticked = cint(structure.company == doc.company)
			out.same.append(line)
	return out


def structures_with(component, own) -> list:
	used = frappe.get_all(
		"Salary Detail", filters={"parenttype": STRUCTURE, "parentfield": "earnings", "salary_component": component}, pluck="parent", distinct=True
	)
	rows = frappe.get_list(
		STRUCTURE,
		filters={"name": ("in", used or [""]), "docstatus": ("<", 2)},
		fields=["name", "company", "is_active"],
		order_by="company, name",
		limit_page_length=0,
	)
	return [r for r in rows if r.is_active == "Yes" or r.name == own]


def paid_another_way(field, structure, lines) -> bool:
	"""True when a formula reads it, or when it is what somebody's fixed amounts already pay: with the
	formula as well, they would be paid twice."""
	if paid_by(field, 0, lines):
		return True
	held = frappe.get_all(now.ASSIGNMENT, filters={"salary_structure": structure, "docstatus": 1}, pluck=field, distinct=True)
	return any(flt(amount) and paid_by(field, flt(amount), lines) for amount in held)


# --------------------------------------------------------------------------------- whose pay changes


def people_on(doc, change):
	"""(everybody paid by the structures, today or from a date ahead, with the net salary before and after;
	how many more there are that the user may not see). The contract on the screen is the first."""
	names = [change.own.name, *(s.name for s in change.same)]
	before = {name: frappe.get_doc(STRUCTURE, name) for name in names}
	after = {name: with_formula(before[name], change) for name in names}
	out = [person(doc, change, before, after, this=1)] if not cint(doc.get("docstatus")) else []
	assigned = assignments(names)
	visible = set(
		frappe.get_list(now.ASSIGNMENT, filters={"name": ("in", [a.name for a in assigned] or [""])}, pluck="name", limit_page_length=0)
	)
	for a in assigned:
		if a.name in visible and not (out and a.employee == doc.employee):
			out.append(person(as_contract(a), change, before, after))
	first, others = [p for p in out if p.this], [p for p in out if not p.this]
	return first + sorted(others, key=lambda p: (-abs(p.changes), p.name)), len(assigned) - len(visible)


def with_formula(structure, change):
	doc = frappe.copy_doc(structure)
	doc.name = structure.name
	row = next(r for r in doc.earnings if r.salary_component == change.component.name)
	row.update({"amount_based_on_formula": 1, "formula": change.formula})
	return doc


def assignments(structures) -> list:
	"""The salary each employee has today, or the next one of somebody who has none yet."""
	who = frappe.get_all(now.ASSIGNMENT, filters={"salary_structure": ("in", structures), "docstatus": 1}, pluck="employee", distinct=True)
	who = frappe.get_all("Employee", filters={"name": ("in", who or [""]), "status": ("!=", "Left")}, pluck="name")
	rows = frappe.get_all(
		now.ASSIGNMENT,
		filters={"employee": ("in", who or [""]), "docstatus": 1},
		fields=["name", "employee", "employee_name", "company", "salary_structure", "from_date", "base", "variable"]
		+ [df.fieldname for df in now.amount_fields()],
		order_by="from_date desc, creation desc",
	)
	found = {}
	for r in rows:
		started = getdate(r.from_date) <= getdate(today())
		if r.employee not in found or not found[r.employee][0]:
			found[r.employee] = (started, r)
	return [r for _started, r in found.values() if r.salary_structure in structures]


def as_contract(a):
	on = max(getdate(a.from_date), getdate(today()))
	return frappe._dict(
		employee=a.employee, employee_name=a.employee_name, company=a.company, start_date=on, salary_structure=a.salary_structure,
		base=a.base, variable=a.variable,
		salary_amounts=[frappe._dict(amount_field=df.fieldname, amount=a.get(df.fieldname)) for df in now.amount_fields()],
	)


def person(doc, change, before, after, this=0):
	name = doc.salary_structure
	old, new = figures(doc, before[name]), figures(doc, after[name])
	net = lambda x: None if x.error else flt(flt(x.gross) - flt(x.deducted), 2)  # noqa: E731
	was, will = net(old), net(new)
	return frappe._dict(
		this=this,
		name=doc.get("employee_name") or (doc.person.employee_name if doc.get("person") else doc.employee),
		structure=name,
		amount=flt(old.assignment.get(change.field)),
		typed=money(old.assignment.get(change.field), name),
		before="—" if was is None else money(was, name),
		after="—" if will is None else money(will, name),
		changes=flt(flt(will) - flt(was), 2) or cint(was is None or will is None),
		less=cint(flt(will) < flt(was)),
	)


def money(amount, structure):
	return fmt_money(flt(amount), currency=frappe.get_cached_value(STRUCTURE, structure, "currency"))
