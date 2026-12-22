"""Once a day: the statuses, what was waiting for its date, and the alerts before a contract or a
probation ends."""

import frappe
from frappe import _
from frappe.utils import add_days, cint, date_diff, getdate, today

from ksa_leave_tickets.contracts import CONTRACT, FIXED
from ksa_leave_tickets.contracts.apply import apply_waiting
from ksa_leave_tickets.contracts.current import next_contract
from ksa_leave_tickets.contracts.plan import day

SETTINGS = "KSA HR Settings"
REPORT = "KSA Employment Contracts"
ONE_BY_ONE = 5  # more than this in a day: one message with the report instead


def run():
	for job in (update_statuses, apply_due, send_alerts):
		try:
			job()
			frappe.db.commit()  # nosemgrep
		except Exception:
			frappe.db.rollback()
			frappe.log_error(title=f"KSA contracts: {job.__name__}")


# ------------------------------------------------------------------------------------- status


def status_of(doc, on=None):
	on = getdate(on or today())
	if cint(doc.docstatus) != 1:
		return "Cancelled" if cint(doc.docstatus) == 2 else "Draft"
	after = next_contract(doc.name)
	if after and getdate(after.effective_from) <= on:
		return "Replaced"
	left = frappe.db.get_value("Employee", doc.employee, "relieving_date")
	if left and getdate(left) < on:
		return "Ended"
	if max(getdate(doc.start_date), getdate(doc.effective_from)) > on:
		return "Not Started"
	if doc.contract_type == FIXED and doc.end_date and getdate(doc.end_date) < on:
		return "Ended"
	return "Active"


def refresh(name):
	doc = frappe.db.get_value(
		CONTRACT,
		name,
		["name", "docstatus", "employee", "contract_type", "start_date", "end_date", "effective_from", "status"],
		as_dict=True,
	)
	status = status_of(doc)
	if status != doc.status:
		frappe.db.set_value(CONTRACT, name, "status", status, update_modified=False)
	return status


def update_statuses():
	for name in frappe.get_all(CONTRACT, filters={"docstatus": 1, "status": ("!=", "Replaced")}, pluck="name"):
		refresh(name)


# ------------------------------------------------------------------------------------ waiting


def apply_due():
	due = frappe.get_all(
		CONTRACT, filters={"docstatus": 1, "waiting_from": ("<=", today())}, pluck="name", order_by="waiting_from, creation"
	)
	for name in due:
		if not frappe.db.get_value(CONTRACT, name, "waiting_from"):
			continue  # an empty date also passes the filter on some versions
		frappe.db.savepoint("ksa_contract")
		try:
			apply_waiting(name)
		except Exception as e:
			frappe.db.rollback(save_point="ksa_contract")
			frappe.clear_last_message()
			frappe.log_error(title=f"KSA contract {name}: could not be applied")
			reason = frappe.utils.strip_html(str(e))[:200]
			notify(
				[name],
				lambda c, reason=reason: _("A part of contract {0} ({1}) could not be applied: {2}").format(
					c.name, c.employee_name, reason
				),
			)


# ------------------------------------------------------------------------------------- alerts


def send_alerts():
	days = cint(frappe.db.get_single_value(SETTINGS, "contract_alert_days"))
	if days:
		names = [c.name for c in ending(days, not_alerted=True)]
		notify(
			names,
			lambda c: _("The contract of {0} ends on {1} ({2} days left). Renew it, or plan the end of service.").format(
				c.employee_name, day(c.end_date), date_diff(c.end_date, today())
			),
			lambda n: _("{0} contracts end within {1} days").format(n, days),
		)
		mark(names, "end_alert_on")
	days = cint(frappe.db.get_single_value(SETTINGS, "probation_alert_days"))
	if days:
		names = [
			c.name
			for c in running(probation_days=(">", 0), probation_end=("between", [today(), add_days(today(), days)]))
			if not c.probation_alert_on
		]
		notify(
			names,
			lambda c: _("The probation of {0} ends on {1}. Confirm the employee, or end the contract before it.").format(
				c.employee_name, day(c.probation_end)
			),
			lambda n: _("{0} probations end within {1} days").format(n, days),
		)
		mark(names, "probation_alert_on")


def running(**filters):
	"""Submitted contracts of employees who are still working, without the replaced ones."""
	rows = frappe.get_all(
		CONTRACT,
		filters={"docstatus": 1, "status": ("in", ["Active", "Not Started"]), **filters},
		fields=["name", "employee", "employee_name", "company", "end_date", "probation_end", "end_alert_on", "probation_alert_on"],
		order_by="end_date",
	)
	working = set(frappe.get_all("Employee", {"name": ("in", [r.employee for r in rows] or [""]), "status": ("!=", "Left")}, pluck="name"))
	return [r for r in rows if r.employee in working]


def ending(days, not_alerted=False):
	"""Fixed terms that end within ``days`` and nobody renewed or changed yet."""
	rows = running(contract_type=FIXED, end_date=("between", [today(), add_days(today(), days)]))
	return [r for r in rows if not (not_alerted and r.end_alert_on) and not next_contract(r.name)]


def mark(names, field):
	for name in names:
		frappe.db.set_value(CONTRACT, name, field, today(), update_modified=False)


def hr_managers():
	users = frappe.get_all("Has Role", {"role": "HR Manager", "parenttype": "User"}, pluck="parent", distinct=True)
	return frappe.get_all("User", {"name": ("in", users or [""]), "enabled": 1, "user_type": "System User"}, pluck="name")


def notify(names, one, many=None):
	"""An alert to every HR Manager who can open the contract; by email too when the setting is on."""
	if not names:
		return
	by_email = cint(frappe.db.get_single_value(SETTINGS, "contract_alert_email"))
	docs = [frappe.get_doc(CONTRACT, name) for name in names]
	for user in hr_managers():
		mine = [d for d in docs if frappe.has_permission(CONTRACT, "read", d, user=user)]
		if not mine:
			continue
		lang = frappe.db.get_value("User", user, "language")
		before = frappe.local.lang
		if lang:
			frappe.local.lang = lang
		try:
			lines = [one(d) for d in mine]
			if len(mine) > ONE_BY_ONE and many:
				add_log(user, many(len(mine)), link=f"/app/query-report/{REPORT}")
			else:
				for d, text in zip(mine, lines, strict=True):
					add_log(user, text, d)
			if by_email:
				send_email(user, many(len(mine)) if many and len(mine) > 1 else lines[0], mine, lines)
		finally:
			frappe.local.lang = before


def add_log(user, subject, doc=None, link=None):
	log = frappe.new_doc("Notification Log")
	log.update(
		{
			"subject": subject,
			"for_user": user,
			"type": "Alert",
			"document_type": CONTRACT if doc else None,
			"document_name": doc.name if doc else None,
			"link": link,
		}
	)
	log.insert(ignore_permissions=True)


def send_email(user, subject, docs, lines):
	items = "".join(
		f'<li><a href="{frappe.utils.get_url_to_form(CONTRACT, d.name)}">{d.name}</a>: {frappe.utils.escape_html(text)}</li>'
		for d, text in zip(docs, lines, strict=True)
	)
	try:
		frappe.sendmail(recipients=[user], subject=subject, message=f"<ul>{items}</ul>")
	except Exception:  # no outgoing email account: the alert inside the system is already there
		frappe.clear_last_message()
		frappe.log_error(title="KSA contracts: the alert email was not sent")
