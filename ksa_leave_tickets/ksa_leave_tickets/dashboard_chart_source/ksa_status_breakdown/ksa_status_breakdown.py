"""Count of ticket requests or entitlements per status, with translated labels.

A "Group By" Dashboard Chart shows the raw status values (English on an Arabic desk), so the two
status charts use this source. The chart's Document Type says which DocType to count."""

from collections import Counter

import frappe
from frappe import _

STATUSES = {
	"KSA Ticket Request": ["Draft", "Pending Approval", "Approved", "Issued", "Rejected"],
	"KSA Ticket Entitlement": ["Available", "Requested", "Used", "Cashed", "Expired", "Cancelled"],
}


@frappe.whitelist()
def get(chart_name=None, chart=None, filters=None, **kwargs):
	chart = frappe.get_cached_doc("Dashboard Chart", chart_name) if chart_name else frappe._dict(frappe.parse_json(chart) or {})
	doctype = chart.get("document_type")
	if doctype not in STATUSES:
		frappe.throw(_("Set the chart's Document Type to KSA Ticket Request or KSA Ticket Entitlement"))
	frappe.has_permission(doctype, "read", throw=True)

	filters = frappe.parse_json(filters) or {}
	conditions = {"docstatus": ("<", 2)}  # cancelled requests are not counted
	if filters.get("company"):
		conditions["company"] = filters["company"]
	# counted here: v15 and v16 write a count() in a permission-aware query differently
	counts = Counter(frappe.get_list(doctype, filters=conditions, pluck="status"))
	statuses = [s for s in STATUSES[doctype] if counts.get(s)]
	return {
		"labels": [_(s) for s in statuses],
		"datasets": [{"name": _("Count"), "values": [counts[s] for s in statuses]}],
	}
