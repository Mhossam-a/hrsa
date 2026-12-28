"""Once a day: the statuses, what was waiting for its date, the other leaves of the next year, and the
alerts before a contract or a probation ends."""

import frappe
from frappe import _
from frappe.utils import add_days, cint, date_diff, getdate, today

from ksa_leave_tickets import mail
from ksa_leave_tickets.contracts import CONTRACT, DONE, FIXED, last_day_to_refuse
from ksa_leave_tickets.contracts.apply import apply_waiting, created
from ksa_leave_tickets.contracts.current import next_contract
from ksa_leave_tickets.contracts.plan import check_policy, day, until
from ksa_leave_tickets.language import speaking
from ksa_leave_tickets.leaves import policy
from ksa_leave_tickets.leaves.sick import comma_list

SETTINGS = "KSA HR Settings"
REPORT = "KSA Employment Contracts"
ONE_BY_ONE = 5  # more than this in a day: one message with the report instead
NEXT_YEAR_DAYS = 30  # the other leaves of the next year are added this long before it starts
LAST_CALL_DAYS = 7  # HR is told of what could not be added from this long before, then once a week
DECIDE_DAYS = 30  # a contract that renews by itself: HR hears of it this long before the last day to refuse


def run():
	for job in (update_statuses, apply_due, renew_leaves, send_alerts):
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
	if doc.contract_type == FIXED and doc.end_date and getdate(doc.end_date) < on and not cint(doc.get("renews")):
		return "Ended"
	return "Active"


def refresh(name):
	doc = frappe.db.get_value(
		CONTRACT,
		name,
		["name", "docstatus", "employee", "contract_type", "start_date", "end_date", "renews", "effective_from", "status"],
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


# --------------------------------------------------------------- the other leaves, every year


def renew_leaves():
	"""The Leave Policy of a contract is given again before each leave year. What HR did by hand since
	then stays: another policy, or an assignment of the new year that HR cancelled."""
	failed = {}
	for old in policy.ending(NEXT_YEAR_DAYS):
		start = getdate(add_days(old.effective_to, 1))
		contract = contract_on(old.employee, start)
		if not contract or policy_in(contract.name) != old.leave_policy or cancelled_by_hand(contract, start):
			continue
		frappe.db.savepoint("ksa_leaves")
		try:
			give_again(contract, old, start)
		except Exception as e:
			frappe.db.rollback(save_point="ksa_leaves")
			frappe.clear_last_message()
			told = contract.leaves_alert_on
			if date_diff(start, today()) <= LAST_CALL_DAYS and (not told or date_diff(today(), told) >= LAST_CALL_DAYS):
				frappe.log_error(title=f"KSA contract {contract.name}: the other leaves could not be added")
				failed[contract.name] = (start, frappe.utils.strip_html(str(e))[:200])
	notify(
		list(failed),
		lambda c: _("The other leaves of {0} could not be added for the year from {1}: {2}").format(
			c.employee_name, day(failed[c.name][0]), failed[c.name][1]
		),
		lambda n: _("The other leaves of {0} employees could not be added for the new year").format(n),
	)
	mark(failed, "leaves_alert_on")


def contract_on(employee, on):
	"""The contract that is in force on a date."""
	for name in frappe.get_all(CONTRACT, {"employee": employee, "docstatus": 1}, pluck="name", order_by="effective_from desc"):
		doc = frappe.get_doc(CONTRACT, name)
		if status_of(doc, on) == "Active":
			return doc if frappe.db.get_value("Employee", employee, "status") != "Left" else None
	return None


def policy_in(name):
	"""The Leave Policy of a contract, or of the one it follows when it left this part empty."""
	while name:
		leave_policy, name = frappe.db.get_value(CONTRACT, name, ["leave_policy", "previous_contract"])
		if leave_policy:
			return leave_policy
	return None


def cancelled_by_hand(contract, start):
	return any(
		row.part == "policy"
		and row.result == DONE
		and getdate(row.from_date) >= start
		and frappe.db.get_value(policy.ASSIGNMENT, row.reference_name, "docstatus") != 1
		for row in contract.changes
	)


def give_again(contract, old, start):
	emp = frappe.get_doc("Employee", contract.employee)
	contract.leave_policy = old.leave_policy  # it may be written only in an earlier contract
	time = policy.term(emp, old.leave_policy, start)
	found = frappe._dict(problems=[], notes=[])
	check_policy(contract, emp, time, found)
	if time.after:
		found.problems.append(until(time.after.what, time.after.end))
	if found.problems:
		frappe.throw(comma_list(found.problems))
	new = policy.assign(contract.employee, contract.company, old.leave_policy, time.start, time.end, old.carry_forward)
	title = policy.title(old.leave_policy)
	entry = contract.append(
		"changes",
		{
			"part": "policy",
			"item": _("Other Leaves"),
			"old_text": until(title, old.effective_to),
			"new_text": title,
			"from_date": time.start,
			"result": DONE,
		},
	)
	entry.docstatus = contract.docstatus
	created(entry, new)  # so that cancelling the contract takes this year back too
	entry.db_insert()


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
		tell_of_renewals(days)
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


def tell_of_renewals(days):
	"""Contracts that renew by themselves: once while HR can still refuse, and once after the new term
	began, because writing it down is left to HR."""
	soon, begun = [], []
	for r in running(contract_type=FIXED, renews=1):
		if next_contract(r.name):
			continue
		end, told = getdate(r.end_date), r.end_alert_on and getdate(r.end_alert_on)
		if end < getdate(today()):
			if not told or told <= end:
				begun.append(r.name)
		elif not told and getdate(today()) >= min(
			getdate(add_days(last_day_to_refuse(end, r.renewal_notice_days), -DECIDE_DAYS)), getdate(add_days(end, -days))
		):
			soon.append(r.name)
	notify(soon, renewal_text, lambda n: _("{0} contracts will renew by themselves").format(n))
	notify(
		begun,
		lambda c: _("The contract of {0} renewed by itself on {1}. Press Renew on it to write down the new term.").format(
			c.employee_name, day(add_days(c.end_date, 1))
		),
		lambda n: _("{0} contracts renewed by themselves").format(n),
	)
	mark(soon + begun, "end_alert_on")


def renewal_text(c):
	refuse = last_day_to_refuse(c.end_date, c.renewal_notice_days)
	if refuse < getdate(today()):
		return _("The contract of {0} renews by itself on {1}. The last day to refuse was {2}.").format(
			c.employee_name, day(add_days(c.end_date, 1)), day(refuse)
		)
	return _("The contract of {0} renews by itself on {1}. If you don't want that, tell the employee in writing by {2}.").format(
		c.employee_name, day(add_days(c.end_date, 1)), day(refuse)
	)


def running(**filters):
	"""Submitted contracts of employees who are still working, without the replaced ones."""
	rows = frappe.get_all(
		CONTRACT,
		filters={"docstatus": 1, "status": ("in", ["Active", "Not Started"]), **filters},
		fields=[
			"name", "employee", "employee_name", "company", "end_date", "renewal_notice_days", "probation_end", "end_alert_on",
			"probation_alert_on",
		],
		order_by="end_date",
	)
	working = set(frappe.get_all("Employee", {"name": ("in", [r.employee for r in rows] or [""]), "status": ("!=", "Left")}, pluck="name"))
	return [r for r in rows if r.employee in working]


def ending(days, not_alerted=False):
	"""Fixed terms that end within ``days``, don't renew by themselves, and nobody renewed or changed yet."""
	rows = running(contract_type=FIXED, renews=0, end_date=("between", [today(), add_days(today(), days)]))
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
		with speaking(frappe.db.get_value("User", user, "language") or frappe.local.lang):
			lines = [one(d) for d in mine]
			if len(mine) > ONE_BY_ONE and many:
				add_log(user, many(len(mine)), link=f"/app/query-report/{REPORT}")
			else:
				for d, text in zip(mine, lines, strict=True):
					add_log(user, text, d)
			if by_email:
				send_email(user, many(len(mine)) if many and len(mine) > 1 else lines[0], mine, lines)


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
	mail.send(user, subject, f"<ul>{items}</ul>", error="KSA contracts: the alert email was not sent")
