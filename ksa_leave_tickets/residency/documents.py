"""Every followed document of the employees and their families, with its state on a day."""

import frappe
from frappe import _
from frappe.utils import cint, date_diff, getdate, today

from ksa_leave_tickets.insurance import NON_SAUDI
from ksa_leave_tickets.residency import DOCUMENTS, EXPIRED, IQAMA, MISSING, SOON, STATES, VALID

SETTINGS = "KSA HR Settings"
TOLD = "ksa_documents_told"  # on the Employee: what the alerts said, and when


def followed() -> dict:
	"""{document: days before the alert}; a document with 0 days is not followed."""
	settings = frappe.get_cached_doc(SETTINGS)
	return {name: cint(settings.get(about["days"])) for name, about in DOCUMENTS.items() if cint(settings.get(about["days"])) > 0}


def employee_fields():
	meta = frappe.get_meta("Employee")
	names = [f for about in DOCUMENTS.values() for f in (about["expiry"], about["number"]) if f]
	return [f for f in dict.fromkeys(names) if meta.has_field(f)]


def state_of(expiry, days, on=None):
	if not expiry:
		return MISSING
	left = date_diff(expiry, on or today())
	return EXPIRED if left < 0 else SOON if left <= days else VALID


def last_call() -> int:
	"""The days before the end when the second alert goes out: from there on, renewing can't wait."""
	return cint(frappe.get_cached_doc(SETTINGS).residency_last_call_days)


def of_employee(emp, on=None, days=None, family=None) -> list:
	"""``emp``: a row with ``employee_fields`` and the nationality group."""
	days = followed() if days is None else days
	on = getdate(on or today())
	resident = emp.get("ksa_nationality_group") == NON_SAUDI
	out = []

	def add(document, expiry, number, dependent=None):
		left = date_diff(expiry, on) if expiry else None
		state = state_of(expiry, days[document], on)
		out.append(
			frappe._dict(
				document=document,
				dependent=dependent,
				number=number,
				expiry=getdate(expiry) if expiry else None,
				days_left=left,
				state=state,
				urgent=cint(state == EXPIRED or (state == SOON and left <= last_call())),
			)
		)

	for document, about in DOCUMENTS.items():
		if document not in days:
			continue
		expiry = emp.get(about["expiry"])
		# a date that was entered is followed for anybody; an empty one is missing only where it is needed
		if expiry or resident or not about["residents"]:
			add(document, expiry, about["number"] and emp.get(about["number"]))
	if IQAMA in days:
		for person in family or []:
			if person.get("iqama_expiry"):
				add(IQAMA, person.iqama_expiry, person.id_number, person.dependent_name)
	return out


def collect(company=None, department=None, employee=None, on=None) -> list:
	"""One row for each document of every active employee the user may read."""
	conditions = {"status": ("in", ["Active", "Suspended"])}
	for key, value in (("company", company), ("department", department), ("name", employee)):
		if value:
			conditions[key] = value
	staff = frappe.get_list(
		"Employee",
		filters=conditions,
		fields=["name", "employee_name", "company", "department", "ksa_nationality_group", *employee_fields()],
		limit_page_length=0,
		order_by="employee_name",
	)
	family = {}
	for row in frappe.get_all(
		"KSA Employee Dependent",
		filters={"parenttype": "Employee", "parentfield": "ksa_dependents", "iqama_expiry": ("is", "set"), "parent": ("in", [s.name for s in staff] or [""])},
		fields=["parent", "dependent_name", "id_number", "iqama_expiry"],
	):
		family.setdefault(row.parent, []).append(row)
	days = followed()
	rows = []
	for emp in staff:
		for doc in of_employee(emp, on, days, family.get(emp.name)):
			doc.update(employee=emp.name, employee_name=emp.employee_name, company=emp.company, department=emp.department)
			rows.append(doc)
	rows.sort(key=lambda r: (r.expiry is None, r.expiry or getdate(today()), r.employee_name or ""))
	return rows


def counts(rows) -> dict:
	out = dict.fromkeys(STATES, 0)
	for r in rows:
		out[r.state] += 1
	return out


@frappe.whitelist()
def for_employee(employee: str):
	"""The table on the Employee form."""
	frappe.has_permission("Employee", "read", employee, throw=True)
	doc = frappe.get_doc("Employee", employee)
	out = []
	for r in of_employee(doc, family=doc.get("ksa_dependents")):
		about = {} if r.dependent else DOCUMENTS[r.document]  # the fields to fill in, for the form
		out.append(
			{
				**r,
				"label": _(r.document),
				"state_label": _(r.state),
				"expiry": r.expiry and str(r.expiry),
				"field": about.get("expiry"),
				"number_field": about.get("number") if r.document == IQAMA else None,  # the other numbers can wait
			}
		)
	return out


def check_dates(dates):
	"""``dates``: (label, date). A Hijri date typed as it is on the card counts as ended centuries ago."""
	for label, value in dates:
		if value and getdate(value).year < 1900:
			frappe.throw(_("{0}: {1} looks like a Hijri date. Enter the Gregorian date.").format(label, value))


def validate_employee(doc, method=None):
	before = doc.get_doc_before_save()
	old = {row.name: row for row in before.get("ksa_dependents") or []} if before else {}
	dates = [(_(name), doc.get(about["expiry"])) for name, about in DOCUMENTS.items() if doc.has_value_changed(about["expiry"])]
	for row in doc.get("ksa_dependents") or []:
		for field, label in (("iqama_expiry", _(IQAMA)), ("date_of_birth", _("Date of Birth"))):
			value = row.get(field)
			if value and str(value) != str((old.get(row.name) or {}).get(field)):
				dates.append((f"{label} ({row.dependent_name})", value))
	check_dates(dates)
	if before:  # written by the daily job: a form that was open since then would put an older one back
		doc.set(TOLD, before.get(TOLD))


def before_return(employee, return_date) -> list:
	"""Sentences about the documents that end before the employee is back from a trip."""
	if not return_date:
		return []
	fields = [f for f in ("ksa_iqama_expiry", "valid_upto") if frappe.get_meta("Employee").has_field(f)]
	emp = frappe.db.get_value("Employee", employee, fields, as_dict=True) or {}
	out = []
	for field, text in (
		("ksa_iqama_expiry", _("The Iqama ends on {0}, before the return on {1}. Renew it before the travel.")),
		("valid_upto", _("The passport ends on {0}, before the return on {1}. Renew it before the travel.")),
	):
		if emp.get(field) and getdate(emp.get(field)) <= getdate(return_date):
			out.append(text.format(frappe.format(emp.get(field), "Date"), frappe.format(return_date, "Date")))
	return out
