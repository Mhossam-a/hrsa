"""Journal Entry guards for the entries made by an EOSB Provision."""

import frappe
from frappe import _

from ksa_leave_tickets.ksa_end_of_service.setup import legacy_app_installed


def _provision(je):
	name = je.get("eosb_provision")
	if not name or legacy_app_installed():  # the old app runs the same checks until it is removed
		return None
	if not frappe.db.exists("EOSB Provision", name):
		return None
	return frappe.db.get_value("EOSB Provision", name, ["name", "docstatus"], as_dict=True)


def journal_entry_on_submit(doc, method=None):
	p = _provision(doc)
	if p and p.docstatus == 1:
		frappe.db.set_value("EOSB Provision", p.name, "status", "Posted", update_modified=False)


def journal_entry_before_cancel(doc, method=None):
	if doc.flags.get("from_eosb_provision"):
		return
	p = _provision(doc)
	if p and p.docstatus == 1:
		frappe.throw(
			_("This journal entry comes from {0}. Cancel the provision itself and it will cancel the entry").format(
				frappe.get_desk_link("EOSB Provision", p.name)
			)
		)


def journal_entry_on_trash(doc, method=None):
	if doc.flags.get("from_eosb_provision"):
		return
	p = _provision(doc)
	if p and p.docstatus == 1:
		frappe.throw(
			_("This journal entry comes from {0}. Cancel the provision itself instead of deleting the entry").format(
				frappe.get_desk_link("EOSB Provision", p.name)
			)
		)


def journal_entry_validate(doc, method=None):
	"""القيد اللي جاي من مخصص مينفعش تتعدل حساباته أو مبالغه يدوي (عشان المحجوز يفضل مطابق للـ GL).
	تقدر تغير البيان أو الـ Cost Center عادي."""
	if doc.flags.get("from_eosb_provision") or doc.is_new():
		return
	p = _provision(doc)
	if not p or p.docstatus != 1:
		return
	from ksa_leave_tickets.ksa_end_of_service.doctype.eosb_provision.eosb_provision import journal_entry_hash

	stored = frappe.db.get_value("EOSB Provision", p.name, "journal_entry_hash")
	if stored and stored != journal_entry_hash(doc):
		frappe.throw(
			_(
				"You cannot change the accounts or amounts of a journal entry that comes from {0}. To change it: cancel the provision, fix the settings, and create a new provision"
			).format(frappe.get_desk_link("EOSB Provision", p.name))
		)
