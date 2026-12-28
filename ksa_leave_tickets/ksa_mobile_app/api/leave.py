"""Leave balances, live day-count preview and application."""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

from ksa_leave_tickets.accrual.usage import can_override
from ksa_leave_tickets.ksa_mobile_app.utils import can, doctype_exists, installed, require_employee, translate
from ksa_leave_tickets.leaves import LEAVES, kind_of, place_of, rules, sick

LEAVE = "Leave Application"


def existing_fields(doctype: str, wanted: list[str]) -> list[str]:
	meta = frappe.get_meta(doctype)
	return [f for f in wanted if f == "name" or meta.has_field(f) or f in ("creation", "modified")]


def balances(emp, on_date=None, lang=None) -> list[dict]:
	"""Per leave type allocation summary, straight from HRMS' own calculation. The annual leave comes first,
	then the sick leave, and a leave the employee can't take now (Hajj) is left out."""
	if not installed("hrms") or not can(LEAVE, "read"):
		return []
	from hrms.hr.doctype.leave_application.leave_application import get_leave_details

	details = get_leave_details(emp.name, on_date or nowdate())
	annual = frappe.db.get_single_value("KSA HR Settings", "annual_leave_type")
	hidden = rules.not_for(emp.name)
	out = []
	for leave_type, v in (details.get("leave_allocation") or {}).items():
		if leave_type in hidden:
			continue
		out.append(
			{
				"leave_type": leave_type,
				"label": translate(leave_type, lang),
				"annual": leave_type == annual,
				"total": flt(v.get("total_leaves")),
				"used": flt(v.get("leaves_taken")),
				"pending": flt(v.get("leaves_pending_approval")),
				"remaining": flt(v.get("remaining_leaves")),
				"expired": flt(v.get("expired_leaves")),
			}
		)
	return sorted(out, key=lambda b: (not b["annual"], place_of(b["leave_type"]), -b["remaining"]))


def approver_details(emp) -> dict:
	try:
		from hrms.api import get_leave_approval_details

		d = get_leave_approval_details(emp.name)
		return {
			"leave_approver": d.get("leave_approver"),
			"leave_approver_name": d.get("leave_approver_name"),
			"department_approvers": d.get("department_approvers") or [],
			"is_mandatory": bool(cint(d.get("is_mandatory"))),
		}
	except Exception:
		approver = emp.get("leave_approver")
		return {
			"leave_approver": approver,
			"leave_approver_name": frappe.db.get_value("User", approver, "full_name") if approver else None,
			"department_approvers": [],
			"is_mandatory": False,
		}


@frappe.whitelist()
def overview(lang=None):
	emp = require_employee()
	bal = balances(emp, lang=lang)
	balance_map = {b["leave_type"]: b for b in bal}

	types = set(balance_map)
	if doctype_exists("Leave Type"):
		types |= set(frappe.get_all("Leave Type", filters={"is_lwp": 1}, pluck="name"))

	type_info = []
	if types:
		fields = existing_fields(
			"Leave Type",
			["name", "is_lwp", "allow_negative", "include_holiday", "max_continuous_days_allowed", "is_compensatory"],
		)
		for t in frappe.get_all("Leave Type", filters={"name": ["in", list(types)]}, fields=fields):
			t["label"] = translate(t.name, lang)
			t["remaining"] = balance_map.get(t.name, {}).get("remaining")
			type_info.append(t)
		place = {name: n for n, name in enumerate(balance_map)}
		type_info.sort(key=lambda t: (cint(t.get("is_lwp")), place.get(t["name"], len(place)), t["name"]))

	history = []
	if can(LEAVE, "read"):
		history = frappe.get_list(
			LEAVE,
			filters={"employee": emp.name, "docstatus": ["<", 2]},
			fields=existing_fields(
				LEAVE,
				[
					"name",
					"leave_type",
					"from_date",
					"to_date",
					"total_leave_days",
					"status",
					"docstatus",
					"description",
					"half_day",
					"posting_date",
					"leave_approver_name",
					"modified",
				],
			),
			order_by="modified desc",
			limit_page_length=40,
		)
		for row in history:
			row["label"] = translate(row.leave_type, lang)

	return {
		"balances": bal,
		"leave_types": type_info,
		"approver": approver_details(emp),
		"history": history,
		"can_create": can(LEAVE, "create"),
	}


@frappe.whitelist()
def preview(leave_type, from_date, to_date, half_day=0, half_day_date=None, exclude=None, lang=None):
	"""Days a request would consume + balance afterwards + overlaps + how a sick leave is paid (live form
	feedback).

	``exclude`` is the request being edited, so it does not overlap with itself."""
	emp = require_employee()
	if lang in ("ar", "en"):  # the app has its own language button
		frappe.local.lang = lang
	if not (leave_type and from_date and to_date):
		return {}
	if getdate(to_date) < getdate(from_date):
		return {"error": _("To Date cannot be before From Date")}

	days = 0.0
	remaining = None
	if installed("hrms"):
		from hrms.hr.doctype.leave_application.leave_application import (
			get_leave_balance_on,
			get_number_of_leave_days,
		)

		days = flt(
			get_number_of_leave_days(
				emp.name, leave_type, from_date, to_date, cint(half_day), half_day_date or None
			)
		)
		if not cint(frappe.db.get_value("Leave Type", leave_type, "is_lwp")):
			remaining = flt(
				get_leave_balance_on(
					emp.name, leave_type, from_date, consider_all_leaves_in_the_allocation_period=True
				)
			)

	overlap = frappe.db.sql(
		"""select name from `tabLeave Application`
		where employee = %s and docstatus < 2 and status in ('Open', 'Approved')
		and from_date <= %s and to_date >= %s and name != %s limit 1""",
		(emp.name, to_date, from_date, exclude or ""),
	)

	request = frappe._dict(
		employee=emp.name, leave_type=leave_type, from_date=from_date, to_date=to_date, half_day=cint(half_day),
		half_day_date=half_day_date, total_leave_days=days, name=exclude,
	)
	kind = kind_of(leave_type)
	allow_negative = cint(frappe.db.get_value("Leave Type", leave_type, "allow_negative"))
	return {
		"days": days,
		"remaining": remaining,
		"after": None if remaining is None else remaining - days,
		"sufficient": remaining is None or allow_negative or remaining >= days,
		"overlap": overlap[0][0] if overlap else None,
		"pay": sick.request_note(request, exclude),
		"problem": rules.problem_with(request, kind) if kind in LEAVES and not can_override() else None,
	}


@frappe.whitelist(methods=["POST"])
def apply(leave_type, from_date, to_date, description="", half_day=0, half_day_date=None, leave_approver=None):
	emp = require_employee()
	approver = leave_approver or approver_details(emp).get("leave_approver")

	doc = frappe.new_doc(LEAVE)
	doc.employee = emp.name
	doc.leave_type = leave_type
	doc.from_date = from_date
	doc.to_date = to_date
	doc.description = description or ""
	doc.half_day = cint(half_day)
	if cint(half_day) and half_day_date:
		doc.half_day_date = half_day_date
	doc.leave_approver = approver
	doc.posting_date = nowdate()
	doc.status = "Open"
	doc.insert()

	return {
		"name": doc.name,
		"status": doc.status,
		"total_leave_days": doc.total_leave_days,
		"leave_approver_name": doc.get("leave_approver_name")
		or (frappe.db.get_value("User", approver, "full_name") if approver else None),
	}
