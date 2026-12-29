"""Everything waiting for the logged-in user's decision + one-tap approve / reject.

Sources
* Frappe workflows - every active Workflow; a document is "mine" only when Frappe itself
  says so: my role has a transition from its current state, the transition condition holds,
  User Permissions allow me to read it and self-approval rules let me act
* Leave Application   - ``leave_approver`` = me
* Expense Claim       - ``expense_approver`` = me
* Shift Request       - ``approver`` = me
Documents are always read with ``frappe.get_list`` / ``check_permission`` so native
permissions (and User Permissions) decide what the approver may see and do.
"""

import frappe
from frappe import _
from frappe.utils import cint

from ksa_leave_tickets.ksa_mobile_app.api.leave import existing_fields
from ksa_leave_tickets.ksa_mobile_app.utils import (
	can,
	doctype_exists,
	get_employee,
	installed,
	safe,
	translate,
	workflow_state_styles,
)
from ksa_leave_tickets.residency.travel import on_phone

# doctype -> (decision field, approver field, "open" value of the decision field)
SIMPLE = {
	"Leave Application": ("status", "leave_approver", "Open"),
	"Expense Claim": ("approval_status", "expense_approver", "Draft"),
	"Shift Request": ("status", "approver", "Draft"),
}

# which fields to summarise on the card (first 3 that exist); for another document, those of its list
SUMMARY_FIELDS = {
	"KSA Ticket Request": ["travelling", "travel_date", "return_date"],
	"Leave Application": ["leave_type", "from_date", "to_date", "total_leave_days", "description"],
	"Expense Claim": ["posting_date", "total_claimed_amount", "total_sanctioned_amount", "remark"],
	"Shift Request": ["shift_type", "from_date", "to_date"],
}


def _workflow_name(doctype):
	try:
		from frappe.model.workflow import get_workflow_name

		return get_workflow_name(doctype)
	except Exception:
		return None


def _card(doctype, row, lang, fields):
	meta = frappe.get_meta(doctype)
	lines = []
	for f in fields:
		if f in row and row.get(f) not in (None, "") and meta.has_field(f):
			df = meta.get_field(f)
			lines.append(
				{
					"label": translate(df.label, lang),
					"fieldtype": df.fieldtype,
					"value": translate(row.get(f), lang) if df.options == "Leave Type" or df.fieldtype == "Select" else row.get(f),
					"options": df.options if df.fieldtype == "Currency" else None,
				}
			)
		if len(lines) >= 3:
			break
	return {
		"doctype": doctype,
		"name": row.name,
		"employee_name": row.get("employee_name"),
		"title": translate(doctype, lang),
		"created": str(row.get("creation") or ""),
		"state": row.get("workflow_state") or row.get(SIMPLE.get(doctype, (None,))[0] or "status"),
		"lines": lines,
		"workflow": bool(_workflow_name(doctype)),
	}


def _workflow_items(lang, errors) -> list[dict]:
	"""Documents waiting for the current user in any active workflow.

	Frappe distributes workflow actions by *role* (``Workflow Action`` rows carry roles, not
	users), so the only reliable question is the one Frappe asks on the form: which
	transitions can this user take on this document, right now?
	"""
	from frappe.model.workflow import get_transitions, has_approval_access

	user = frappe.session.user
	roles = set(frappe.get_roles())
	cards: list[dict] = []

	workflows = safe(
		errors,
		"workflows",
		lambda: frappe.get_all("Workflow", filters={"is_active": 1}, fields=["name", "document_type"]),
		[],
	)
	for wf in workflows:
		doctype = wf.document_type
		if not doctype_exists(doctype) or not can(doctype, "read"):
			continue

		def load(wf=wf, doctype=doctype):
			workflow = frappe.get_cached_doc("Workflow", wf.name)
			state_field = workflow.workflow_state_field
			# states in which one of my roles has a transition; the initial state (Draft) is the
			# author's own work in progress, not something waiting for a decision
			states = {t.state for t in workflow.transitions if t.allowed in roles}
			if workflow.states:
				states.discard(workflow.states[0].state)
			if not states:
				return []

			meta = frappe.get_meta(doctype)
			columns = SUMMARY_FIELDS.get(doctype) or [
				f.fieldname
				for f in meta.fields
				if f.in_list_view and f.fieldtype not in ("Table", "Attach", "Text Editor") and not f.hidden
			][:4]
			wanted = ["name", "creation", "modified", "owner", "employee_name", state_field, meta.title_field] + columns
			rows = frappe.get_list(  # native permissions + User Permissions
				doctype,
				filters={state_field: ["in", sorted(states)], "docstatus": ["<", 2]},
				fields=existing_fields(doctype, [w for w in wanted if w]),
				order_by="modified desc",
				limit_page_length=50,
			)

			style_of = workflow_state_styles(workflow)
			out = []
			for row in rows:
				try:
					doc = frappe.get_doc(doctype, row.name)
					transitions = [t for t in get_transitions(doc, workflow) if has_approval_access(user, doc, t)]
				except frappe.PermissionError:
					continue
				if not transitions:
					continue

				card = _card(doctype, row, lang, columns)
				card["state"] = row.get(state_field)
				card["state_label"] = translate(row.get(state_field), lang)
				card["workflow"] = True
				title = meta.title_field and row.get(meta.title_field)
				if title and title != row.get("employee_name"):  # else what it is: the name is on the card already
					card["title"] = title
				card["actions"] = [
					{
						"action": t.action,
						"label": translate(t.action, lang),
						"style": style_of.get(t.next_state) or "",
					}
					for t in transitions
				]
				card["notice"] = on_phone(doc, lang)
				out.append(card)
			return out

		cards.extend(safe(errors, f"workflow:{doctype}", load, []))
	return cards


def collect(lang=None) -> list[dict]:
	user = frappe.session.user
	errors: list = []
	items: list[dict] = []
	seen: set = set()

	# 1) explicit approver fields (skipped for DocTypes governed by a workflow)
	for doctype, (decision, approver_field, open_value) in SIMPLE.items():
		if not doctype_exists(doctype) or _workflow_name(doctype) or not can(doctype, "read"):
			continue
		if not frappe.get_meta(doctype).has_field(approver_field):
			continue

		def load(doctype=doctype, decision=decision, approver_field=approver_field, open_value=open_value):
			wanted = ["name", "employee_name", "creation", "workflow_state", decision] + SUMMARY_FIELDS[doctype]
			return frappe.get_list(
				doctype,
				filters={approver_field: user, decision: open_value, "docstatus": 0},
				fields=existing_fields(doctype, wanted),
				order_by="creation desc",
				limit_page_length=50,
			)

		for r in safe(errors, doctype, load, []):
			seen.add((doctype, r.name))
			items.append(_card(doctype, r, lang, SUMMARY_FIELDS[doctype]))

	# 2) any DocType with an active Frappe workflow where *I* can act right now
	for card in _workflow_items(lang, errors):
		key = (card["doctype"], card["name"])
		if key not in seen:
			seen.add(key)
			items.append(card)

	items.sort(key=lambda i: i["created"], reverse=True)
	return items


@frappe.whitelist()
def pending(lang=None):
	return {"items": collect(lang)}


@frappe.whitelist()
def count():
	return len(collect())


@frappe.whitelist(methods=["POST"])
def act(doctype, name, action, comment=None, workflow_action=None):
	"""``action``: approve | reject | workflow (with ``workflow_action`` = transition label)."""
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("read")

	if comment:
		doc.add_comment("Comment", comment)

	if action == "workflow" or _workflow_name(doctype):
		from frappe.model.workflow import apply_workflow

		doc = apply_workflow(doc, workflow_action)
		return {"name": doc.name, "state": doc.get("workflow_state"), "docstatus": doc.docstatus}

	if doctype not in SIMPLE or action not in ("approve", "reject"):
		frappe.throw(_("Unsupported action"))

	decision_field, approver_field, _open = SIMPLE[doctype]
	if doc.get(approver_field) != frappe.session.user and "System Manager" not in frappe.get_roles():
		frappe.throw(_("You are not the approver of this request."), frappe.PermissionError)

	if doctype == "Leave Application" and installed("hrms"):
		emp = get_employee()
		if (
			emp
			and doc.employee == emp.name
			and cint(frappe.db.get_single_value("HR Settings", "prevent_self_leave_approval"))
		):
			frappe.throw(_("You cannot approve your own leave."), frappe.PermissionError)

	doc.set(decision_field, "Approved" if action == "approve" else "Rejected")
	doc.save()
	# HRMS finalises both outcomes by submitting the document
	if doc.meta.is_submittable and doc.docstatus == 0 and frappe.has_permission(doctype, "submit", doc):
		doc.submit()

	return {"name": doc.name, "state": doc.get(decision_field), "docstatus": doc.docstatus}
