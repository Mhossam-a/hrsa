"""Before a trip: everybody who travels needs an Iqama that lasts until the return, and the employee a passport
too. A ticket request says who has to renew first, on the desk and on the phone. It never stops the request."""

import frappe
from frappe import _
from frappe.utils import escape_html, formatdate, getdate, today

from ksa_leave_tickets.insurance import NON_SAUDI
from ksa_leave_tickets.insurance.employee import group_from_id
from ksa_leave_tickets.language import speaking
from ksa_leave_tickets.residency import DOCUMENTS, IQAMA, PASSPORT
from ksa_leave_tickets.residency.documents import employee_fields, followed
from ksa_leave_tickets.tickets.entitlements import REQUEST, person_key

FAMILY = "ksa_dependents"  # the family members on the Employee


def on_desk(day) -> str:
	return frappe.format(day, "Date")


def before_trip(request, written=on_desk) -> dict | None:
	"""What a ticket request says about the documents of its travellers. It may not be saved yet.

	``lines``: what to renew, ``notes``: what could not be checked, ``enter``: where the first missing date goes."""
	on = getdate(today())
	goes, back = (getdate(day) if day else None for day in (request.travel_date, request.return_date))
	if request.settlement != "Company Booking" or request.status in ("Rejected", "Cancelled") or (back and back < on):
		return None
	papers = needed(request.employee, request.travellers)
	short = [p for p in papers if p.expiry and (p.expiry < on or (back and p.expiry <= back))]
	missing = [p for p in papers if not p.expiry]
	notes = []
	if missing:
		names = _(", ").join(f"{_(p.document)} ({p.who})" for p in missing)
		notes.append(_("Not checked, because no date is entered: {0}.").format(names))
	if len(papers) > len(missing) and not back and not request.get("__islocal"):
		notes.append(_("Without a return date, it is not known whether the documents last until the return."))
	if not short and not notes:
		return None
	urgent = any(p.expiry < on for p in short) or bool(short and goes and goes < on)
	return {
		"color": "red" if urgent else "orange" if short else "blue",
		"title": (_("Renew now:") if urgent else _("Renew before the travel:")) if short else None,
		"lines": [{"text": sentence(p, on, back, written), "document": p.document, "dependent": p.dependent} for p in short],
		"notes": notes,
		"enter": missing[0].field if missing else None,
	}


def needed(employee, travellers) -> list:
	"""The documents the travellers come back with. One without a date is there only for whoever needs it,
	and not when KSA HR Settings doesn't follow it."""
	emp = frappe.db.get_value("Employee", employee, ["ksa_nationality_group", *employee_fields()], as_dict=True) or frappe._dict()
	rows = frappe.get_all(
		"KSA Employee Dependent",
		filters={"parenttype": "Employee", "parentfield": FAMILY, "parent": employee},
		fields=["relation", "dependent_name", "id_number", "iqama_expiry"],
	)
	family = {person_key(r.relation, r.dependent_name): r for r in rows}
	days = followed()
	out = []

	def add(who, document, expiry, group, field, dependent=None):
		if expiry or (group == NON_SAUDI and document in days):
			paper = {"who": who, "document": document, "expiry": getdate(expiry) if expiry else None, "field": field, "dependent": dependent}
			out.append(frappe._dict(paper))

	for person in travellers or []:
		who = person.traveller_name
		if person.traveller_type == "Employee":
			for document in (IQAMA, PASSPORT):
				field = DOCUMENTS[document]["expiry"]
				add(who, document, emp.get(field), emp.ksa_nationality_group, field)
		else:
			row = family.get(person_key(person.traveller_type, who)) or frappe._dict()
			# the wife of a Saudi may have an Iqama, and the wife of a resident may be a Saudi
			group = group_from_id(row.id_number) or emp.ksa_nationality_group
			add(who, IQAMA, row.iqama_expiry, group, FAMILY, row.dependent_name)
	return out


def sentence(paper, on, back, written) -> str:
	iqama = paper.document == IQAMA
	if paper.expiry < on:
		text = _("The Iqama of {0} ended on {1}.") if iqama else _("The passport of {0} ended on {1}.")
	else:
		text = _("The Iqama of {0} ends on {1}, and the return is on {2}.") if iqama else _("The passport of {0} ends on {1}, and the return is on {2}.")
	return text.format(paper.who, written(paper.expiry), written(back or on))


def warn(request):
	"""When the request is saved or approved, also from the list, where nobody sees the box of the form."""
	about = before_trip(request)
	if about and about["lines"]:
		text = "<br>".join(escape_html(t) for t in (about["title"], *(line["text"] for line in about["lines"])))
		frappe.msgprint(text, indicator=about["color"], alert=True)


def on_phone(doc, lang=None) -> dict | None:
	"""The same, for the mobile app, in its language."""
	if doc.doctype != REQUEST:
		return None
	with speaking(lang or frappe.local.lang):
		about = before_trip(doc, written=lambda day: formatdate(day, "d MMMM yyyy"))  # as the other dates there
	return about and {"color": about["color"], "title": about["title"], "lines": [line["text"] for line in about["lines"]] + about["notes"]}
