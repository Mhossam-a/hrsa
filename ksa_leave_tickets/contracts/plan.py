"""What a contract would change, compared with what the employee has now.

``build`` never writes. Each row says what is there now, what the contract says, from which date and
what happens; ``problems`` stop the submission, ``notes`` only inform. A part left empty in the
contract is not touched."""

import frappe
from frappe import _
from frappe.utils import add_days, add_years, cint, date_diff, flt, fmt_money, get_first_day, getdate, today

from ksa_leave_tickets import ksa_law
from ksa_leave_tickets.accrual import calc
from ksa_leave_tickets.accrual.engine import get_settings, to_entitlement
from ksa_leave_tickets.contracts import (
	CHANGE,
	FAMILY,
	FIXED,
	NEW,
	NO_TICKETS,
	OPEN,
	RENEWAL,
)
from ksa_leave_tickets.contracts import current as now
from ksa_leave_tickets.contracts.salary import NOT_PAID, rows_for
from ksa_leave_tickets.insurance import NON_SAUDI
from ksa_leave_tickets.insurance.employee import group_from_id, number_notes
from ksa_leave_tickets.leaves import LEAVES, gender_of, policy
from ksa_leave_tickets.leaves.rules import wrong_gender
from ksa_leave_tickets.leaves.setup import bold, problem_with_policy
from ksa_leave_tickets.leaves.sick import comma_list, number
from ksa_leave_tickets.offers.document import differences
from ksa_leave_tickets.residency import EXPIRED, IQAMA, SOON
from ksa_leave_tickets.residency.documents import followed, state_of
from ksa_leave_tickets.tickets.entitlements import covered, fare_for, summarize


def build(doc, parts=None):
	"""``parts`` limits it to those keys of PARTS (the daily job, on a contract already submitted)."""
	plan = frappe._dict(rows=[], problems=[], notes=[])
	if not doc.employee or not doc.effective_from:
		return plan
	emp = frappe.get_doc("Employee", doc.employee)
	if parts is None:
		check_contract(doc, emp, plan)
		law_notes(doc, plan)
		if doc.get("job_offer") and (changed := differences(doc)):
			plan.notes.append(_("Not as in the accepted offer {0}: {1}.").format(doc.job_offer, comma_list(changed)))
	for name, part in PARTS.items():
		if parts is None or name in parts:
			part(doc, emp, plan)
	return plan


def day(value):
	return frappe.format(getdate(value), "Date") if value else ""


def add(plan, part, item, old, new, from_date=None, action=None, note=None, **do):
	"""One line of the plan. ``action`` None means nothing changes."""
	plan.rows.append(
		frappe._dict(
			part=part,
			item=item,
			old=str(old or ""),
			new=str(new or ""),
			from_date=getdate(from_date) if from_date else None,
			action=str(action or ""),
			do=do or None,
		)
	)
	if note:
		plan.notes.append(str(note))


# ----------------------------------------------------------------------------------- the contract


def check_contract(doc, emp, plan):
	start, on = getdate(doc.start_date) if doc.start_date else None, getdate(doc.effective_from)
	if emp.status == "Left":
		plan.problems.append(_("Employee {0} has left.").format(emp.employee_name))
	if emp.relieving_date and on > getdate(emp.relieving_date):
		plan.problems.append(
			_("Apply From is after the relieving date of the employee ({0}).").format(day(emp.relieving_date))
		)
	if start and emp.date_of_joining and start < getdate(emp.date_of_joining):
		plan.problems.append(
			_("The contract starts before the date of joining ({0}).").format(day(emp.date_of_joining))
		)
	last = now.latest_contract(doc.employee, exclude=doc.name)
	if not start:
		return
	if last and doc.contract_action == NEW and (not last.end_date or start <= getdate(last.end_date)):
		plan.problems.append(
			_("{0} already has contract {1}, {2}. Open it and use Renew or Change Terms.").format(
				emp.employee_name,
				last.name,
				_("until {0}").format(day(last.end_date)) if last.end_date else _("open-ended"),
			)
		)
	if doc.contract_action == NEW:
		return
	if not last:
		plan.problems.append(_("There is no earlier contract to renew or change. Choose New Contract."))
	elif doc.previous_contract != last.name:
		plan.problems.append(_("The last contract of this employee is {0}. Renew or change that one.").format(last.name))
	elif doc.contract_action == RENEWAL and not last.end_date:
		plan.problems.append(_("Contract {0} is open-ended, so it needs no renewal. Use Change Terms.").format(last.name))
	elif doc.contract_action == RENEWAL and start <= getdate(last.end_date):
		plan.problems.append(
			_("The renewal must start after contract {0} ends ({1}).").format(last.name, day(last.end_date))
		)
	elif doc.contract_action == CHANGE and on <= getdate(last.effective_from):
		plan.problems.append(
			_("The terms of contract {0} apply from {1}. The change must start after that date.").format(
				last.name, day(last.effective_from)
			)
		)


def employee_label(emp, field):
	return _(emp.meta.get_label(field), context="Employee")


def dates(doc, emp, plan):
	"""The dates kept on the Employee. They describe the contract, so they are written at once."""
	end = getdate(doc.end_date) if doc.contract_type == FIXED and doc.end_date else None
	old = getdate(emp.contract_end_date) if emp.contract_end_date else None
	show = lambda d: day(d) or _("Open-Ended")  # noqa: E731
	add(
		plan,
		"dates",
		employee_label(emp, "contract_end_date"),
		day(old),
		show(end) + (" · " + _("renews by itself") if end and cint(doc.get("renews")) else ""),
		action=_("Updates the employee") if end != old else None,
		kind="employee",
		values={"contract_end_date": str(end) if end else None},
	)
	if cint(doc.notice_days):
		add(
			plan,
			"dates",
			employee_label(emp, "notice_number_of_days"),
			cint(emp.notice_number_of_days) or "",
			cint(doc.notice_days),
			action=_("Updates the employee") if cint(doc.notice_days) != cint(emp.notice_number_of_days) else None,
			kind="employee",
			values={"notice_number_of_days": cint(doc.notice_days)},
		)
	if cint(doc.probation_days) and doc.start_date:
		confirmed = getdate(add_days(doc.start_date, cint(doc.probation_days)))
		old = getdate(emp.final_confirmation_date) if emp.final_confirmation_date else None
		add(
			plan,
			"dates",
			employee_label(emp, "final_confirmation_date"),
			day(old),
			day(confirmed),
			action=_("Updates the employee") if confirmed != old else None,
			kind="employee",
			values={"final_confirmation_date": str(confirmed)},
		)


# --------------------------------------------------------------------------------- ID and Iqama


def identity(doc, emp, plan):
	"""Kept on the Employee with the other documents, so they are written at once too."""
	number = (doc.id_number or "").strip()
	if number:
		old = emp.get("ksa_id_number") or ""
		add(
			plan,
			"identity",
			employee_label(emp, "ksa_id_number"),
			old,
			number,
			action=_("Updates the employee") if number != old else None,
			kind="employee",
			values={"ksa_id_number": number},
		)
		if number != old:
			plan.notes += number_notes(number, emp.get("ksa_nationality_group"), emp.name)
	if not doc.iqama_expiry:
		return
	end = getdate(doc.iqama_expiry)
	old = getdate(emp.ksa_iqama_expiry) if emp.get("ksa_iqama_expiry") else None
	renewed = bool(old and old > end)  # after this draft was filled in
	add(
		plan,
		"identity",
		employee_label(emp, "ksa_iqama_expiry"),
		day(old),
		day(end),
		action=None if renewed or old == end else _("Updates the employee"),
		note=_("The employee already has a later Iqama expiry ({0}), so that one stays.").format(day(old)) if renewed else None,
		kind="employee",
		values={"ksa_iqama_expiry": str(end)},
	)
	days = followed().get(IQAMA)
	if days and not renewed:
		state = state_of(end, days)
		if state == EXPIRED:
			plan.notes.append(_("The Iqama ended on {0}.").format(day(end)))
		elif state == SOON:
			plan.notes.append(_("The Iqama ends on {0} ({1} days left). Renew it.").format(day(end), date_diff(end, today())))


# ----------------------------------------------------------------------------------------- salary


def salary_text(structure, base, variable, currency, amounts=None):
	if not structure:
		return ""
	parts = [structure]
	if flt(base):
		parts.append(fmt_money(base, currency=currency))
	if flt(variable):
		parts.append(_("Variable") + " " + fmt_money(variable, currency=currency))
	for df in now.amount_fields():
		amount = flt((amounts or {}).get(df.fieldname))
		if amount:
			parts.append(f"{_(df.label)} " + (fmt_money(amount, currency=currency) if df.fieldtype == "Currency" else f"{amount:g}"))
	return " · ".join(parts)


def needs_tax_slab(structure):
	from hrms.payroll.doctype.salary_structure_assignment.salary_structure_assignment import get_tax_component

	return bool(structure and get_tax_component(structure))


def first_paid_day(emp, on):
	"""HRMS pays a month on the salary that already runs on its first day, or on the date of joining."""
	first = getdate(get_first_day(on))
	return max(first, getdate(emp.date_of_joining)) if emp.date_of_joining else first


def amount_notes(structure, amounts, plan):
	"""An amount reaches the salary slip only through a formula, so say it when none reads it."""
	for row in rows_for(structure, amounts):
		if row["paid_as"] == NOT_PAID:
			plan.notes.append(
				_("{0} is not paid yet: no component of {1} pays it. Write {2} in the formula of its component.").format(
					row["amount_name"], structure, row["amount_field"]
				)
			)
	for df in now.amount_fields():
		if not amounts[df.fieldname]:
			continue
		for doctype in ("Employee", "Salary Slip"):
			if frappe.get_meta(doctype).has_field(df.fieldname):
				plan.notes.append(
					_("{0} also has a field named {1}, and HRMS reads that one in the salary slip instead of this amount.").format(
						_(doctype), df.fieldname
					)
				)


def salary(doc, emp, plan):
	if not doc.salary_structure:
		return
	on = getdate(doc.effective_from)
	structure = frappe.db.get_value(
		"Salary Structure", doc.salary_structure, ["company", "docstatus", "is_active", "currency"], as_dict=True
	)
	old = now.assignment_on(doc.employee, on) or frappe._dict()
	paid_from = first_paid_day(emp, on)
	start = on if old else min(on, paid_from)
	amounts = now.amounts_in(doc, old)
	same = (
		old.salary_structure == doc.salary_structure
		and flt(old.base, 2) == flt(doc.base, 2)
		and flt(old.variable, 2) == flt(doc.variable, 2)
		and all(flt(old.get(field), 4) == flt(amount, 4) for field, amount in amounts.items())
	)
	add(
		plan,
		"salary",
		_("Salary"),
		salary_text(old.salary_structure, old.base, old.variable, old.currency, old),
		salary_text(doc.salary_structure, doc.base, doc.variable, structure.currency, amounts),
		start,
		action=None if same else _("New Salary Structure Assignment"),
		kind="salary",
		copy_from=old.name,
		amounts=amounts,
	)
	if same:
		return
	if structure.docstatus != 1 or structure.is_active != "Yes":
		plan.problems.append(_("Salary Structure {0} is not submitted or not active.").format(doc.salary_structure))
	if structure.company != emp.company:
		plan.problems.append(
			_("Salary Structure {0} belongs to {1}, and the employee to {2}.").format(
				doc.salary_structure, structure.company, emp.company
			)
		)
	if needs_tax_slab(doc.salary_structure) and not (doc.income_tax_slab or old.income_tax_slab):
		plan.problems.append(_("Choose the Income Tax Slab: the salary structure has a tax component."))
	if old and getdate(old.from_date) == on:
		plan.problems.append(
			_(
				"Salary Structure Assignment {0} already starts on {1} with another salary. Cancel it, or choose another Apply From."
			).format(old.name, day(on))
		)
	if not flt(doc.base):
		plan.notes.append(_("The basic salary is 0. This is right only if the structure has fixed amounts."))
	amount_notes(doc.salary_structure, {"base": doc.base, "variable": doc.variable, **amounts}, plan)
	later = frappe.db.get_value(
		now.ASSIGNMENT,
		{"employee": doc.employee, "docstatus": 1, "from_date": (">", on)},
		["name", "from_date"],
		as_dict=True,
		order_by="from_date",
	)
	if later:
		plan.notes.append(
			_("Salary Structure Assignment {0} starts on {1} and takes over from then.").format(
				later.name, day(later.from_date)
			)
		)
	slip = frappe.db.get_value(
		"Salary Slip", {"employee": doc.employee, "docstatus": 1, "end_date": (">=", on)}, ["name", "end_date"], as_dict=True
	)
	if slip:
		plan.notes.append(
			_("Salary Slip {0} (to {1}) is already submitted, so it keeps the old salary.").format(slip.name, day(slip.end_date))
		)
	elif not old and start < on:
		plan.notes.append(
			_("The employee has no salary in the system yet, so it starts on {0}: HRMS can't pay a month that began without one.").format(
				day(start)
			)
		)
	elif old and on > paid_from:
		if old.salary_structure != doc.salary_structure:
			plan.problems.append(
				_(
					"The Salary Structure changes inside a month, and HRMS refuses the salary slip of that month. Apply it from the first day of a month."
				)
			)
		else:
			plan.notes.append(
				_("The salary changes inside a month. HRMS pays that whole month with the old salary, and the new one from the next month.")
			)


# ------------------------------------------------------------------------------------ annual leave


def days_text(entitlement):
	number = lambda n: f"{flt(n, 2):g}"  # noqa: E731
	if not entitlement.threshold_years or entitlement.days_before == entitlement.days_after:
		return _("{0} days every year").format(number(entitlement.days_after))
	return _("{0} days, then {1} after {2} years").format(
		number(entitlement.days_before), number(entitlement.days_after), entitlement.threshold_years
	)


def category_text(category):
	if not category:
		return days_text(calc.entitlement_on(getdate(today()), None, get_settings().rules))
	row = frappe.get_cached_doc("KSA Leave Category", category)
	return f"{category} · {days_text(to_entitlement(row, today()))}"


def leave_category(doc, emp, plan):
	if not doc.leave_category:
		return
	on = getdate(doc.effective_from)
	rows = emp.get(now.CATEGORIES) or []
	old = now.category_on(rows, on)
	same = bool(old and old.leave_category == doc.leave_category)
	replaces = bool(old and getdate(old.from_date) == on)
	add(
		plan,
		"leave",
		_("Annual Leave"),
		category_text(old.leave_category if old else None),
		category_text(doc.leave_category),
		on,
		action=None if same else _("New row in the employee's Annual Leave Category"),
		kind="category",
		replaces=old.leave_category if replaces and not same else None,
	)
	if same:
		return
	later = min((getdate(r.from_date) for r in rows if r.from_date and getdate(r.from_date) > on), default=None)
	if later:
		plan.notes.append(_("Another leave category starts on {0} and takes over from then.").format(day(later)))
	if emp.get("ksa_exclude_from_accrual"):
		plan.notes.append(_("The employee is excluded from the KSA leave accrual, so the leave category has no effect."))


# ------------------------------------------------------------------------------- the other leaves


def until(what, end):
	return f"{what} · " + _("until {0}").format(day(end))


def other_leaves(doc, emp, plan):
	"""Sick leave, marriage, bereavement... : a Leave Policy, given for one leave year at a time. The
	daily job gives it again every year (contracts/daily.py)."""
	if not doc.leave_policy:
		return
	time = policy.term(emp, doc.leave_policy, doc.effective_from)
	had = policy.assignments(doc.employee, time.first)
	running = next((r for r in had if getdate(r.effective_from) <= time.first), None)
	same = any(r.leave_policy == doc.leave_policy for r in had)
	late = doc.contract_type == FIXED and doc.end_date and not cint(doc.get("renews")) and time.start > getdate(doc.end_date)
	if running:
		old = until(policy.title(running.leave_policy), running.effective_to)
	else:
		old = until(time.after.what, time.after.end) if time.after else ""
	add(
		plan,
		"policy",
		_("Other Leaves"),
		old,
		policy.title(doc.leave_policy),
		time.start,
		action=None if same or late else _("New Leave Policy Assignment until {0}, and a new one every year").format(day(time.end)),
		kind="policy",
		end=str(time.end or ""),
	)
	if same:
		return
	if time.after:
		link = frappe.utils.get_link_to_form(time.after.doctype, time.after.name, bold(time.after.what))
		if late:
			plan.notes.append(
				_("{0} runs until {1}, after the end of the contract, so no other leaves are added.").format(link, day(time.after.end))
			)
			return
		plan.notes.append(
			_("{0} runs until {1}, so the other leaves start on {2}. To start them now, cancel it first if no leave was taken from it.").format(
				link, day(time.after.end), day(time.start)
			)
		)
	check_policy(doc, emp, time, plan)


def check_policy(doc, emp, time, plan):
	problem = problem_with_policy(doc.leave_policy, excluded=cint(emp.get("ksa_exclude_from_accrual")))
	if problem:
		plan.problems.append(problem)
	if not time.end:
		plan.problems.append(_("No active Leave Period covers {0} for company {1}").format(day(time.start), emp.company))
	else:
		tick = _(frappe.get_meta("Leave Type").get_label("allow_over_allocation"))
		for row in policy.too_many_days(doc.leave_policy, time.start, time.end):
			plan.problems.append(
				_("{0}: {1} days are more than the days left until {2}, and HRMS refuses that. Tick {3} on the leave type.").format(
					bold(_(row.leave_type)), number(row.annual_allocation), day(time.end), bold(tick)
				)
			)
	gender, less = gender_of(emp.name), []
	for row in policy.rows_of(doc.leave_policy):
		wrong = row.kind and wrong_gender(row.kind, gender, row.leave_type)
		if wrong:
			plan.notes.append(wrong)
		elif row.kind and flt(row.annual_allocation) < LEAVES[row.kind].days:
			less.append(_("{0}: {1} days, and the law gives {2}").format(_(row.leave_type), number(row.annual_allocation), LEAVES[row.kind].days))
	if less:
		plan.notes.append(_("Less than the Labor Law in this policy.") + " " + comma_list(less))


# ------------------------------------------------------------------------------------ travel tickets


def merge_family(old, new):
	"""The employee's list after the contract: its members are added or updated, and the others stay
	on the record without a ticket. Nobody is deleted."""
	key = lambda r: ((r.dependent_name or "").strip().casefold(), r.relation)  # noqa: E731
	left = list(new)
	out = []
	for row in old:
		match = next((r for r in left if r.id_number and r.id_number == row.id_number), None) or next(
			(r for r in left if key(r) == key(row)), None
		)
		if match:
			left = [r for r in left if r is not match]
			out.append(frappe._dict({f: match.get(f) or row.get(f) for f in now.FAMILY_FIELDS} | {"ticket_eligible": match.ticket_eligible}))
		else:
			out.append(frappe._dict(row | {"ticket_eligible": 0}))
	return out + left


def plain(rows):
	"""Comparable and storable form of the family rows."""
	return [
		[str(getdate(v)) if f in now.FAMILY_DATES and v else (cint(v) if f == "ticket_eligible" else (v or "")) for f, v in ((f, r.get(f)) for f in now.FAMILY_FIELDS)]
		for r in rows
	]


def ticket_text(policy, destination, travellers):
	if not policy:
		return _("No Tickets")
	people = summarize([{"traveller_type": "Employee"}, *travellers])
	return " · ".join(x for x in (policy, destination, people) if x)


def tickets(doc, emp, plan):
	if not doc.tickets_for:
		return
	on = getdate(doc.effective_from)
	old_family = now.family_rows(emp.get("ksa_dependents"))
	old_policy = emp.get("ksa_ticket_policy")
	old_people = covered(old_family, frappe.get_cached_doc("KSA Ticket Policy", old_policy), on) if old_policy else []
	old_text = ticket_text(old_policy, emp.get("ksa_ticket_destination"), old_people)
	values, new_people, policy = {}, [], None

	if doc.tickets_for == NO_TICKETS:
		values = {"ksa_ticket_policy": None}
	elif not doc.ticket_policy:
		plan.problems.append(_("Choose the Ticket Policy, or No Tickets."))
		return
	else:
		policy = frappe.get_cached_doc("KSA Ticket Policy", doc.ticket_policy)
		destination = doc.ticket_destination or emp.get("ksa_ticket_destination")
		wanted = now.family_rows(doc.family) if doc.tickets_for == FAMILY else []
		family = merge_family(old_family, wanted)
		new_people = covered(family, policy, on)
		values = {"ksa_ticket_policy": policy.name, "ksa_ticket_destination": destination, "ksa_dependents": plain(family)}
		check_tickets(doc, emp, policy, destination, wanted, new_people, plan)

	before = {
		"ksa_ticket_policy": old_policy,
		"ksa_ticket_destination": emp.get("ksa_ticket_destination"),
		"ksa_dependents": plain(old_family),
	}
	changed = {k: v for k, v in values.items() if (v or None) != (before[k] or None)}
	add(
		plan,
		"tickets",
		_("Travel Tickets"),
		old_text,
		ticket_text(policy and policy.name, values.get("ksa_ticket_destination"), new_people),
		on,
		action=_("Updates the employee") if changed else None,
		kind="employee",
		values=changed,
		dated=1,
	)


def check_tickets(doc, emp, policy, destination, wanted, people, plan):
	if policy.disabled:
		plan.problems.append(_("Ticket Policy {0} is disabled").format(policy.name))
	if policy.company and policy.company != emp.company:
		plan.problems.append(_("Ticket Policy {0} is for company {1}.").format(policy.name, policy.company))
	if doc.tickets_for == FAMILY:
		if not (policy.covers_spouse or policy.covers_children):
			plan.problems.append(
				_("Ticket Policy {0} covers the employee only. Choose another policy, or tickets for the Employee Only.").format(
					policy.name
				)
			)
		elif not wanted:
			plan.problems.append(_("Add the family members, or choose tickets for the Employee Only."))
		else:
			names = {p["traveller_name"] for p in people}
			out = [r.dependent_name for r in wanted if r.ticket_eligible and r.dependent_name and r.dependent_name not in names]
			if out:
				plan.notes.append(
					_("Policy {0} gives no ticket to: {1} (number of family members or age limit).").format(
						policy.name, ", ".join(out)
					)
				)
	if not destination:
		plan.notes.append(_("Set the ticket destination, or the tickets will have no cost."))
		return
	missing = {t for t in ["Employee", *(p["traveller_type"] for p in people)] if fare_for(policy, destination, t) is None}
	if missing:
		plan.notes.append(
			_("No fare in policy {0} for: {1}").format(policy.name, ", ".join(_(m) for m in sorted(missing)))
		)


# --------------------------------------------------------------------------------- shift, holidays


def shift_text(shift_type, location):
	return " · ".join(x for x in (shift_type, location) if x)


def shift(doc, emp, plan):
	if not doc.shift_type:
		return
	on = getdate(doc.effective_from)
	rows = now.shifts_from(doc.employee, on)
	running = [r for r in rows if getdate(r.start_date) <= on]
	later = [r for r in rows if getdate(r.start_date) > on]
	wanted = (doc.shift_type, doc.shift_location or None)
	if running:
		same = len(running) == 1 and (running[0].shift_type, running[0].shift_location or None) == wanted and not running[0].end_date
		old = ", ".join(shift_text(r.shift_type, r.shift_location) for r in running)
	else:
		old = emp.get("default_shift")
		same = old == doc.shift_type and not doc.shift_location
	end_date = add_days(later[0].start_date, -1) if later else None
	add(
		plan,
		"shift",
		_("Shift"),
		old,
		shift_text(*wanted),
		on,
		action=None
		if same
		else (_("New Shift Assignment, and the old one ends the day before") if running else _("New Shift Assignment")),
		kind="shift",
		ends=[r.name for r in running],
		end_date=str(end_date) if end_date else None,
	)
	if same:
		return
	for row in running:
		if getdate(row.start_date) == on:
			plan.problems.append(
				_("Shift Assignment {0} already starts on {1}. Cancel it, or choose another Apply From.").format(row.name, day(on))
			)
	if later:
		plan.notes.append(
			_("Shift Assignment {0} starts on {1} and takes over from then.").format(later[0].name, day(later[0].start_date))
		)
	if emp.status != "Active":
		plan.problems.append(_("The employee is not active, so no shift can be assigned."))
	if frappe.db.exists("Attendance", {"employee": doc.employee, "docstatus": 1, "attendance_date": (">=", on), "shift": ("is", "set")}):
		plan.notes.append(_("Attendance already recorded from {0} keeps its old shift.").format(day(on)))


def holidays(doc, emp, plan):
	if not doc.holiday_list:
		return
	on = getdate(doc.effective_from)
	own, own_from, own_name = now.holiday_list_on(doc.employee, on)
	of_company = now.company_holiday_list_on(emp.company, on)
	same = doc.holiday_list == (own or of_company)
	old = own or (_("{0} (the company's list)").format(of_company) if of_company else "")
	start, action, do = on, _("Updates the employee"), {"kind": "employee", "values": {"holiday_list": doc.holiday_list}, "dated": 1}
	if now.has_holiday_assignments():
		first, last = (getdate(d) for d in frappe.db.get_value("Holiday List", doc.holiday_list, ["from_date", "to_date"]))
		start, action, do = max(on, first), _("New Holiday List Assignment"), {"kind": "holidays"}
		if not same and on > last:
			plan.problems.append(_("Holiday List {0} ended on {1}. Choose the list of this year.").format(doc.holiday_list, day(last)))
		if not same and first > on:
			plan.notes.append(_("Holiday List {0} starts on {1}, so it applies from then.").format(doc.holiday_list, day(first)))
		if not same and own_from == start:
			plan.problems.append(
				_("Holiday List Assignment {0} already starts on {1}. Cancel it, or choose another Apply From.").format(
					own_name, day(start)
				)
			)
	add(plan, "holidays", _("Holidays"), old, doc.holiday_list, start, action=None if same else action, **do)


# ---------------------------------------------------------------------------------- the Labor Law


def law_notes(doc, plan):
	"""Reminders only: the articles as published by the Ministry of Human Resources."""
	if cint(doc.probation_days) > ksa_law.PROBATION_DAYS:
		plan.notes.append(
			_("The probation is longer than the {0} days allowed by the Labor Law (Article 53).").format(ksa_law.PROBATION_DAYS)
		)
	if cint(doc.probation_days) and doc.contract_action == RENEWAL:
		plan.notes.append(
			_("The Labor Law allows one probation with the same employer, unless both agree in writing on another job (Article 54).")
		)
	if doc.contract_type == OPEN and 0 < cint(doc.notice_days) < ksa_law.NOTICE_BY_COMPANY:
		plan.notes.append(
			_("In an open-ended contract with a monthly wage, the company gives at least {0} days of notice and the employee {1} (Article 75).").format(
				ksa_law.NOTICE_BY_COMPANY, ksa_law.NOTICE_BY_EMPLOYEE
			)
		)
	if doc.contract_type == OPEN and (doc.nationality_group == NON_SAUDI or group_from_id(doc.id_number) == NON_SAUDI):
		plan.notes.append(
			_("The contract of a non-Saudi must be for a fixed term. If it names none, the law counts one year from the first day of work (Article 37).")
		)
	if doc.contract_type != FIXED or not (doc.start_date and doc.end_date):
		return
	state = open_ended_state(doc)
	if state == "now":
		plan.notes.append(
			_(
				"By the Labor Law this contract already counts as open-ended: it was renewed more than {0} times in a row, or the fixed terms passed {1} years (Article 55). Non-Saudi employees follow Article 37."
			).format(ksa_law.FIXED_TERM_RENEWALS, ksa_law.FIXED_TERM_YEARS)
		)
	elif state == "after":
		plan.notes.append(
			_(
				"If the work goes on after {0}, the contract becomes open-ended: that is renewal number {1}, or {2} years of fixed terms, whichever comes first (Article 55). Non-Saudi employees follow Article 37."
			).format(day(doc.end_date), ksa_law.FIXED_TERM_RENEWALS, ksa_law.FIXED_TERM_YEARS)
		)


def open_ended_state(doc):
	"""Article 55: after three renewals in a row, or four years with the first contract, whichever is
	less, a fixed term that goes on becomes open-ended. "now", "after" (this term ends) or None."""
	first = getdate(doc.first_contract_start or doc.start_date)
	limit = getdate(add_years(first, ksa_law.FIXED_TERM_YEARS))
	if cint(doc.renewal_no) > ksa_law.FIXED_TERM_RENEWALS or getdate(doc.start_date) >= limit:
		return "now"
	if cint(doc.renewal_no) == ksa_law.FIXED_TERM_RENEWALS or getdate(add_days(doc.end_date, 1)) >= limit:
		return "after"
	return None


PARTS = {
	"identity": identity,
	"dates": dates,
	"salary": salary,
	"leave": leave_category,
	"policy": other_leaves,
	"tickets": tickets,
	"shift": shift,
	"holidays": holidays,
}
