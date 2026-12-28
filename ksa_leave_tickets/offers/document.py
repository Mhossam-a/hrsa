"""What the printed job offer says, and the way from an accepted offer to the contract.

An offer says the same things as the contract that follows it. ``as_contract`` puts it in the contract's
words, and the wage, the leave and the hours are worked out in one place (``contracts.document``)."""

from base64 import b64encode
from mimetypes import guess_type

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, add_months, cint, flt, getdate, strip_html, today

from ksa_leave_tickets import ksa_law
from ksa_leave_tickets.contracts import ALONE, FAMILY, FIXED, NO_TICKETS, OPEN
from ksa_leave_tickets.contracts import current as now
from ksa_leave_tickets.contracts.company import company_of
from ksa_leave_tickets.contracts.document import (
	DESIGNATION,
	DESTINATION,
	can_fill,
	describe,
	fill_shared,
	job_title,
	leave_of,
	others_of,
	ticket_words,
	usual_hours,
	wage_of,
	wishes,
	work_notes,
	work_of,
)
from ksa_leave_tickets.contracts.salary import rows_for
from ksa_leave_tickets.insurance import NON_SAUDI
from ksa_leave_tickets.insurance.employee import group_from_country, group_from_id, number_notes
from ksa_leave_tickets.offers import ACCEPTED, OFFER, VALID_DAYS
from ksa_leave_tickets.printing import both, country, day, is_arabic, length, months_between, pdf_notes, sides

# the same names on the Employee
SAME = (
	"company", "designation", "department", "branch", "grade", "employment_type", "ksa_nationality", "ksa_id_number", "ksa_gosi_new_system",
)


def ksa_job_offer(doc):
	"""For the print formats (the ``jinja`` hook): everything on the paper, in the order it is printed."""
	from ksa_leave_tickets.offers import wording

	if not isinstance(doc, Document) or doc.doctype != OFFER:
		frappe.throw(_("This print format is for {0} only").format(_(OFFER)))
	if not doc.flags.in_print:  # Frappe checked it before printing
		doc.check_permission("read")
	return wording.paper(facts(doc))


# ----------------------------------------------------------------------- the offer as a contract


def as_contract(offer):
	start = getdate(offer.get("date_of_joining") or offer.offer_date or today())
	fixed = (offer.get("ksa_contract_type") or FIXED) == FIXED
	months = cint(offer.get("ksa_contract_months"))
	return frappe._dict(
		employee=None,
		person=candidate(offer, start),
		company=offer.company,
		designation=offer.designation,
		contract_type=FIXED if fixed else OPEN,
		start_date=start,
		end_date=end_of(start, months) if fixed else None,
		probation_days=cint(offer.get("probation_period_days")),
		notice_days=cint(offer.get("notice_number_of_days")),
		id_number=offer.get("ksa_id_number"),
		salary_structure=offer.get("salary_structure"),
		base=flt(offer.get("base")),
		variable=flt(offer.get("variable")),
		salary_amounts=offer.get("ksa_salary_amounts") or [],
		leave_category=offer.get("ksa_leave_category"),
		leave_policy=offer.get("leave_policy"),
		tickets_for=offer.get("ksa_tickets_for"),
		ticket_policy=offer.get("ksa_ticket_policy"),
		ticket_destination=offer.get("ksa_ticket_destination"),
		holiday_list=offer.get("holiday_list"),
		daily_hours=flt(offer.get("working_hours")),
		work_city=offer.get("ksa_work_city"),
		other_benefits=offer.get("ksa_other_benefits"),
	)


def agreed_on_terms(offer) -> bool:
	"""The offers made before the app have no contract type, and their empty probation doesn't mean none."""
	return bool(offer.get("ksa_contract_type"))


def end_of(start, months):
	return getdate(add_days(add_months(start, months), -1)) if cint(months) else None


def candidate(offer, start):
	"""The employee the candidate would become, for the formulas of the salary and the social insurance."""
	emp = frappe.new_doc("Employee")
	emp.update({f: offer.get(f) for f in SAME if emp.meta.has_field(f)})
	emp.employee_name = offer.applicant_name
	emp.date_of_joining = start
	emp.ksa_nationality_group = group_from_country(offer.get("ksa_nationality")) or group_from_id(offer.get("ksa_id_number"))
	return emp


def amount_rows(offer) -> list[dict]:
	"""The table of the amounts. HRMS 16 has its own fields for the base and the variable."""
	c = as_contract(offer)
	rows = rows_for(c.salary_structure, {"base": c.base, "variable": c.variable, **now.amounts_in(c, None)})
	mine = set() if offer.meta.get_field("base").get("is_custom_field") else {"base", "variable"}
	return [r for r in rows if r["amount_field"] not in mine]


# ----------------------------------------------------------------------------------- the paper


def facts(offer):
	c = as_contract(offer)
	person = c.person
	applicant = offer.job_applicant and frappe.db.get_value("Job Applicant", offer.job_applicant, "phone_number")
	boss = offer.get("reports_to") and frappe.db.get_value("Employee", offer.reports_to, ["employee_name", "ksa_other_name"])
	department = offer.get("department") and frappe.db.get_value("Department", offer.department, "department_name")
	tickets = tickets_of(c)
	return frappe._dict(
		number=offer.name,
		date=day(offer.offer_date),
		valid=day(offer.get("offer_valid_till")),
		company=company_of(offer.company) if offer.company else frappe._dict(names=(None, None)),
		names=sides(offer.applicant_name, offer.get("ksa_other_name")),
		group=person.ksa_nationality_group,
		nationality=country(offer.get("ksa_nationality")),
		id_number=offer.get("ksa_id_number"),
		mobile=applicant,
		email=offer.applicant_email,
		title=job_title(offer.designation),
		department=both(department),
		boss=sides(*boss) if boss else (None, None),
		city=c.work_city,
		start=day(offer.get("date_of_joining")),
		agreed=agreed_on_terms(offer),
		fixed=c.contract_type == FIXED,
		length=length(c.start_date, c.end_date) if c.end_date else None,
		probation=c.probation_days,
		notice_company=max(c.notice_days, ksa_law.NOTICE_BY_COMPANY),
		notice_employee=max(c.notice_days, ksa_law.NOTICE_BY_EMPLOYEE),
		work=work_of(c, c),
		leave=leave_of(person, c, c.start_date),
		wage=wage_of(c, c),
		tickets=tickets,
		destination=c.ticket_destination if tickets else None,
		benefits=others_of(c),
		offered=[(*both(r.offer_term), r.value) for r in offer.get("offer_terms") or [] if r.value],
		terms=terms_of(offer.get("terms")),
		signature=signature_of(offer),
	)


def signature_of(offer) -> str | None:
	"""The picture of HRMS 16 itself, not its link: a candidate who opens the offer from the email can't
	open a private file."""
	link = offer.get("signature") or ""
	path = link.partition("?")[0]
	kind = guess_type(path)[0] or ""
	mine = {"file_url": path, "attached_to_doctype": OFFER, "attached_to_name": offer.name}
	file = path.startswith("/private/") and kind.startswith("image/") and frappe.db.get_value("File", mine)
	if not file:
		return link or None
	try:
		content = frappe.get_doc("File", file).get_content()
	except (OSError, frappe.ValidationError):  # the file is gone
		return link
	return f"data:{kind};base64,{b64encode(content if isinstance(content, bytes) else content.encode()).decode()}"


def terms_of(html):
	"""What HR wrote, or took from Terms and Conditions: rich text in one language."""
	text = strip_html(html or "").strip()
	return frappe._dict(html=html, arabic=is_arabic(text)) if text else None


def tickets_of(c):
	"""The family of a candidate is not known yet, so the offer says who the policy covers."""
	if c.tickets_for not in (FAMILY, ALONE) or not c.ticket_policy:
		return None
	policy = frappe.get_cached_doc("KSA Ticket Policy", c.ticket_policy)
	arabic, english, due = ticket_words(policy, c.ticket_destination)
	family = family_words(policy) if c.tickets_for == FAMILY else []
	with_ar = " ولأسرتكم (" + "، و".join(ar for ar, _en in family) + ")" if family else ""
	with_en = " and your family (" + ", and ".join(en for _ar, en in family) + ")" if family else ""
	return frappe._dict(ar=f"{arabic} لكم{with_ar}، {due[0]}", en=f"{english} for you{with_en}, {due[1].lower()}")


def family_words(policy) -> list:
	wives, children, age = cint(policy.max_spouses), cint(policy.max_children), cint(policy.child_max_age)
	return [
		*([(f"({wives}) زوجات" if wives > 1 else "الزوج أو الزوجة", f"({wives}) wives" if wives > 1 else "spouse")] if policy.covers_spouse else []),
		*(
			[
				(
					f"حتى ({children}) من الأبناء" + (f" دون ({age}) سنة" if age else ""),
					f"up to ({children}) child{'ren' if children > 1 else ''}" + (f" under ({age})" if age else ""),
				)
			]
			if policy.covers_children
			else []
		),
	]


# --------------------------------------------------------------------------------------- the form


def missing(f) -> list:
	from ksa_leave_tickets.offers import wording

	parts = wording.sections(f)
	needs = [pair for section in parts for pair in section.needs]
	rows = [row for part in (*parts, *wording.signs(f)) for row in part.rows]
	return [*needs, *(row.fix for row in rows if row.fix and not row.value)]


def state(offer) -> dict:
	"""The box over the printed offer: what the paper still needs and who can fill it here."""
	f = facts(offer)
	c = as_contract(offer)
	return {
		"missing": [describe(*pair) for pair in missing(f)],
		"wishes": [describe(*pair) for pair in wishes(f, (OFFER, "ksa_other_name"), f.names)],
		"notes": notes(offer, c, f) + pdf_notes(OFFER),
		"can_fill": can_fill(),
		"designation": offer.designation,
		"destination": f.destination,
		"email": offer.applicant_email,
	}


def notes(offer, c, f) -> list:
	out = work_notes(f, c)
	if c.probation_days > ksa_law.PROBATION_DAYS:
		out.append(
			_("The probation is longer than the {0} days allowed by the Labor Law (Article 53).").format(ksa_law.PROBATION_DAYS)
		)
	if c.contract_type == OPEN and f.group == NON_SAUDI:
		out.append(
			_("The contract of a non-Saudi must be for a fixed term. If it names none, the law counts one year from the first day of work (Article 37).")
		)
	if offer.get("date_of_joining") and offer.offer_date and getdate(offer.date_of_joining) < getdate(offer.offer_date):
		out.append(_("The date of joining is before the date of the offer."))
	if f.id_number:
		out += number_notes(f.id_number, f.group)
	return out


def fill(offer, values):
	"""From the dialog. What belongs to the candidate is on the offer itself."""
	fill_shared(offer.company, {DESIGNATION: offer.designation, DESTINATION: offer.get("ksa_ticket_destination")}, values)


def starting_values(company_name) -> dict:
	"""What a new offer shows until HR changes it."""
	return {
		"offer_date": today(),
		"offer_valid_till": add_days(today(), VALID_DAYS),
		"ksa_work_city": company_of(company_name).city,
		"working_hours": usual_hours(),
		"holiday_list": now.company_holiday_list_on(company_name, today()),
	}


# ------------------------------------------------------------------------------- to the contract


def offer_of(emp):
	"""The offer the employee accepted, if they were hired from one."""
	name = emp.get("job_offer")  # HRMS 16
	accepted = {"docstatus": 1, "status": ACCEPTED}
	if name and not frappe.db.exists(OFFER, {"name": name, **accepted}):
		name = None
	if not name and emp.get("job_applicant"):
		name = frappe.db.get_value(OFFER, {"job_applicant": emp.job_applicant, **accepted}, "name")
	return frappe.get_doc(OFFER, name) if name else None


def to_contract(offer, values, emp):
	"""``values``: a first contract as it starts for this employee. What was agreed in the offer goes over
	what the system only suggests, and not over what somebody has decided on the employee since then."""
	c = as_contract(offer)
	values.update(job_offer=offer.name)
	if agreed_on_terms(offer):
		values.update(contract_type=c.contract_type, probation_days=c.probation_days)
	values["notice_days"] = values.get("notice_days") or c.notice_days
	if c.contract_type == OPEN:
		values["end_date"] = None
	elif values.get("start_date") and offer.get("ksa_contract_months") and not emp.contract_end_date:
		values["end_date"] = end_of(values["start_date"], offer.ksa_contract_months)
	if c.salary_structure and not now.assignment_on(emp.name, values["effective_from"]):
		values.update(
			salary_structure=c.salary_structure,
			base=c.base,
			variable=c.variable,
			salary_amounts=rows_for(c.salary_structure, {"base": c.base, "variable": c.variable, **now.amounts_in(c, None)}),
		)
	if c.tickets_for and values.get("ticket_policy") in (None, "", c.ticket_policy):  # HRMS copies it to the employee
		values.update({f: c[f] for f in ("tickets_for", "ticket_policy", "ticket_destination")})
	for f in ("leave_category", "leave_policy", "holiday_list"):
		values[f] = values.get(f) or c[f]
	for f in ("work_city", "daily_hours", "other_benefits"):
		values[f] = c[f] or values.get(f)


def differences(contract) -> list:
	"""What the contract says otherwise than the accepted offer it started from, as the form names it."""
	offer = frappe.get_doc(OFFER, contract.job_offer)
	c = as_contract(offer)
	agreed = agreed_on_terms(offer)
	label = lambda field: _(contract.meta.get_label(field), context=contract.doctype)  # noqa: E731
	amounts = lambda x: {"base": flt(x.base, 2), "variable": flt(x.variable, 2), **{f: flt(v, 2) for f, v in now.amounts_in(x, None).items()}}  # noqa: E731
	tickets = lambda x: (x.tickets_for or NO_TICKETS, x.ticket_policy or None)  # noqa: E731
	out = []
	if agreed and c.contract_type != contract.contract_type:
		out.append(label("contract_type"))
	elif c.end_date and contract.start_date and contract.end_date:
		if months_between(c.start_date, c.end_date) != months_between(contract.start_date, contract.end_date):
			out.append(_("Contract Length"))
	if c.salary_structure and (c.salary_structure != contract.salary_structure or amounts(c) != amounts(contract)):
		out.append(_("Salary"))
	for field in ("probation_days", "leave_category", "daily_hours"):
		if (c[field] or None) != (contract.get(field) or None) and (c[field] or (agreed and field == "probation_days")):
			out.append(label(field))
	if tickets(c) != tickets(contract):
		out.append(label("tickets_for"))
	return out
