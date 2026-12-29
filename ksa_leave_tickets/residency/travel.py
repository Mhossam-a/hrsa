"""Before a trip: everybody who travels needs an Iqama and a passport that last until the return, and the exit
and re-entry visa needs a passport with some months left. A ticket request says who has to renew first, on the
desk and on the phone. It never stops the request."""

import frappe
from frappe import _
from frappe.utils import cint, date_diff, escape_html, formatdate, getdate, today

from ksa_leave_tickets.insurance import GCC, NON_SAUDI
from ksa_leave_tickets.insurance.employee import group_from_id
from ksa_leave_tickets.language import speaking
from ksa_leave_tickets.residency import DOCUMENTS, FAMILY, FAMILY_DOCUMENTS, IQAMA, PASSPORT, VISA_DAYS
from ksa_leave_tickets.residency.documents import SETTINGS, employee_fields, family_fields, followed
from ksa_leave_tickets.tickets.entitlements import REQUEST, person_key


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
	missing = [p for p in papers if not p.expiry]
	short = []
	for p in papers:
		text = p.expiry and too_short(p, on, goes, back, written)
		if text:
			short.append((p, text))
	notes = []
	if missing:
		names = {}
		for p in missing:
			names.setdefault(p.document, []).append(p.who)
		names = _(", ").join(f"{_(document)} ({_(', ').join(who)})" for document, who in names.items())
		notes.append(_("Not checked, because no date is entered: {0}.").format(names))
	if len(papers) > len(missing) and not back and not request.get("__islocal"):
		notes.append(_("Without a return date, it is not known whether the documents last until the return."))
	if not short and not notes:
		return None
	urgent = any(p.expiry < on for p, _text in short) or bool(short and goes and goes < on)
	return {
		"color": "red" if urgent else "orange" if short else "blue",
		"title": (_("Renew now:") if urgent else _("Renew before the travel:")) if short else None,
		"lines": [{"text": text, "document": p.document, "dependent": p.dependent} for p, text in short],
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
		fields=["relation", "dependent_name", *family_fields()],
	)
	family = {person_key(r.relation, r.dependent_name): r for r in rows}
	days = followed()
	out = []

	def add(who, document, expiry, group, field, dependent=None):
		if expiry or (group == NON_SAUDI and document in days):
			paper = {"who": who, "document": document, "expiry": getdate(expiry) if expiry else None, "group": group}
			out.append(frappe._dict(paper, field=field, dependent=dependent))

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
			for document, about in FAMILY_DOCUMENTS.items():
				add(who, document, row.get(about["expiry"]), group, FAMILY, row.dependent_name)
	return out


def too_short(paper, on, goes, back, written) -> str | None:
	"""The sentence about a document that has to be renewed first; None when it lasts long enough."""
	iqama, ends = paper.document == IQAMA, written(paper.expiry)
	if paper.expiry < on:
		text = _("The Iqama of {0} ended on {1}.") if iqama else _("The passport of {0} ended on {1}.")
		return text.format(paper.who, ends)
	if back and paper.expiry <= back:
		text = _("The Iqama of {0} ends on {1}, and the return is on {2}.") if iqama else _("The passport of {0} ends on {1}, and the return is on {2}.")
		return text.format(paper.who, ends, written(back))
	if not goes or goes < on:  # whoever left already has the visa
		return None
	if paper.expiry <= goes:  # a request without a return date
		text = _("The Iqama of {0} ends on {1}, and the travel is on {2}.") if iqama else _("The passport of {0} ends on {1}, and the travel is on {2}.")
		return text.format(paper.who, ends, written(goes))
	left, needs = date_diff(paper.expiry, goes), cint(frappe.get_cached_doc(SETTINGS).passport_travel_days)
	if iqama or paper.group == GCC or left > needs:
		return None
	visa = paper.group == NON_SAUDI and needs == VISA_DAYS
	text = (
		_("The passport of {0} ends on {1}, {2} days after the travel. The exit and re-entry visa needs more than {3} days.")
		if visa
		else _("The passport of {0} ends on {1}, {2} days after the travel. The travel needs more than {3} days.")
	)
	return text.format(paper.who, ends, left, needs)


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
