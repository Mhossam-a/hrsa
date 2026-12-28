"""After each migrate: the custom fields HRMS has taken over go away, and the offers of the company are
printed on the paper of this app, unless somebody chose another one."""

import frappe
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

from ksa_leave_tickets.offers import MODULE, OFFER
from ksa_leave_tickets.offers.fields import drop_standard_ones

FORMAT = "KSA Job Offer"


def after_migrate():
	if not frappe.db.exists("DocType", OFFER):
		return
	drop_standard_ones()
	print_ours()


def print_ours():
	"""The default of the print view and, in HRMS 16, of the field the offer is emailed with."""
	if frappe.db.exists("Print Format", {"doc_type": OFFER, "standard": "No", "disabled": 0}):
		return  # the company made its own
	field = "offer_letter_print_format"
	if not chosen(property="default_print_format") and not frappe.db.get_value("DocType", OFFER, "default_print_format"):
		setter(None, "default_print_format")
	if frappe.get_meta(OFFER).has_field(field) and not chosen(field_name=field, property="default"):
		setter(field, "default")


def chosen(**filters):
	return frappe.db.exists("Property Setter", {"doc_type": OFFER, **filters})


def setter(field, prop):
	made = make_property_setter(OFFER, field, prop, FORMAT, "Data", for_doctype=not field, is_system_generated=False)
	made.db_set("module", MODULE)


def before_uninstall():
	for name in frappe.get_all("Property Setter", filters={"doc_type": OFFER, "value": ("like", f"{FORMAT}%")}, pluck="name"):
		frappe.delete_doc("Property Setter", name, ignore_permissions=True, force=True)
