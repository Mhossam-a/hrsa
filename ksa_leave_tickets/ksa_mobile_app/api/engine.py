"""Metadata-driven list / form engine.

Any DocType published in the control center is rendered by the app from its own
meta - fields, sections, child tables, Select options, depends_on, workflow states -
so a new DocType needs *no* mobile code. Every call is guarded twice:

1. ``ensure_engine_access`` - the DocType must be published (or needed by a built-in
   screen / pending workflow action) for this user.
2. Native Frappe permissions - ``get_list``, ``check_permission``, field permlevels
   and User Permissions decide what is read or written.
"""

import frappe
from frappe import _
from frappe.utils import cint, strip_html_tags

from ksa_leave_tickets.ksa_mobile_app.layout import form_layout, is_technical, must_stay, summary_for
from ksa_leave_tickets.ksa_mobile_app.utils import (
	ensure_engine_access,
	find_employee_field,
	get_employee,
	is_hr_admin,
	translate,
	workflow_blocks_edit,
	workflow_state_styles,
)
from ksa_leave_tickets.residency.travel import on_phone

# ------------------------------------------------------------------ field kinds
EDITABLE = {
	"Data", "Link", "Select", "Date", "Datetime", "Time", "Check", "Int", "Float", "Currency",
	"Percent", "Small Text", "Text", "Long Text", "Text Editor", "Markdown Editor", "HTML Editor",
	"Attach", "Attach Image", "Table", "Duration", "Phone", "Rating", "Color", "Autocomplete",
	"Read Only", "Dynamic Link", "Barcode",
}  # fmt: skip
ALWAYS_READ_ONLY = {"Read Only", "Dynamic Link", "Barcode"}
LAYOUT = {"Section Break", "Tab Break", "Column Break"}
STD_COLUMNS = {"name", "creation", "modified", "owner", "docstatus", "modified_by"}
LIST_SKIP = {"Table", "Attach", "Attach Image", "Text Editor", "Long Text", "Text", "Markdown Editor", "HTML Editor", "Small Text", "Check"}  # fmt: skip
STATUS_FIELDS = ("workflow_state", "status", "approval_status")
OPS = {"=", "!=", "like", "not like", "in", "not in", ">", "<", ">=", "<=", "between"}


# --------------------------------------------------------------------- helpers
def _levels(meta, ptype: str, parenttype: str | None = None) -> set:
	"""Permission levels the user may read/write. A child table has no permissions of its
	own: Frappe takes them from the parent, so pass ``parenttype`` for child DocTypes."""
	try:
		return set(meta.get_permlevel_access(ptype, parenttype))
	except Exception:
		return {0}


def _workflow(doctype: str):
	try:
		from frappe.model.workflow import get_workflow_name

		name = get_workflow_name(doctype)
		return frappe.get_cached_doc("Workflow", name) if name else None
	except Exception:
		return None


def _status_field(meta, workflow) -> str | None:
	if workflow and workflow.workflow_state_field and meta.has_field(workflow.workflow_state_field):
		return workflow.workflow_state_field
	for f in STATUS_FIELDS:
		if meta.has_field(f):
			return f
	return None


def _label(df, lang, rule) -> str:
	"""Label shown in the app: the admin's override, else the site's own translation."""
	override = (rule or {}).get("label_ar" if (lang or "").lower().startswith("ar") else "label")
	return override or translate(df.label or df.fieldname.replace("_", " ").title(), lang)


def _hide_mode(df, meta, rule) -> str | None:
	"""``always`` = admin hid it, ``view`` = technical noise (hidden unless it has to be filled in)."""
	explicit = (rule or {}).get("hidden")
	if explicit == 1:
		return None if must_stay(df) else "always"
	if explicit is None and is_technical(df, meta):
		return "view"
	return None


def _field(df, lang, rl, wl, depth=0, meta=None, layout=None) -> dict | None:
	ft = df.fieldtype
	if cint(df.hidden) or ft not in EDITABLE or cint(df.permlevel) not in rl:
		return None
	if ft == "Table" and depth > 0:
		return None

	rule = ((layout or {}).get("fields") or {}).get(df.fieldname) if depth == 0 else None
	out = {
		"fieldname": df.fieldname,
		"label": _label(df, lang, rule),
		"hide": _hide_mode(df, meta, rule) if depth == 0 and meta else None,
		"fieldtype": ft,
		"reqd": cint(df.reqd),
		"read_only": int(
			bool(cint(df.read_only)) or ft in ALWAYS_READ_ONLY or cint(df.permlevel) not in wl
		),
		"default": df.default,
		"description": translate(df.description, lang) if df.description else None,
		"depends_on": df.depends_on or None,
		"mandatory_depends_on": df.mandatory_depends_on or None,
		"read_only_depends_on": df.read_only_depends_on or None,
		"precision": df.precision or None,
		"in_list_view": cint(df.in_list_view),
		"allow_on_submit": cint(df.allow_on_submit),
		"set_only_once": cint(df.set_only_once),
		"options": None,
	}

	if ft == "Select":
		out["options"] = [
			{"value": o, "label": translate(o, lang)} for o in (df.options or "").split("\n")
		]
	elif ft == "Table":
		child = frappe.get_meta(df.options)
		parent = (meta.name if meta else None) or df.parent
		crl, cwl = _levels(child, "read", parent), _levels(child, "write", parent)
		out["options"] = df.options
		out["child_fields"] = [
			f
			for f in (_field(c, lang, crl, cwl, depth + 1) for c in child.fields if c.fieldtype not in LAYOUT)
			if f
		]
	else:
		out["options"] = df.options or None
		if ft == "Link" and df.get("link_filters"):
			out["link_filters"] = df.link_filters
	return out


def _sections(meta, lang, layout=None) -> list[dict]:
	rl, wl = _levels(meta, "read"), _levels(meta, "write")
	sections = [{"label": None, "collapsible": False, "depends_on": None, "fields": []}]
	skip = False
	for df in meta.fields:
		if df.fieldtype in ("Section Break", "Tab Break"):
			skip = bool(cint(df.hidden)) or cint(df.permlevel) not in rl
			sections.append(
				{
					"label": translate(df.label, lang) if df.label else None,
					"collapsible": bool(cint(df.collapsible)),
					"depends_on": df.depends_on or None,
					"fields": [],
				}
			)
		elif df.fieldtype == "Column Break" or skip:
			continue
		else:
			f = _field(df, lang, rl, wl, meta=meta, layout=layout)
			if f:
				sections[-1]["fields"].append(f)
	return [s for s in sections if s["fields"]]


def _list_columns(meta, cfg, title_field, status_field) -> list[str]:
	if cfg["list_fields"]:
		return [f for f in cfg["list_fields"] if meta.has_field(f) or f in STD_COLUMNS]
	rules = form_layout(meta.name)["fields"]
	cols = []
	for df in meta.fields:
		if (
			cint(df.in_list_view)
			and rules.get(df.fieldname, {}).get("hidden") != 1
			and not (df.fieldname not in rules and is_technical(df, meta))
			and df.fieldtype not in LIST_SKIP | LAYOUT
			and df.fieldname not in (title_field, status_field, "employee_name", "employee")
			and not cint(df.hidden)
		):
			cols.append(df.fieldname)
	return cols[:3]


def _defaults(doctype, meta, cfg) -> dict:
	"""Server-computed defaults for a new document (Today, __user, link defaults, own employee)."""
	doc = frappe.new_doc(doctype)
	values = {
		k: v
		for k, v in doc.as_dict().items()
		if v not in (None, "") and not isinstance(v, (list, dict)) and k not in STD_COLUMNS
	}
	ef = find_employee_field(doctype, cfg["employee_field"])
	emp = get_employee()
	if ef and emp:
		values[ef] = emp.name
		for target, src in (
			("employee_name", "employee_name"),
			("department", "department"),
			("company", "company"),
			("designation", "designation"),
		):
			if meta.has_field(target) and emp.get(src) and target not in values:
				values[target] = emp.get(src)
	return values


def _perm_map(doctype) -> dict:
	return {p: bool(frappe.has_permission(doctype, p)) for p in ("read", "create", "write", "delete", "submit", "cancel")}


def summary_exclude(doctype, meta, employee_field, wf=None) -> set:
	"""Fields the header already shows (title, status, employee): never picked as highlights automatically."""
	title_field = meta.title_field if meta.title_field and meta.has_field(meta.title_field) else None
	return {
		title_field,
		_status_field(meta, wf if wf is not None else _workflow(doctype)),
		"employee",
		"employee_name",
		find_employee_field(doctype, employee_field),
	}


# ------------------------------------------------------------------------ meta
@frappe.whitelist()
def meta(doctype, lang=None):
	cfg = ensure_engine_access(doctype)
	m = frappe.get_meta(doctype)
	wf = _workflow(doctype)
	layout = form_layout(doctype)
	status_field = _status_field(m, wf)
	title_field = m.title_field if m.title_field and m.has_field(m.title_field) else None
	sections = _sections(m, lang, layout)

	status_options = []
	if status_field:
		df = m.get_field(status_field)
		if wf:
			# a state has one row per role that may edit it: list each state once
			status_options = list(dict.fromkeys(s.state for s in wf.states))
		elif df and df.fieldtype == "Select":
			status_options = [o for o in (df.options or "").split("\n") if o]

	return {
		"doctype": doctype,
		"label": translate(doctype, lang),
		"title_field": title_field,
		"is_submittable": bool(m.is_submittable),
		"status_field": status_field,
		"status_options": [{"value": o, "label": translate(o, lang)} for o in status_options],
		"workflow": {
			"name": wf.name,
			"state_field": wf.workflow_state_field,
			"styles": workflow_state_styles(wf),
		}
		if wf
		else None,
		"states": {s.title: (s.color or "").lower() for s in (m.get("states") or [])},
		"sections": sections,
		"layout": {k: bool(layout[k]) for k in ("comments", "attachments", "timeline")},
		"summary_fields": summary_for(m, layout, summary_exclude(doctype, m, cfg["employee_field"], wf)),
		"summary_auto": not layout["summary"],
		"list_fields": _list_columns(m, cfg, title_field, status_field),
		"employee_field": find_employee_field(doctype, cfg["employee_field"]),
		"config": {"scope": cfg["scope"], "allow_create": cfg["allow_create"], "allow_edit": cfg["allow_edit"]},
		"permissions": _perm_map(doctype),
		"defaults": _defaults(doctype, m, cfg),
	}


# ------------------------------------------------------------------------ list
def _clean_filters(meta, raw) -> list:
	out = []
	if not raw:
		return out
	for key, val in (frappe.parse_json(raw) or {}).items():
		if not (meta.has_field(key) or key in STD_COLUMNS):
			continue
		if isinstance(val, (list, tuple)) and len(val) == 2 and val[0] in OPS:
			out.append([meta.name, key, val[0], val[1]])
		elif isinstance(val, (str, int, float)):
			out.append([meta.name, key, "=", val])
	return out


@frappe.whitelist()
def records(doctype, search=None, status=None, docstatus=None, scope=None, filters=None, start=0, page_length=20, lang=None):
	cfg = ensure_engine_access(doctype)
	m = frappe.get_meta(doctype)
	wf = _workflow(doctype)
	status_field = _status_field(m, wf)
	title_field = m.title_field if m.title_field and m.has_field(m.title_field) else None
	valid = set(m.get_valid_columns())

	effective = scope if scope in ("Mine", "All permitted") else cfg["scope"]
	if effective == "All permitted" and cfg["scope"] == "Mine" and not is_hr_admin():
		effective = "Mine"

	flt = _clean_filters(m, filters)
	if effective == "Mine":
		ef = find_employee_field(doctype, cfg["employee_field"])
		if ef:
			emp = get_employee()
			if not emp:
				return {"rows": [], "has_more": False}
			flt.append([doctype, ef, "=", emp.name])
		else:
			flt.append([doctype, "owner", "=", frappe.session.user])

	if status and status_field:
		flt.append([doctype, status_field, "=", status])
	if docstatus not in (None, ""):
		flt.append([doctype, "docstatus", "=", cint(docstatus)])

	or_filters = []
	if search:
		like = f"%{search}%"
		or_filters.append([doctype, "name", "like", like])
		for f in {title_field, "employee_name", *(m.search_fields or "").replace(" ", "").split(",")}:
			if f and f in valid:
				or_filters.append([doctype, f, "like", like])

	columns = _list_columns(m, cfg, title_field, status_field)
	wanted = ["name", "creation", "modified", "docstatus", "owner", title_field, status_field, "employee_name", "currency", *columns]
	fields = list(dict.fromkeys(f for f in wanted if f and f in valid))

	page_length = min(cint(page_length) or 20, 50)
	rows = frappe.get_list(
		doctype,
		filters=flt,
		or_filters=or_filters or None,
		fields=fields,
		order_by="modified desc",
		limit_start=cint(start),
		limit_page_length=page_length + 1,
	)
	has_more = len(rows) > page_length
	rows = rows[:page_length]
	for r in rows:
		r["_title"] = (r.get(title_field) if title_field else None) or r.get("employee_name") or r.name
		r["_status"] = r.get(status_field) if status_field else None
	return {"rows": rows, "has_more": has_more}


# ------------------------------------------------------------------------- doc
def _doc_payload(doc, lang=None) -> dict:
	m = doc.meta
	rl = _levels(m, "read")
	allowed = {df.fieldname for df in m.fields if df.fieldtype not in LAYOUT and cint(df.permlevel) in rl}
	out = {k: doc.get(k) for k in allowed if doc.get(k) is not None and m.get_field(k).fieldtype != "Table"}
	for k in STD_COLUMNS:
		out[k] = doc.get(k)

	for df in m.get_table_fields():
		if df.fieldname not in allowed:
			continue
		child = frappe.get_meta(df.options)
		crl = _levels(child, "read", m.name)
		names = {c.fieldname for c in child.fields if c.fieldtype not in LAYOUT and cint(c.permlevel) in crl}
		out[df.fieldname] = [
			{**{k: row.get(k) for k in names if row.get(k) is not None}, "name": row.name}
			for row in doc.get(df.fieldname) or []
		]
	return out


def _full_name(user) -> str:
	return (frappe.db.get_value("User", user, "full_name", cache=True) or user or "") if user else ""


def _activity(doc, status_field, lang) -> list[dict]:
	"""Who did what to a request, oldest first: creation, then every status change.

	Workflow comments (written by ``apply_workflow``) are the best source. Without a
	workflow, tracked versions are used; failing that the current status is shown
	with the last modification, which is when it was decided.
	"""
	events = [{"kind": "created", "at": str(doc.creation), "by": _full_name(doc.owner)}]

	def status(state, at, by):
		events.append({"kind": "status", "state": state, "label": translate(state, lang), "at": str(at), "by": _full_name(by)})

	flow = frappe.get_all(
		"Comment",
		filters={"reference_doctype": doc.doctype, "reference_name": doc.name, "comment_type": "Workflow"},
		fields=["content", "owner", "creation"],
		order_by="creation asc",
		limit_page_length=30,
	)
	for c in flow:
		status(strip_html_tags(c.content or "").strip(), c.creation, c.owner)

	if not flow and status_field:
		if doc.meta.track_changes:
			for v in frappe.get_all(
				"Version",
				filters={"ref_doctype": doc.doctype, "docname": doc.name},
				fields=["data", "owner", "creation"],
				order_by="creation asc",
				limit_page_length=50,
			):
				for change in (frappe.parse_json(v.data) or {}).get("changed") or []:
					if change and change[0] == status_field and change[2]:
						status(change[2], v.creation, v.owner)
		if len(events) == 1 and doc.get(status_field):
			df = doc.meta.get_field(status_field)
			options = [o for o in (df.options or "").split("\n") if o] if df.fieldtype == "Select" else []
			# a status other than the initial one, set after creation = the decision
			if options and doc.get(status_field) != options[0] and doc.modified != doc.creation:
				status(doc.get(status_field), doc.modified, doc.modified_by)

	return events[:40]


def _link_titles(doc, lang=None) -> dict:
	titles = {}
	for df in doc.meta.fields:
		val = doc.get(df.fieldname)
		if df.fieldtype != "Link" or not val or not df.options:
			continue
		if df.options == "Leave Type":  # "Sick Leave" and the like, in the language of the app
			titles[df.fieldname] = translate(val, lang)
			continue
		try:
			target = frappe.get_meta(df.options)
			if target.title_field and cint(target.show_title_field_in_link):
				titles[df.fieldname] = frappe.db.get_value(df.options, val, target.title_field, cache=True)
		except Exception:
			continue
	return titles


@frappe.whitelist()
def get(doctype, name, lang=None):
	cfg = ensure_engine_access(doctype)
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("read")

	perms = {p: bool(doc.has_permission(p)) for p in ("read", "write", "submit", "cancel", "delete")}
	wf = _workflow(doctype)
	transitions = []
	if wf:
		try:
			from frappe.model.workflow import get_transitions, has_approval_access

			transitions = [
				{"action": t.get("action"), "label": translate(t.get("action"), lang), "next_state": t.get("next_state")}
				for t in get_transitions(doc)
				if has_approval_access(frappe.session.user, doc, t)
			]
		except Exception:
			transitions = []

	layout = form_layout(doctype)
	attachments = frappe.get_all(
		"File",
		filters={"attached_to_doctype": doctype, "attached_to_name": name},
		fields=["name", "file_name", "file_url", "is_private", "file_size", "creation"],
		order_by="creation asc",
	)
	comments = (
		frappe.get_all(
			"Comment",
			filters={"reference_doctype": doctype, "reference_name": name, "comment_type": "Comment"},
			fields=["name", "content", "owner", "creation"],
			order_by="creation asc",
			limit_page_length=100,
		)
		if layout["comments"]
		else []
	)
	for c in comments:
		c["content"] = strip_html_tags(c["content"] or "").strip()
		c["by"] = frappe.db.get_value("User", c["owner"], "full_name", cache=True) or c["owner"]

	return {
		"doc": _doc_payload(doc, lang),
		"title": doc.get_title() or doc.name,
		"permissions": perms,
		"can_edit": bool(cfg["allow_edit"] and perms["write"] and not workflow_blocks_edit(doc)),
		"transitions": transitions,
		"attachments": attachments,
		"comments": comments,
		"activity": _activity(doc, _status_field(doc.meta, wf), lang) if layout["timeline"] else [],
		"link_titles": _link_titles(doc, lang),
		"notice": on_phone(doc, lang),
	}


def _writable(meta, parenttype=None) -> dict:
	"""fieldname -> child doctype (or None) for fields the user may write."""
	wl = _levels(meta, "write", parenttype)
	out = {}
	for df in meta.fields:
		if df.fieldtype in LAYOUT or cint(df.hidden) or cint(df.permlevel) not in wl:
			continue
		if cint(df.read_only) or df.fieldtype in ALWAYS_READ_ONLY:
			continue
		out[df.fieldname] = df.options if df.fieldtype == "Table" else None
	return out


def _child_rows(rows, child_doctype, parenttype) -> list[dict]:
	allowed = _writable(frappe.get_meta(child_doctype), parenttype)
	clean = []
	for row in rows or []:
		item = {k: v for k, v in row.items() if k in allowed and allowed[k] is None}
		if row.get("name") and not str(row["name"]).startswith("new-"):
			item["name"] = row["name"]
		clean.append(item)
	return clean


@frappe.whitelist(methods=["POST"])
def save(doctype, doc, lang=None):
	cfg = ensure_engine_access(doctype)
	data = frappe.parse_json(doc) or {}
	m = frappe.get_meta(doctype)
	writable = _writable(m)

	values = {k: v for k, v in data.items() if k in writable and writable[k] is None}
	tables = {k: _child_rows(data.get(k), child, doctype) for k, child in writable.items() if child and k in data}

	name = data.get("name")
	if name and frappe.db.exists(doctype, name):
		if not cfg["allow_edit"]:
			frappe.throw(_("Editing is disabled for this module."), frappe.PermissionError)
		target = frappe.get_doc(doctype, name)
		target.check_permission("write")
		if workflow_blocks_edit(target):
			frappe.throw(_("This document cannot be edited in its current workflow state."), frappe.PermissionError)
		if cfg["scope"] == "Mine" and not is_hr_admin():
			# the owner of a record can never hand it over to another employee
			values.pop(find_employee_field(doctype, cfg["employee_field"]), None)
		target.update(values)
		for fieldname, rows in tables.items():
			target.set(fieldname, rows)
		target.save()
	else:
		if not cfg["allow_create"]:
			frappe.throw(_("Creating new records is disabled for this module."), frappe.PermissionError)
		frappe.has_permission(doctype, "create", throw=True)

		if cfg["scope"] == "Mine":
			ef = find_employee_field(doctype, cfg["employee_field"])
			emp = get_employee()
			if ef:
				if not emp:
					frappe.throw(_("No active Employee record is linked to your user."), frappe.PermissionError)
				# employees file requests for themselves only; HR may file on behalf of others
				if not (is_hr_admin() and values.get(ef)):
					values[ef] = emp.name

		target = frappe.new_doc(doctype)
		target.update(values)
		for fieldname, rows in tables.items():
			target.set(fieldname, rows)
		target.insert()

	return get(doctype, target.name, lang)


@frappe.whitelist(methods=["POST"])
def action(doctype, name, action, workflow_action=None, lang=None):
	"""submit | cancel | delete | workflow (``workflow_action`` = transition label)."""
	ensure_engine_access(doctype)
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("read")

	if action == "delete":
		frappe.delete_doc(doctype, name)
		return {"deleted": True}
	if action == "submit":
		doc.check_permission("submit")
		doc.submit()
	elif action == "cancel":
		doc.check_permission("cancel")
		doc.cancel()
	elif action == "workflow":
		from frappe.model.workflow import apply_workflow

		apply_workflow(doc, workflow_action)
	else:
		frappe.throw(_("Unsupported action"))
	return get(doctype, name, lang)


@frappe.whitelist(methods=["POST"])
def add_comment(doctype, name, text):
	ensure_engine_access(doctype)
	if not form_layout(doctype)["comments"]:
		frappe.throw(_("Comments are turned off for this document type."), frappe.PermissionError)
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("read")
	text = (text or "").strip()
	if not text:
		frappe.throw(_("Comment cannot be empty"))
	doc.add_comment("Comment", text)
	return True


@frappe.whitelist(methods=["POST"])
def remove_attachment(doctype, name, file):
	ensure_engine_access(doctype)
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("write")
	row = frappe.db.get_value("File", file, ["attached_to_doctype", "attached_to_name"], as_dict=True)
	if not row or row.attached_to_doctype != doctype or row.attached_to_name != name:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	frappe.delete_doc("File", file, ignore_permissions=True)
	return True


@frappe.whitelist()
def link_search(doctype, txt="", filters=None, reference_doctype=None):
	"""Link-field autocomplete using Frappe's own search (respects User Permissions)."""
	from frappe.desk.search import search_link

	results = search_link(
		doctype,
		txt or "",
		filters=frappe.parse_json(filters) if filters else None,
		page_length=15,
		reference_doctype=reference_doctype,
	)
	if isinstance(results, dict):
		results = results.get("results", [])
	return [{"value": r.get("value"), "description": strip_html_tags(r.get("description") or "")} for r in results or []]
