"""Once a day: tells the HR managers which documents entered their alert period, are close to the end,
or ended. Each of the three is said once, also after days the scheduler did not run. What was said is
kept with each employee, so a date typed late (inside its alert period, or already ended) is told on
the next run, and a renewed document starts again."""

import json

import frappe
from frappe import _
from frappe.utils import add_days, cint, getdate, today

from ksa_leave_tickets import mail
from ksa_leave_tickets.contracts.daily import hr_managers
from ksa_leave_tickets.residency.documents import TOLD, collect, followed

SETTINGS = "KSA HR Settings"
REPORT = "KSA Residency and Documents"
ONE_BY_ONE = 5


def run():
	try:
		send()
		frappe.db.commit()  # nosemgrep
	except Exception:
		frappe.db.rollback()
		frappe.log_error(title="KSA residency: alerts")


def key(r) -> str:
	return f"{r.document}|{r.dependent}" if r.dependent else r.document


def remembered() -> dict:
	"""{employee: {document: [its expiry, the day HR was last told]}}"""
	rows = frappe.get_all("Employee", filters={TOLD: ("is", "set")}, fields=["name", TOLD])
	return {r.name: frappe.parse_json(r[TOLD]) for r in rows}


def remember(memory, told, on):
	for employee in {r.employee for r in told}:
		said = {**memory.get(employee, {}), **{key(r): [str(r.expiry), str(on)] for r in told if r.employee == employee}}
		frappe.db.set_value("Employee", employee, TOLD, json.dumps(said, ensure_ascii=False), update_modified=False)


def due(rows, memory, on, days, last_call):
	"""The documents that reached one of their three dates since HR was last told about them."""
	out = []
	for r in rows:
		if not r.expiry:
			continue
		expiry, said_on = memory.get(r.employee, {}).get(key(r)) or (None, None)
		since = getdate(said_on) if expiry == str(r.expiry) else None
		dates = [add_days(r.expiry, -days[r.document]), r.expiry]
		if last_call and last_call < days[r.document]:
			dates.append(add_days(r.expiry, -last_call))
		if any((since is None or getdate(d) > since) and getdate(d) <= on for d in dates):
			out.append(r)
	return out


def text(r):
	who = r.employee_name + (f" ({r.dependent})" if r.dependent else "")
	date = frappe.format(r.expiry, "Date")
	if r.days_left < 0:
		return _("{0} of {1} ended on {2}.").format(_(r.document), who, date)
	if r.days_left == 0:
		return _("{0} of {1} ends today ({2}).").format(_(r.document), who, date)
	return _("{0} of {1} ends on {2} ({3} days left).").format(_(r.document), who, date, r.days_left)


def send():
	settings = frappe.get_doc(SETTINGS)
	on = getdate(today())
	days = followed()
	memory, told = remembered(), []
	current = frappe.session.user
	try:
		for user in hr_managers():
			frappe.set_user(user)  # so everybody hears only about the employees they may open
			rows = due(collect(), memory, on, days, cint(settings.residency_last_call_days))
			if rows:
				tell(user, rows, cint(settings.residency_alert_email))
				told += rows
	finally:
		frappe.set_user(current)
	remember(memory, told, on)  # nobody heard about the others, so they stay due
	frappe.db.set_single_value(SETTINGS, "residency_alerted_on", on, update_modified=False)


def tell(user, rows, by_email):
	before = frappe.local.lang
	frappe.local.lang = frappe.db.get_value("User", user, "language") or before
	try:
		subject = _("{0} documents ended or end soon").format(len(rows))
		if len(rows) > ONE_BY_ONE:
			log(user, subject, link=f"/app/query-report/{REPORT}")
		else:
			for r in rows:
				log(user, text(r), employee=r.employee)
		if by_email:
			email(user, subject if len(rows) > 1 else text(rows[0]), rows)
	finally:
		frappe.local.lang = before


def log(user, subject, employee=None, link=None):
	doc = frappe.new_doc("Notification Log")
	doc.update(
		{
			"subject": subject,
			"for_user": user,
			"type": "Alert",
			"document_type": "Employee" if employee else None,
			"document_name": employee,
			"link": link,
		}
	)
	doc.insert(ignore_permissions=True)


def email(user, subject, rows):
	items = "".join(f"<li>{frappe.utils.escape_html(text(r))}</li>" for r in rows)
	url = frappe.utils.get_url(f"/app/query-report/{REPORT}")
	message = f'<ul>{items}</ul><p><a href="{url}">{_(REPORT)}</a></p>'
	mail.send(user, subject, message, error="KSA residency: the alert email was not sent")
