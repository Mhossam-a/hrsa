"""Per-DocType presentation rules - what the detail / list screens show.

The administrator can hide fields, rename labels and pick the highlighted facts of
any DocType from the control center. Rules live in ``ESS Hub Form Layout``
(one document per DocType). They are presentation only: hiding a field in the app
does not change who may read it - use Frappe permission levels for that.

Layout JSON::

	{
	  "fields":  {"company": {"hidden": 0, "label": "Company", "label_ar": "الشركة"}},
	  "summary": ["from_date", "to_date", "total_leave_days"],
	  "comments": 1, "attachments": 1, "timeline": 1
	}
"""

import json

import frappe
from frappe.utils import cint

from ksa_leave_tickets.ksa_mobile_app.utils import request_cache

LAYOUT_FLAGS = ("comments", "attachments", "timeline")
MAX_SUMMARY = 6

# Fields that only make sense to the system, never to the person reading a request.
TECHNICAL_NAMES = {
	"naming_series",
	"amended_from",
	"user_id",
	"user",
	"sender",
	"letter_head",
	"color",
	"follow_via_email",
	"salary_slip",
	"workflow_state_field",
	"idx",
	"language",
	"print_heading",
	"select_print_heading",
}

# What a request is "about", in order of preference, when no highlights are configured.
SUMMARY_PREFERENCE = (
	"from_date",
	"to_date",
	"start_date",
	"end_date",
	"total_leave_days",
	"leave_type",
	"posting_date",
	"transaction_date",
	"expense_date",
	"attendance_date",
	"amount",
	"advance_amount",
	"total_claimed_amount",
	"total_sanctioned_amount",
	"grand_total",
	"paid_amount",
	"required_by",
	"purpose",
	"shift_type",
	"reason",
)
SUMMARY_TYPES = {"Date", "Datetime", "Currency", "Float", "Int", "Link", "Select", "Percent", "Time", "Data"}


def _clean_text(value, limit=140) -> str:
	return str(value or "").strip()[:limit]


def sanitize(raw, meta=None) -> dict:
	"""Whitelist and normalise a layout dict (also used for what the admin sends)."""
	data = raw
	if isinstance(raw, str):
		try:
			data = json.loads(raw or "{}")
		except ValueError:
			data = {}
	data = data if isinstance(data, dict) else {}

	def known(fieldname) -> bool:
		return meta is None or meta.has_field(fieldname)

	fields = {}
	for fieldname, rule in (data.get("fields") or {}).items():
		if not isinstance(rule, dict) or not isinstance(fieldname, str) or not known(fieldname):
			continue
		clean = {}
		if rule.get("hidden") in (0, 1, True, False, "0", "1"):
			clean["hidden"] = cint(rule["hidden"])
		for key in ("label", "label_ar"):
			if _clean_text(rule.get(key)):
				clean[key] = _clean_text(rule.get(key))
		if clean:
			fields[fieldname] = clean

	summary = []
	for fieldname in data.get("summary") or []:
		if isinstance(fieldname, str) and known(fieldname) and fieldname not in summary:
			summary.append(fieldname)

	out = {"fields": fields, "summary": summary[:MAX_SUMMARY]}
	for flag in LAYOUT_FLAGS:
		out[flag] = 0 if flag in data and not cint(data[flag]) else 1
	return out


LAYOUT_DOCTYPE = "ESS Hub Form Layout"


def _from_doc(doc) -> dict:
	"""ESS Hub Form Layout document -> raw layout dict (see module docstring)."""
	fields, summary = {}, []
	for row in doc.form_fields:
		rule = {}
		if row.visibility == "Hide":
			rule["hidden"] = 1
		elif row.visibility == "Show":
			rule["hidden"] = 0
		if row.label:
			rule["label"] = row.label
		if row.label_ar:
			rule["label_ar"] = row.label_ar
		if rule:
			fields[row.fieldname] = rule
		if cint(row.highlight):
			summary.append(row.fieldname)
	return {
		"fields": fields,
		"summary": summary,
		"comments": cint(doc.show_comments),
		"attachments": cint(doc.show_attachments),
		"timeline": cint(doc.show_timeline),
	}


def form_layout(doctype: str) -> dict:
	"""Sanitised layout configured for ``doctype`` (defaults when nothing is configured)."""
	cache = request_cache("ess_hub_layouts")
	if doctype not in cache:
		raw = None
		if frappe.db.exists(LAYOUT_DOCTYPE, doctype):
			raw = _from_doc(frappe.get_cached_doc(LAYOUT_DOCTYPE, doctype))
		cache[doctype] = sanitize(raw, frappe.get_meta(doctype))
	return cache[doctype]


def is_default(layout: dict) -> bool:
	return not (layout["fields"] or layout["summary"]) and all(layout[f] for f in LAYOUT_FLAGS)


def save_layout(doctype: str, raw) -> dict | None:
	"""Create / update / delete the layout document of ``doctype`` from a layout dict (control center)."""
	meta = frappe.get_meta(doctype)
	clean = sanitize(raw, meta)
	exists = frappe.db.exists(LAYOUT_DOCTYPE, doctype)

	if is_default(clean):
		if exists:
			frappe.delete_doc(LAYOUT_DOCTYPE, doctype, ignore_permissions=True)
		return None

	doc = frappe.get_doc(LAYOUT_DOCTYPE, doctype) if exists else frappe.new_doc(LAYOUT_DOCTYPE)
	doc.reference_doctype = doctype
	doc.show_comments, doc.show_attachments, doc.show_timeline = clean["comments"], clean["attachments"], clean["timeline"]

	# keep the order of the rows a Desk user arranged; rows without any rule are dropped
	names = [r.fieldname for r in doc.form_fields]
	wanted = {**clean["fields"], **{n: clean["fields"].get(n, {}) for n in clean["summary"]}}
	ordered = [n for n in names if n in wanted] + [n for n in wanted if n not in names]
	by_name = {r.fieldname: r for r in doc.form_fields}
	doc.set("form_fields", [])
	for name in ordered:
		rule = clean["fields"].get(name, {})
		row = by_name.get(name)
		values = {
			"fieldname": name,
			"visibility": {1: "Hide", 0: "Show"}.get(rule.get("hidden"), "Auto"),
			"highlight": 1 if name in clean["summary"] else 0,
			"label": rule.get("label") or "",
			"label_ar": rule.get("label_ar") or "",
		}
		if row:
			row.update(values)
			doc.append("form_fields", row)
		else:
			doc.append("form_fields", values)
	doc.flags.ignore_permissions = True
	doc.save() if exists else doc.insert()
	return form_layout(doctype)


def is_technical(df, meta) -> bool:
	"""True for fields that are noise for the reader (series, user ids, raw e-mails ...)."""
	name = df.fieldname
	if name in TECHNICAL_NAMES:
		return True
	# a link to a user whose readable name is stored next to it: show the name, not the e-mail
	return df.fieldtype == "Link" and df.options == "User" and meta.has_field(f"{name}_name")


def must_stay(df, default=None) -> bool:
	"""A required, editable field without a default cannot be hidden - the form could never be saved."""
	return bool(cint(df.reqd)) and not cint(df.read_only) and not (default or df.default)


def auto_summary(meta, hidden: set, exclude: set) -> list[str]:
	"""Highlights when the admin chose none: the dates / amounts a request is mostly about."""
	chosen = [f for f in SUMMARY_PREFERENCE if meta.has_field(f) and f not in hidden and f not in exclude]
	if len(chosen) < 3:
		for df in meta.fields:
			if (
				cint(df.in_list_view)
				and df.fieldtype in SUMMARY_TYPES
				and df.fieldname not in chosen
				and df.fieldname not in hidden
				and df.fieldname not in exclude
				and not cint(df.hidden)
			):
				chosen.append(df.fieldname)
			if len(chosen) >= 4:
				break
	return chosen[:4]


def hidden_fields(meta, layout: dict) -> set[str]:
	"""Fields the reader will not see: hidden by the admin, or technical and not overridden."""
	rules = layout["fields"]
	return {
		df.fieldname
		for df in meta.fields
		if rules.get(df.fieldname, {}).get("hidden") == 1
		or ("hidden" not in rules.get(df.fieldname, {}) and is_technical(df, meta))
	}


def summary_for(meta, layout: dict, exclude: set) -> list[str]:
	"""Highlights: the admin's choice, else an automatic pick."""
	return layout["summary"] or auto_summary(meta, hidden_fields(meta, layout), exclude)
