"""The requests of an employee: which ones can be made, and where each one stands."""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate
from frappe.utils.formatters import format_value

from ksa_leave_tickets.ksa_mobile_app.api.engine import _list_columns, _status_field, _workflow
from ksa_leave_tickets.ksa_mobile_app.api.leave import existing_fields
from ksa_leave_tickets.ksa_mobile_app.utils import (
	BUILTINS,
	can,
	find_employee_field,
	get_settings,
	row_visible,
	safe,
	workflow_state_styles,
)

LEAVE = "Leave Application"
DRAFT, WAITING, APPROVED, REJECTED, CANCELLED = "draft", "waiting", "approved", "rejected", "cancelled"
APPROVERS = {LEAVE: "leave_approver", "Expense Claim": "expense_approver", "Shift Request": "approver"}
FINISHED = {"approved", "closed", "completed", "resolved", "paid", "issued"}
STOPPED = {"rejected", "declined"}
EACH = 15  # of one type
SHOWN = 60


def types() -> list[frappe._dict]:
	"""Leave, then the published screens an employee can create something in."""
	settings, roles = get_settings(), set(frappe.get_roles())
	out = []
	leave_row = next((r for r in settings.modules if r.builtin_key == "leave" and r.module_type == "Built-in"), None)
	if can(LEAVE) and (not leave_row or row_visible(leave_row, roles)):
		look = BUILTINS["leave"]
		out.append(
			frappe._dict(
				doctype=LEAVE,
				label=_("Leave Application"),
				icon=look["icon"],
				color=look["color"],
				group="Requests",
				employee_field="employee",
				list_fields=[],
				can_create=can(LEAVE, "create"),
			)
		)
	arabic = (frappe.local.lang or "").startswith("ar")
	for row in settings.modules:
		doctype = row.reference_doctype
		if row.module_type != "DocType" or not cint(row.allow_create) or not row_visible(row, roles):
			continue
		if doctype == LEAVE or not doctype or not can(doctype):
			continue
		out.append(
			frappe._dict(
				doctype=doctype,
				label=(row.label_ar if arabic else None) or _(row.label or doctype),
				icon=row.icon or "file-text",
				color=row.color or "#475569",
				group=row.group_name or "Other",
				employee_field=find_employee_field(doctype, (row.employee_field or "").strip() or None),
				list_fields=[f.strip() for f in (row.list_fields or "").split(",") if f.strip()],
				can_create=can(doctype, "create"),
			)
		)
	return out


def collect(emp, kinds, errors) -> list[dict]:
	"""The newest requests of ``emp``, read with the permissions of whoever is looking."""
	items = []
	for kind in kinds:
		items += safe(errors, kind.doctype, lambda kind=kind: of_type(emp, kind), [])
	items.sort(key=lambda r: r["created"], reverse=True)
	return items[:SHOWN]


def of_type(emp, kind) -> list[dict]:
	doctype, meta = kind.doctype, frappe.get_meta(kind.doctype)
	if kind.employee_field:
		filters = {kind.employee_field: emp.name}
	elif emp.user_id:
		filters = {"owner": emp.user_id}
	else:
		return []
	workflow = _workflow(doctype)
	status = _status_field(meta, workflow)
	columns = (
		["leave_type", "from_date", "to_date", "total_leave_days"]
		if doctype == LEAVE
		else _list_columns(meta, kind, meta.title_field, status)
	)
	approver = APPROVERS.get(doctype)
	wanted = [f for f in ("name", "creation", "currency", status, approver, *columns) if f]
	rows = frappe.get_list(
		doctype,
		filters=filters,
		fields=[*dict.fromkeys(existing_fields(doctype, wanted)), "docstatus"],
		order_by="creation desc",
		limit_page_length=EACH,
	)
	styles = workflow_state_styles(workflow) if workflow else {}
	out = []
	for row in rows:
		value = row.get(status) if status else None
		state = state_of(row, value, workflow, styles)
		out.append(
			{
				"doctype": doctype,
				"name": row.name,
				"label": kind.label,
				"icon": kind.icon,
				"color": kind.color,
				"created": str(row.creation),
				"state": state,
				"status": status_text(state, value, workflow),
				"summary": summary(meta, row, columns),
				"waiting_for": waiting_for(state, row, value, approver, workflow),
			}
		)
	return out


def state_of(row, value, workflow, styles) -> str:
	"""One of five, whatever the document calls its own states."""
	text = (value or "").strip().lower()
	if cint(row.docstatus) == 2 or text == "cancelled":
		return CANCELLED
	if text in STOPPED or styles.get(value) == "Danger":
		return REJECTED
	if workflow and workflow.states and value == workflow.states[0].state and not cint(row.docstatus):
		return DRAFT  # still with the employee
	if cint(row.docstatus) == 1 or text in FINISHED or styles.get(value) == "Success":
		return APPROVED
	return WAITING


def status_text(state, value, workflow) -> str:
	if state == DRAFT:
		return _("Not Sent Yet")
	if state == WAITING and not workflow:
		return _("Waiting for Approval")  # "Open" and "Draft" say little to an employee
	return _(value) if value else {APPROVED: _("Approved"), CANCELLED: _("Cancelled")}.get(state, "")


def waiting_for(state, row, value, approver, workflow) -> str | None:
	"""Who has to decide now: a person, or the roles of the workflow."""
	if state != WAITING:
		return None
	if workflow:
		roles = dict.fromkeys(t.allowed for t in workflow.transitions if t.state == value and t.allowed != "Employee")
		return ", ".join(_(r) for r in roles) or None
	user = row.get(approver) if approver else None
	return (frappe.db.get_value("User", user, "full_name", cache=True) or user) if user else None


def summary(meta, row, columns) -> str:
	if meta.name == LEAVE:
		parts = [_(row.leave_type), period(row.from_date, row.to_date), _("{0} days").format(f"{flt(row.total_leave_days):g}")]
	else:
		parts = []
		for field in columns:
			df, value = meta.get_field(field), row.get(field)
			if value in (None, "", 0) or (field == "to_date" and row.get("from_date")):
				continue
			if field == "from_date" and "to_date" in columns:
				parts.append(period(value, row.get("to_date") or value))
			elif df and df.fieldtype in ("Select", "Link"):
				parts.append(_(value))
			else:
				text = format_value(value, df, doc=row, currency=row.get("currency"))
				parts.append(frappe.utils.strip_html(str(text)))
	return " · ".join(apart(p) for p in dict.fromkeys(parts) if p)


def period(start, end) -> str:
	"""In words: a dash between two dates reads backwards in Arabic."""
	first, last = apart(day(start)), apart(day(end))
	return first if first == last else _("{0} to {1}").format(first, last)


def day(value) -> str:
	"""With word joiners, so a line never breaks inside the date."""
	return frappe.format(getdate(value), "Date").replace("-", "-\u2060") if value else ""


def apart(text) -> str:
	"""Keeps a date or an amount in one piece inside Arabic text (Unicode isolate)."""
	return f"\u2068{text}\u2069"
