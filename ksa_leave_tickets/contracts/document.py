"""The printed contract. Here: what it says about this employee, read from the contract, the employee
and KSA HR Settings. The wording is in ``clauses``, the page in ``templates/print/contract.html``.

A part the contract leaves empty is printed as the employee has it on that date, because that is
what stays agreed."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, getdate

from ksa_leave_tickets import ksa_law
from ksa_leave_tickets.accrual import calc
from ksa_leave_tickets.accrual.engine import get_settings, to_entitlement
from ksa_leave_tickets.contracts import (
	ALONE,
	CHANGE,
	CONTRACT,
	FAMILY,
	FIXED,
	RENEWAL,
	company,
	last_day_to_refuse,
)
from ksa_leave_tickets.contracts import current as now
from ksa_leave_tickets.contracts.company import COMPANY, SETTINGS, company_of
from ksa_leave_tickets.contracts.salary import figures
from ksa_leave_tickets.insurance import BASIC_WORDS, GCC, HOUSING_WORDS, NON_SAUDI, SAUDI, TRANSPORT_WORDS
from ksa_leave_tickets.insurance.employee import group_from_id
from ksa_leave_tickets.printing import (
	PERSONAL,
	WEEK,
	both,
	country,
	day,
	few_or_many,
	in_words,
	is_arabic,
	length,
	money,
	number,
	pdf_notes,
	sides,
)
from ksa_leave_tickets.tickets.entitlements import covered

EMPLOYEE, DESIGNATION, DESTINATION = "Employee", "Designation", "KSA Ticket Destination"
# where the name in the other language is kept
OTHER_NAME = {DESIGNATION: "ksa_other_name", DESTINATION: "other_name"}
PRINTED = ("work_city", "signing_date", "daily_hours", "other_benefits")  # fields HR can still correct after submitting
TERM = ("title", "title_en", "text", "text_en")
# on the Employee, from the dialog of the contract
FILLED_HERE = (
	"ksa_other_name", "ksa_nationality", "ksa_id_number", "passport_number", "gender", "marital_status", "date_of_birth",
	"ksa_national_address", "cell_number", "personal_email", "designation", "bank_name", "iban",
)
ID_TYPES = {
	SAUDI: ("هوية وطنية", "National ID"),
	NON_SAUDI: ("هوية مقيم", "Resident ID (Iqama)"),
	GCC: ("هوية مواطن خليجي", "GCC National ID"),
}
CLASSES = {
	"Economy": ("الدرجة السياحية", "economy class"),
	"Business": ("درجة رجال الأعمال", "business class"),
	"First": ("الدرجة الأولى", "first class"),
}


def ksa_contract(doc):
	"""For the print formats (the ``jinja`` hook): everything on the paper, in the order it is printed."""
	from ksa_leave_tickets.contracts import clauses

	if not isinstance(doc, Document) or doc.doctype != CONTRACT:
		frappe.throw(_("This print format is for {0} only").format(_(CONTRACT)))
	if not doc.flags.in_print:  # Frappe checked it before printing
		doc.check_permission("read")
	return clauses.paper(facts(doc))


def missing(f) -> list:
	"""The (DocType, field) pairs that are empty on the paper."""
	from ksa_leave_tickets.contracts import clauses

	out = []
	for section in clauses.sections(f):
		out += [*section.needs, *(row.fix for row in section.rows if row.fix and not row.value)]
	return out


def facts(doc):
	emp = frappe.get_cached_doc("Employee", doc.employee)
	terms = terms_of(doc)
	on = getdate(doc.effective_from or doc.start_date)
	fixed = doc.contract_type == FIXED and bool(doc.end_date)
	notice = cint(doc.notice_days)
	tickets = tickets_of(terms, on)
	return frappe._dict(
		number=doc.name,
		portal_number=doc.contract_number,
		action=doc.contract_action,
		fixed=fixed,
		previous=doc.previous_contract if doc.contract_action in (RENEWAL, CHANGE) else None,
		from_date=day(on),
		first_start=day(doc.first_contract_start),
		signed_on=day(doc.get("signing_date")),
		start=day(doc.start_date),
		end=day(doc.end_date) if fixed else None,
		length=length(doc.start_date, doc.end_date) if fixed else None,
		renews=cint(doc.get("renews")) and fixed,
		renewal_notice=cint(doc.get("renewal_notice_days")),
		probation=cint(doc.probation_days),
		notice_company=max(notice, ksa_law.NOTICE_BY_COMPANY),
		notice_employee=max(notice, ksa_law.NOTICE_BY_EMPLOYEE),
		company=company_of(doc.company),
		person=person_of(doc, emp),
		designation=doc.designation or emp.designation,
		title=job_title(doc.designation or emp.designation),
		city=doc.get("work_city"),
		work=work_of(doc, terms),
		leave=leave_of(emp, terms, on),
		wage=wage_of(doc, terms),
		destination=terms.ticket_destination if tickets else None,
		benefits=[*tickets, *others_of(doc)],
		terms=[r for r in doc.get("extra_terms") or [] if r.text or r.text_en],
	)


def terms_of(doc):
	"""The salary, the leave, the tickets and the shift of the contract, over what the employee has."""
	out = frappe._dict(now.terms_on(doc.employee, getdate(doc.effective_from or doc.start_date)))
	parts = (
		("salary_structure", ("salary_structure", "base", "variable", "salary_amounts")),
		("leave_category", ("leave_category",)),
		("tickets_for", ("tickets_for", "ticket_policy", "ticket_destination", "family")),
		("holiday_list", ("holiday_list",)),
	)
	for part, fields in parts:
		if doc.get(part):
			out.update({f: doc.get(f) for f in fields})
	return out


# ------------------------------------------------------------------------------------- the parties


def person_of(doc, emp):
	number_ = doc.id_number or emp.get("ksa_id_number")
	group = emp.get("ksa_nationality_group") or doc.nationality_group or group_from_id(number_)
	woman = int(emp.gender == "Female")
	personal = lambda value: (PERSONAL[value][woman], value) if value in PERSONAL else both(value)  # noqa: E731
	return frappe._dict(
		names=sides(emp.employee_name, emp.get("ksa_other_name")),
		group=group,
		nationality=country(emp.get("ksa_nationality") or ("Saudi Arabia" if group == SAUDI else None)),
		id_type=ID_TYPES.get(group, (None, None)),
		id_number=number_,
		passport=emp.passport_number,
		gender=personal(emp.gender),
		marital=personal(emp.marital_status),
		birth=day(emp.date_of_birth),
		national_address=emp.get("ksa_national_address"),
		address=" ".join((emp.current_address or emp.permanent_address or "").split()),
		mobile=emp.cell_number,
		email=emp.personal_email or emp.company_email,
		bank=emp.get("bank_name"),
		iban=emp.get("iban") or emp.get("bank_ac_no"),
	)


def job_title(name):
	"""As HR wrote it in the two languages on the designation, or as the system translates it."""
	return sides(name, frappe.get_cached_value(DESIGNATION, name, "ksa_other_name"), *both(name)) if name else (None, None)


# ------------------------------------------------------------------------------- work and leave


def work_of(doc, terms):
	"""Days, hours and the weekly rest. The rest days are the weekly offs of the holiday list."""
	holidays = terms.holiday_list or now.company_holiday_list_on(doc.company, getdate(doc.effective_from or doc.start_date))
	dates = frappe.get_all("Holiday", filters={"parent": holidays, "weekly_off": 1}, pluck="holiday_date") if holidays else []
	rest = sorted({getdate(d).weekday() for d in dates}, key=lambda d: (d - 4) % 7)  # Friday first
	return frappe._dict(
		holidays=holidays,
		days=7 - len(rest) if rest else 0,
		rest=len(rest),
		rest_names=(" و".join(WEEK[d][0] for d in rest), " and ".join(WEEK[d][1] for d in rest)),
		hours=number(hours_of(doc)),
		hours_word=few_or_many(hours_of(doc), "ساعات", "ساعة"),
	)


def hours_of(doc) -> float:
	return flt(doc.get("daily_hours")) or usual_hours()


def usual_hours() -> float:
	"""Standard Working Hours of HR Settings, or the eight hours of the law."""
	return flt(frappe.db.get_single_value("HR Settings", "standard_working_hours")) or ksa_law.DAILY_HOURS


def leave_of(emp, terms, on):
	settings = get_settings()
	if terms.leave_category:
		days = to_entitlement(frappe.get_cached_doc("KSA Leave Category", terms.leave_category), on)
	else:
		days = calc.entitlement_on(on, None, settings.rules)
	since = emp.get("ksa_service_start_date") or emp.date_of_joining
	more = days.threshold_years and days.days_after != days.days_before
	if more and calc.completed_years(getdate(since), on) >= days.threshold_years:
		more = False
		first = days.days_after
	else:
		first = days.days_before if more else days.days_after
	kind = frappe.get_cached_doc(SETTINGS).annual_leave_type
	return frappe._dict(
		days=number(first),
		later=number(days.days_after) if more else None,
		years=days.threshold_years if more else None,
		# holidays inside the leave count as leave, or they don't
		calendar=not kind or cint(frappe.db.get_value("Leave Type", kind, "include_holiday")),
	)


# --------------------------------------------------------------------------- the wage and the rest


def wage_of(doc, terms):
	"""The monthly wage of the unified form: basic, housing, transport, the other allowances, and the
	net after the employee's share of the social insurance. Other deductions are no part of a contract."""
	out = frappe._dict(rows=[], others=[], total=0, gosi=0, rate=0, net=0, problem="")
	if not terms.salary_structure:
		return out
	x = figures(
		frappe._dict(
			employee=doc.employee,
			person=doc.get("person"),
			company=doc.company,
			start_date=doc.start_date,
			effective_from=doc.effective_from,
			id_number=doc.id_number,
			salary_structure=terms.salary_structure,
			base=terms.base,
			variable=terms.variable,
			salary_amounts=[frappe._dict(amount_field=r.get("amount_field"), amount=r.get("amount")) for r in terms.salary_amounts or []],
		)
	)
	if x.error or not x.gross:
		out.problem = x.error
		return out
	kinds = frappe._dict(basic=0, housing=0, transport=0)
	for r in x.earnings:
		if r.outside or not r.amount:
			continue
		kind = kind_of(r.component)
		if kind:
			kinds[kind] += r.amount
		else:
			out.others.append((*both(r.component), money(r.amount)))
			out.total += r.amount
	other = out.total
	out.total += sum(kinds.values())
	share = next((r for r in x.deductions if r.gosi or (is_gosi(r.component) and not (r.outside or r.later))), None)
	out.gosi = flt(share.amount) if share else 0
	out.rate = number(x.gosi.employee_rate) if out.gosi and x.gosi.employee_rate else None
	out.net = out.total - out.gosi
	currency = x.structure.currency or "SAR"
	out.update(
		basic=kinds.basic,
		housing=kinds.housing,
		transport=kinds.transport,
		other=other,
		currency=currency,
		total_words=in_words(out.total, currency),
		net_words=in_words(out.net, currency),
		payday=cint(frappe.db.get_single_value(SETTINGS, "payday")),
	)
	return out


def kind_of(component) -> str:
	name = component.casefold()
	for kind, words in (("housing", HOUSING_WORDS), ("transport", TRANSPORT_WORDS), ("basic", BASIC_WORDS)):
		if any(w in name for w in words):
			return kind
	return ""


def is_gosi(component) -> bool:
	"""The employee's share when it comes from the salary structure."""
	chosen = frappe.get_cached_doc(SETTINGS).gosi_component
	name = component.casefold()
	return component == chosen or "gosi" in name or "social insurance" in name or "تأمينات" in name or "تامينات" in name


def tickets_of(terms, on) -> list:
	"""The travel tickets, as a benefit in kind."""
	if terms.tickets_for not in (FAMILY, ALONE) or not terms.ticket_policy:
		return []
	policy = frappe.get_cached_doc("KSA Ticket Policy", terms.ticket_policy)
	people = covered(now.family_rows(terms.family), policy, on) if terms.tickets_for == FAMILY else []
	names = [p["traveller_name"] for p in people if p["traveller_name"]]
	arabic, english, due = ticket_words(policy, terms.ticket_destination)
	arabic, english = f"{arabic} للطرف الثاني", f"{english} for the Second Party"
	if people:
		arabic += f" و({len(people)}) من أفراد أسرته" + (f": {'، '.join(names)}" if names else "")
		english += f" and ({len(people)}) family member{'s' if len(people) > 1 else ''}" + (f": {', '.join(names)}" if names else "")
	return [frappe._dict(ar=arabic, en=english, due_ar=due[0], due_en=due[1])]


def ticket_words(policy, to):
	"""The tickets of a policy in Arabic and in English, and how often they are due."""
	seat = CLASSES.get(policy.travel_class or "Economy", CLASSES["Economy"])
	years = cint(policy.cycle_years) or 1
	due = ("سنوياً", "Annually") if years == 1 else ("كل سنتين", "Every 2 years") if years == 2 else (f"كل ({years}) سنوات", f"Every {years} years")
	city = place(to)
	return (
		f"تذاكر سفر ذهاباً وإياباً على {seat[0]}" + (f" إلى {city[0]}" if to else ""),
		f"Round-trip air tickets in {seat[1]}" + (f" to {city[1]}" if to else ""),
		due,
	)


def place(destination):
	"""The city of a ticket, in Arabic and in English."""
	other = destination and frappe.get_cached_value(DESTINATION, destination, OTHER_NAME[DESTINATION])
	return sides(destination, other) if other else both(destination)


def others_of(doc) -> list:
	"""What HR typed, one benefit in each line; Arabic and English may be written with | between them."""
	out = []
	for line in (doc.get("other_benefits") or "").splitlines():
		texts = [t.strip() for t in line.split("|") if t.strip()]
		if texts:
			arabic, english = sides(*texts)
			out.append(frappe._dict(ar=arabic, en=english, due_ar="طوال مدة العقد", due_en="During the contract"))
	return out


# ----------------------------------------------------------------------- the screen of the contract


def starting_values(company_name, previous=None) -> dict:
	"""What a new contract prints unless HR changes it: as in the last contract, or as in the settings."""
	last = frappe.get_cached_doc(CONTRACT, previous) if previous else frappe._dict()
	details = company_of(company_name) if company_name else frappe._dict()
	return {
		"work_city": last.get("work_city") or details.city,
		"daily_hours": flt(last.get("daily_hours")) or usual_hours(),
		"renews": cint(last.get("renews")),
		"renewal_notice_days": cint(last.get("renewal_notice_days")),
		"other_benefits": last.get("other_benefits"),
		"extra_terms": [term(r) for r in last.get("extra_terms") or []] or [term(r) for r in saved_terms() if r.for_new],
	}


def saved_terms() -> list:
	return frappe.get_cached_doc(SETTINGS).get("contract_terms") or []


def term(row) -> dict:
	return {f: row.get(f) for f in TERM}


def state(doc) -> dict:
	"""The box over the printed part: what the paper still needs and who can fill it here."""
	f = facts(doc)
	return {
		"missing": [describe(*pair) for pair in missing(f)],
		"wishes": [describe(*pair) for pair in wishes(f, (EMPLOYEE, "ksa_other_name"), f.person.names)],
		"notes": work_notes(f, doc) + pdf_notes(doc.doctype),
		"can_fill": {EMPLOYEE: frappe.has_permission(EMPLOYEE, "write", doc.employee), **can_fill()},
		"designation": f.designation,
		"destination": f.destination,
		"email": f.person.email,
	}


def wishes(f, field, names) -> list:
	"""Printed too, but the paper can do without them. An Arabic name stands on both sides of the paper: it
	is right, and an English one beside it would be better. ``field`` holds the other name of the person."""
	known = ((field, names), ((DESIGNATION, OTHER_NAME[DESIGNATION]), f.title), ((COMPANY, "name_en"), f.company.names))
	out = [pair for pair, (ar, en) in known if ar == en and is_arabic(ar)]
	if f.destination:
		ar, en = place(f.destination)
		out += [(DESTINATION, OTHER_NAME[DESTINATION])] if ar == en else []
	return out


def can_fill() -> dict:
	"""What this user may write from the dialog, by DocType."""
	return {**{doctype: frappe.has_permission(doctype, "write") for doctype in OTHER_NAME}, COMPANY: company.can_fill()}


def work_notes(f, doc) -> list:
	notes = []
	if f.wage.problem:
		notes.append(_("The salary can't be calculated") + ": " + f.wage.problem)
	if f.wage.total and not f.wage.gosi and SAUDI in (f.group, f.person and f.person.group):
		notes.append(
			_("A Saudi pays a share of the social insurance (GOSI), and this salary has no deduction for it, so the paper doesn't mention it. Set it in {0} › {1}.").format(
				_(SETTINGS), _("Insurance and Residency")
			)
		)
	if f.work.holidays and not f.work.rest:
		notes.append(
			_("The holiday list {0} has no weekly days off, so the days of work stay empty on the paper. Add them in the list: {1}, then {2}.").format(
				f.work.holidays, _("Weekly Off", context="Holiday List"), _("Add to Holidays", context="Holiday List")
			)
		)
	if hours_of(doc) > ksa_law.DAILY_HOURS:
		notes.append(
			_("More than {0} working hours a day: the hours above that are overtime (Article 98).").format(ksa_law.DAILY_HOURS)
		)
	return notes


def describe(doctype, field) -> dict:
	"""The field as the dialog shows it."""
	meta = frappe.get_meta(doctype)
	df = meta.get_field(field) or frappe._dict()
	return {
		"group": doctype,
		"field": field,
		"label": _(df.label or field, context=doctype),
		"fieldtype": df.fieldtype,
		"options": df.options,
		"description": _(df.description) if df.description else "",
	}


def fill(doc, values):
	"""What HR typed in the dialog goes to its own place: the employee, the company in the settings, or the
	designation and the destination. ``values`` by these DocTypes."""
	emp = frappe.get_doc(EMPLOYEE, doc.employee)
	if mine := values.get(EMPLOYEE):
		emp.update({f: v for f, v in mine.items() if f in FILLED_HERE and emp.meta.has_field(f)})
		if emp.get("iban") and not emp.salary_mode:
			emp.salary_mode = "Bank"  # ERPNext shows the bank and the IBAN only then
		emp.save()
	fill_shared(doc.company, {DESIGNATION: doc.designation or emp.designation, DESTINATION: terms_of(doc).ticket_destination}, values)


def fill_shared(company_name, names, values):
	"""What all contracts and offers print: the company, and the names in the other language."""
	for doctype, field in OTHER_NAME.items():
		other = (values.get(doctype) or {}).get(field)
		if other and names.get(doctype):
			named = frappe.get_doc(doctype, names[doctype])
			named.set(field, other)
			named.save()
	if values.get(COMPANY):
		company.fill(company_name, values[COMPANY])


def check_printed(doc):
	"""Before saving a contract: its own printed fields."""
	if not doc.renews or not doc.end_date:
		doc.renews = doc.renewal_notice_days = 0
	else:
		doc.renewal_notice_days = cint(doc.renewal_notice_days) or ksa_law.NOTICE_BY_COMPANY
		if doc.start_date and last_day_to_refuse(doc.end_date, doc.renewal_notice_days) <= getdate(doc.start_date):
			frappe.throw(_("Notice Before It Renews (Days) is longer than the contract itself."))
	if not 0 <= flt(doc.daily_hours) <= 24:
		frappe.throw(_("Working Hours per Day must be between 0 and 24"))


def keep_the_signed_one(doc):
	"""After both signed, the paper stays as it was signed."""
	before = doc.get_doc_before_save()
	if not before or not before.signed_copy or not doc.signed_copy:
		return
	same = [term(r) for r in before.extra_terms] == [term(r) for r in doc.extra_terms]
	if not same or any(doc.has_value_changed(f) for f in PRINTED):
		frappe.throw(
			_("The signed copy is attached, so what is printed on it can't change. Use Change Terms, or remove the signed copy first."),
			title=_("Contract Is Signed"),
		)
