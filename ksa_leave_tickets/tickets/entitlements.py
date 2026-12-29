"""Ticket entitlements: generated from the date of joining, priced from the policy's fare table.

The status of an entitlement is never typed by hand; it is derived from its requests and dates,
so it can't drift (see ``derive_status``)."""

from __future__ import annotations

from datetime import date

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate, today

from ksa_leave_tickets.accrual import calc

ENTITLEMENT = "KSA Ticket Entitlement"
REQUEST = "KSA Ticket Request"
POLICY = "KSA Ticket Policy"
TRAVELLER = "KSA Ticket Request Traveller"

# who is travelling (Ticket Request)
FAMILY, ALONE, FAMILY_ONLY = "Employee and Family", "Employee Only", "Family Only"


# --------------------------------------------------------------------------- pricing


def age_on(dob, on: date) -> int | None:
	return calc.completed_years(getdate(dob), on) if dob else None


def eligible_dependents(employee: str, policy, on: date) -> list[dict]:
	"""Dependents the policy covers on ``on``, in the order they were entered."""
	rows = frappe.get_all(
		"KSA Employee Dependent",
		filters={"parent": employee, "parenttype": "Employee", "parentfield": "ksa_dependents"},
		fields=["dependent_name", "relation", "date_of_birth", "id_number", "passport_number", "ticket_eligible"],
		order_by="idx",
	)
	return covered(rows, policy, on)


def covered(rows, policy, on: date) -> list[dict]:
	"""The family members in ``rows`` that ``policy`` gives a ticket on ``on``."""
	out, spouses, children = [], 0, 0
	for dep in rows:
		if not dep.ticket_eligible:
			continue
		if dep.relation == "Spouse" and policy.covers_spouse and spouses < cint(policy.max_spouses):
			spouses += 1
		elif dep.relation == "Child" and policy.covers_children and children < cint(policy.max_children):
			age = age_on(dep.date_of_birth, on)
			if age is not None and cint(policy.child_max_age) and age >= cint(policy.child_max_age):
				continue
			children += 1
		else:
			continue
		out.append(
			{
				"traveller_type": dep.relation,
				"traveller_name": dep.dependent_name,
				"date_of_birth": dep.date_of_birth,
				"id_number": dep.passport_number or dep.id_number,  # whoever books needs the passport
			}
		)
	return out


def fare_for(policy, destination: str, traveller_type: str) -> float | None:
	for row in policy.fares:
		if (
			row.destination == destination
			and row.traveller_type == traveller_type
			and (row.travel_class or "Economy") == (policy.travel_class or "Economy")
		):
			return flt(row.fare)
	return None


def summarize(travellers: list[dict]) -> str:
	if [t["traveller_type"] for t in travellers] == ["Employee"]:
		return _("Employee Only")
	spouses = sum(1 for t in travellers if t["traveller_type"] == "Spouse")
	children = sum(1 for t in travellers if t["traveller_type"] == "Child")
	parts = [_("Employee")] if any(t["traveller_type"] == "Employee" for t in travellers) else []
	if spouses:
		parts.append(_("{0} spouse").format(spouses) if spouses == 1 else _("{0} spouses").format(spouses))
	if children:
		parts.append(_("{0} child").format(children) if children == 1 else _("{0} children").format(children))
	return " + ".join(parts)


def shown(summary: str | None) -> str:
	"""A stored summary in the reader's language: the nightly job writes it in the site's."""
	out = []
	for part in (summary or "").split(" + "):
		count, _space, word = part.partition(" ")
		if count.isdigit() and word in ("spouse", "spouses", "child", "children"):
			part = summarize([{"traveller_type": "Spouse" if word.startswith("spouse") else "Child"}] * int(count))
		out.append(_(part))
	return " + ".join(out)


def estimate(employee, policy, destination, on: date):
	"""(amount, travellers, missing fares) for the employee and today's eligible family."""
	emp_name = frappe.db.get_value("Employee", employee, "employee_name")
	travellers = [{"traveller_type": "Employee", "traveller_name": emp_name}]
	travellers += eligible_dependents(employee, policy, on)
	amount, missing = 0.0, []
	for t in travellers:
		fare = fare_for(policy, destination, t["traveller_type"]) if destination else None
		if fare is None:
			missing.append(t["traveller_type"])
		t["fare"] = fare or 0
		amount += flt(fare)
	return amount, travellers, sorted(set(missing))


def person_key(traveller_type, name) -> tuple:
	"""The same person in two requests. There is only one employee, whatever name is on the ticket."""
	return (traveller_type, "" if traveller_type == "Employee" else (name or "").strip().casefold())


def taken(entitlement: str, exclude: str | None = None) -> set:
	"""The people with a ticket in a request of this entitlement that is waiting or approved."""
	requests = frappe.get_all(
		REQUEST,
		filters={"entitlement": entitlement, "docstatus": ("<", 2), "status": ("!=", "Rejected"), "name": ("!=", exclude or "")},
		pluck="name",
	)
	rows = frappe.get_all(
		TRAVELLER,
		filters={"parenttype": REQUEST, "parent": ("in", requests or [""])},
		fields=["traveller_type", "traveller_name"],
	)
	return {person_key(r.traveller_type, r.traveller_name) for r in rows}


def still_waiting(ent, policy=None, exclude: str | None = None, on: date | None = None) -> list[dict]:
	"""The people of an entitlement who have no request yet, with their fares."""
	policy = policy or frappe.get_cached_doc(POLICY, ent.ticket_policy)
	people = estimate(ent.employee, policy, ent.destination, getdate(on or today()))[1]
	gone = taken(ent.name, exclude)
	return [p for p in people if person_key(p["traveller_type"], p["traveller_name"]) not in gone]


# --------------------------------------------------------------------------- status


def derive_status(ent, as_of: date | None = None):
	"""(status, ticket_request) from the entitlement's requests and dates."""
	as_of = getdate(as_of or today())
	if cint(ent.cancelled):
		return "Cancelled", None
	requests = frappe.get_all(
		REQUEST,
		filters={"entitlement": ent.name, "docstatus": ("<", 2), "status": ("!=", "Rejected")},
		fields=["name", "docstatus", "settlement"],
		order_by="docstatus desc, creation desc",
	)
	if requests:
		top = requests[0]
		if (
			all(r.docstatus == 1 for r in requests)
			and getdate(ent.expiry_date) >= as_of
			and cint(frappe.get_cached_value(POLICY, ent.ticket_policy, "family_separately"))
			and still_waiting(ent)
		):
			return "Available", top.name  # somebody travelled, and the others can still ask for their tickets
		waiting = next((r for r in requests if r.docstatus == 0), None)
		if waiting and top.docstatus == 1:
			return "Requested", waiting.name
		if top.docstatus == 1:
			return ("Cashed" if top.settlement == "Cash in Lieu" else "Used"), top.name
		return "Requested", top.name
	if getdate(ent.expiry_date) < as_of:
		return "Expired", None
	return "Available", None


def refresh_status(name: str, as_of=None):
	ent = frappe.get_doc(ENTITLEMENT, name)
	status, request = derive_status(ent, as_of)
	values = {"status": status, "ticket_request": request}
	partly = status == "Available" and bool(request)
	if partly or (cint(ent.partly_used) and status != "Requested"):
		# the people and the cost are those of whoever is still waiting; all of them again once it is closed
		policy = frappe.get_cached_doc(POLICY, ent.ticket_policy)
		people = still_waiting(ent, policy) if partly else estimate(ent.employee, policy, ent.destination, getdate(ent.due_date))[1]
		values |= {
			"travellers_summary": summarize(people),
			"people": len(people),
			"estimated_amount": sum(flt(p["fare"]) for p in people),
			"partly_used": int(partly),
		}
	if any(values[k] != ent.get(k) for k in values):
		frappe.db.set_value(ENTITLEMENT, name, values, update_modified=False)
	return status


# --------------------------------------------------------------------------- generation


def due_dates(joining: date, cycle_years: int, up_to: date):
	"""(cycle number, due date) for each completed cycle since joining."""
	k = 1
	while True:
		due = calc.add_years(joining, k * cycle_years)
		if due > up_to:
			return
		yield k, due
		k += 1


def generate(as_of=None, employees=None, commit=False) -> dict:
	"""Create the entitlements that fell due, then refresh statuses (expiry)."""
	as_of = getdate(as_of or today())
	summary = frappe._dict(created=0, expired=0, missing_destination=0, missing_fares=0)
	policies = {p.name: p for p in (frappe.get_doc(POLICY, n) for n in frappe.get_all(POLICY, {"disabled": 0}, pluck="name"))}
	if policies:
		filters = {"status": "Active", "ksa_ticket_policy": ("in", list(policies))}
		if employees:
			filters["name"] = ("in", employees)
		for emp in frappe.get_all(
			"Employee",
			filters=filters,
			fields=["name", "company", "date_of_joining", "ksa_ticket_policy", "ksa_ticket_destination"],
		):
			policy = policies[emp.ksa_ticket_policy]
			if policy.company and policy.company != emp.company:
				continue
			cycle = max(cint(policy.cycle_years), 1)
			start = getdate(policy.generate_from)
			for k, due in due_dates(getdate(emp.date_of_joining), cycle, as_of):
				if due < start or frappe.db.exists(ENTITLEMENT, {"employee": emp.name, "due_date": due}):
					continue
				create_entitlement(emp, policy, k, due, summary)
			if commit:
				frappe.db.commit()  # nosemgrep

	# expire / re-derive everything that can still change
	for name in frappe.get_all(
		ENTITLEMENT,
		filters={"status": ("in", ["Available", "Requested"]), **({"employee": ("in", employees)} if employees else {})},
		pluck="name",
	):
		if refresh_status(name, as_of) == "Expired":
			summary.expired += 1
	if commit:
		frappe.db.commit()  # nosemgrep
	return summary


def create_entitlement(emp, policy, cycle_no, due: date, summary):
	expiry = expiry_date(due, policy.validity_months)
	amount, travellers, missing = estimate(emp.name, policy, emp.ksa_ticket_destination, due)
	remarks = []
	if not emp.ksa_ticket_destination:
		summary.missing_destination += 1
		remarks.append(_("Set the ticket destination on the employee record."))
	elif missing:
		summary.missing_fares += 1
		remarks.append(_("No fare in policy {0} for: {1}").format(policy.name, ", ".join(_(m) for m in missing)))
	doc = frappe.get_doc(
		{
			"doctype": ENTITLEMENT,
			"employee": emp.name,
			"ticket_policy": policy.name,
			"cycle_no": cycle_no,
			"due_date": due,
			"expiry_date": expiry,
			"destination": emp.ksa_ticket_destination,
			"travellers_summary": summarize(travellers),
			"people": len(travellers),
			"estimated_amount": amount,
			"currency": frappe.get_cached_value("Company", emp.company, "default_currency"),
			"status": "Available",
			"remarks": " ".join(remarks),
		}
	)
	doc.flags.ignore_permissions = True
	doc.insert()
	summary.created += 1
	return doc


def expiry_date(due: date, months) -> date:
	"""Last valid day: the same day ``months`` later, minus one (10 Mar 2026 + 12 -> 9 Mar 2027)."""
	first = calc.add_months(due, max(cint(months), 1))
	day = min(due.day, calc.month_end(first).day)
	return getdate(add_days(date(first.year, first.month, day), -1))


def scheduled_generate():
	from ksa_leave_tickets.contracts import daily

	daily.run()  # first: a contract can give a ticket policy that starts today
	generate(commit=True)


@frappe.whitelist()
def generate_now(policy: str) -> int:
	"""Ticket Policy button: create the entitlements already due for this policy's employees now
	instead of waiting for the nightly job."""
	frappe.only_for(("HR Manager", "System Manager"))
	if cint(frappe.db.get_value(POLICY, policy, "disabled")):
		frappe.throw(_("Ticket Policy {0} is disabled").format(policy))
	employees = frappe.get_all("Employee", {"status": "Active", "ksa_ticket_policy": policy}, pluck="name")
	if not employees:
		frappe.throw(_("No active employee has ticket policy {0}. Set it on the employee record first.").format(policy))
	frappe.enqueue(
		generate,
		queue="long",
		job_id=f"ksa_ticket_generate::{policy}",
		deduplicate=True,
		employees=employees,
		commit=True,
	)
	return len(employees)
