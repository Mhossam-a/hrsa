"""Workspace numbers that a plain count or sum can't give (Number Cards of type Custom)."""

import frappe
from frappe import _lt
from frappe.utils import flt, today

LIABILITY = "KSA Leave Liability"
REGISTER = "KSA Ticket Register"
CONTRACTS = "KSA Employment Contracts"
PRESENCE = "KSA Presence by Department"
DOCUMENTS = "KSA Residency and Documents"

# The dashboard and the charts that are not on the workspace: listed here so their names are
# picked up for translation (the desk shows them through __()).
LABELS = (
	_lt("KSA Leave & Tickets"),
	_lt("Unpaid Days by Month"),
	_lt("Ticket Entitlements by Status"),
	_lt("Leave Liability by Department"),
)


def _allowed(report):
	return frappe.get_cached_doc("Report", report).is_permitted()


def _company():
	return frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company")


def _run(report, filters):
	path = frappe.scrub(report)
	module = frappe.get_module(f"ksa_leave_tickets.ksa_leave_tickets.report.{path}.{path}")
	return module.execute(frappe._dict(filters))


@frappe.whitelist()
def leave_liability(filters=None):
	"""Unused annual leave in money for the user's default company (cached for an hour: it reads every balance)."""
	if not _allowed(LIABILITY):
		return {"value": None}
	company = _company()
	if not company or not frappe.db.get_single_value("KSA HR Settings", "annual_leave_type"):
		return {"value": 0, "fieldtype": "Currency"}  # not set up yet
	key = f"ksa_leave_liability:{company}:{today()}"
	value = frappe.cache.get_value(key)
	if value is None:
		rows = _run(LIABILITY, {"company": company, "as_on": today()})[1]
		value = flt(sum(flt(r["liability"]) for r in rows), 2)
		frappe.cache.set_value(key, value, expires_in_sec=3600)
	return {
		"value": value,
		"fieldtype": "Currency",
		"route": ["query-report", LIABILITY],
		"route_options": {"company": company},
	}


@frappe.whitelist()
def tickets_needing_attention(filters=None):
	"""Active ticket requests with a problem (leave cancelled, no leave, ticket not issued, cost above fare)."""
	if not _allowed(REGISTER):
		return {"value": None}
	rows = _run(REGISTER, {"only_attention": 1})[1]
	return {
		"value": len(rows),
		"fieldtype": "Int",
		"route": ["query-report", REGISTER],
		"route_options": {"only_attention": 1, "from_date": "", "to_date": ""},
	}


@frappe.whitelist()
def contracts_ending(filters=None):
	"""Fixed-term contracts that end within 60 days and nobody renewed yet."""
	if not _allowed(CONTRACTS):
		return {"value": None}
	company = _company()
	columns, rows, *_rest = _run(CONTRACTS, {"show": "Ending Soon", "days": 60, "company": company})
	return {
		"value": len(rows),
		"fieldtype": "Int",
		"route": ["query-report", CONTRACTS],
		"route_options": {"show": "Ending Soon", "days": 60, "company": company or ""},
	}


@frappe.whitelist()
def on_leave_today(filters=None):
	"""Employees away today; the click opens the board."""
	if not _allowed(PRESENCE):
		return {"value": None}
	from ksa_leave_tickets.people import LEAVE
	from ksa_leave_tickets.people.presence import on_day

	return {
		"value": sum(1 for r in on_day(company=_company()) if r.state == LEAVE),
		"fieldtype": "Int",
		"route": ["ksa-people-board"],
	}


@frappe.whitelist()
def documents_to_renew(filters=None):
	"""Iqamas, work permits, medical insurance and passports that ended or end soon."""
	if not _allowed(DOCUMENTS):
		return {"value": None}
	from ksa_leave_tickets.residency import EXPIRED, SOON
	from ksa_leave_tickets.residency.documents import collect, counts

	company = _company()
	n = counts(collect(company))
	return {
		"value": n[EXPIRED] + n[SOON],
		"fieldtype": "Int",
		"route": ["query-report", DOCUMENTS],
		"route_options": {"show": "To Renew", "company": company or ""},
	}
