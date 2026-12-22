"""Custody (العهد): assets the employee is responsible for + cash advances."""

import frappe
from frappe.utils import flt

from ksa_leave_tickets.ksa_mobile_app.api.leave import existing_fields
from ksa_leave_tickets.ksa_mobile_app.utils import doctype_exists, get_settings, require_employee, safe

ASSET_FIELDS = [
	"name",
	"asset_name",
	"item_name",
	"asset_category",
	"location",
	"status",
	"purchase_date",
	"available_for_use_date",
	"gross_purchase_amount",
	"image",
	"serial_no",
	"company",
	"department",
]
ADVANCE_FIELDS = [
	"name",
	"posting_date",
	"purpose",
	"advance_amount",
	"paid_amount",
	"claimed_amount",
	"return_amount",
	"status",
	"currency",
]


def _own_records(doctype: str, filters: dict, fields: list[str], order_by: str):
	"""Own records through normal permissions; if the role has no read access, optionally
	fall back to the employee's *own* rows only (``Always Show Own Custody``)."""
	try:
		return frappe.get_list(
			doctype, filters=filters, fields=fields, order_by=order_by, limit_page_length=0
		)
	except frappe.PermissionError:
		if not get_settings().custody_ignore_permissions:
			raise
		frappe.local.message_log = []
		return frappe.get_all(doctype, filters=filters, fields=fields, order_by=order_by, limit_page_length=0)


def assets_for(emp) -> list[dict]:
	if not doctype_exists("Asset") or not frappe.get_meta("Asset").has_field("custodian"):
		return []
	return _own_records(
		"Asset",
		{"custodian": emp.name, "docstatus": 1},
		existing_fields("Asset", ASSET_FIELDS),
		"modified desc",
	)


def advances_for(emp) -> list[dict]:
	if not doctype_exists("Employee Advance"):
		return []
	rows = _own_records(
		"Employee Advance",
		{"employee": emp.name, "docstatus": 1},
		existing_fields("Employee Advance", ADVANCE_FIELDS),
		"posting_date desc",
	)
	for r in rows:
		r["balance"] = flt(r.get("paid_amount")) - flt(r.get("claimed_amount")) - flt(r.get("return_amount"))
	return rows


def history_for(emp) -> list[dict]:
	if not doctype_exists("Asset Movement") or not doctype_exists("Asset Movement Item"):
		return []
	return frappe.db.sql(
		"""
		select am.name, am.purpose, am.transaction_date, ami.asset, ami.asset_name,
			ami.from_employee, ami.to_employee, ami.source_location, ami.target_location
		from `tabAsset Movement Item` ami
		join `tabAsset Movement` am on am.name = ami.parent
		where am.docstatus = 1 and (ami.to_employee = %(e)s or ami.from_employee = %(e)s)
		order by am.transaction_date desc, am.creation desc
		limit 60
		""",
		{"e": emp.name},
		as_dict=True,
	)


def summary(emp) -> dict:
	errors: list = []
	assets = safe(errors, "assets", lambda: assets_for(emp), [])
	advances = safe(errors, "advances", lambda: advances_for(emp), [])
	return {
		"assets": len(assets),
		"open_advances": len([a for a in advances if a["balance"] > 0.005]),
		"advance_balance": sum(a["balance"] for a in advances if a["balance"] > 0),
	}


@frappe.whitelist()
def overview():
	emp = require_employee()
	errors: list = []
	assets = safe(errors, "assets", lambda: assets_for(emp), [])
	advances = safe(errors, "advances", lambda: advances_for(emp), [])
	history = safe(errors, "history", lambda: history_for(emp), [])
	return {
		"assets": assets,
		"advances": advances,
		"history": history,
		"errors": errors,
		"mask": bool(get_settings().mask_amounts_by_default),
	}
