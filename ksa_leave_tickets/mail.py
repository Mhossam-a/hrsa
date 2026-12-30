"""The emails of the app: the alerts before a contract, a probation or a document ends. The sender is
chosen in KSA HR Settings, tab Email; without a choice it is the site's default outgoing account."""

import frappe
from frappe import _
from frappe.utils import escape_html, validate_email_address

SETTINGS = "KSA HR Settings"
ACCOUNT = "Email Account"


def sender():
	"""The chosen account as "Name <address>", or None for the default one. An account that was
	deleted or no longer sends counts as not chosen, so the alerts still go out."""
	name = frappe.db.get_single_value(SETTINGS, "alert_email_account")
	account = name and frappe.db.get_value(ACCOUNT, {"name": name, "enable_outgoing": 1}, ["name", "email_id"], as_dict=True)
	return frappe.utils.formataddr((account.name, account.email_id)) if account else None


def default_sender():
	"""The address of the site's default outgoing account."""
	default = frappe.db.get_value(ACCOUNT, {"enable_outgoing": 1, "default_outgoing": 1}, "email_id")
	return default or (frappe.conf.get("mail_server") and frappe.conf.get("mail_login"))


def can_send() -> bool:
	return bool(sender() or default_sender())


def address(user):
	"""None for Administrator and others whose record has no real address."""
	return validate_email_address(frappe.db.get_value("User", user, "email") or "") or None


def send(user, subject, message, error):
	"""An alert to one user. A failure is logged as ``error``: the alert inside the system is there."""
	to = address(user)
	if not to:
		return
	try:
		frappe.sendmail(recipients=[to], sender=sender(), subject=subject, message=message)
	except Exception:
		frappe.clear_last_message()
		frappe.log_error(title=error)


# --------------------------------------------------------------------------------- the settings


def _can_edit():
	frappe.has_permission(SETTINGS, "write", throw=True)
	frappe.only_for(("HR Manager", "System Manager"))


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def outgoing_accounts(doctype, txt, searchfield, start, page_len, filters):
	"""Names and addresses only: HR Managers have no access to the Email Accounts themselves."""
	_can_edit()
	return frappe.get_all(
		ACCOUNT,
		filters={"enable_outgoing": 1},
		or_filters={"name": ("like", f"%{txt}%"), "email_id": ("like", f"%{txt}%")},
		fields=["name", "email_id"],
		order_by="default_outgoing desc, name",
		limit_start=start,
		limit_page_length=page_len,
		as_list=True,
	)


@frappe.whitelist()
def status():
	"""Who sends the alerts now, and who gets them."""
	from ksa_leave_tickets.contracts.daily import hr_managers

	_can_edit()
	chosen = frappe.db.get_single_value(SETTINGS, "alert_email_account")
	return {
		"sender": sender(),
		"stopped": chosen if chosen and not sender() else None,
		"default": default_sender(),
		"accounts": frappe.db.count(ACCOUNT, {"enable_outgoing": 1}),
		"recipients": sorted({a for a in map(address, hr_managers()) if a}),
	}


@frappe.whitelist(methods=["POST"])
def send_test():
	"""One email now to whoever pressed the button; an error of the mail server is shown as it is."""
	_can_edit()
	to = address(frappe.session.user)
	if not to:
		frappe.throw(_("Your user has no email address."))
	try:
		frappe.sendmail(
			recipients=[to],
			sender=sender(),
			subject=_("Test email from KSA HR Settings"),
			message=f"<p>{_('The alerts of contracts and residency documents will arrive from this address.')}</p>",
			now=True,
		)
	except Exception as e:
		frappe.clear_messages()
		frappe.log_error(title="KSA HR Settings: the test email was not sent")
		frappe.throw(
			_("The email was not sent. The mail server said: {0}").format(escape_html(frappe.utils.strip_html(str(e)))[:300]),
			title=_("Not Sent"),
		)
	return to
