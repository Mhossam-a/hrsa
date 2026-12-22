import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

from ksa_leave_tickets.ksa_mobile_app.layout import MAX_SUMMARY, is_technical, must_stay
from ksa_leave_tickets.ksa_mobile_app.utils import only_hr_admin

SKIP = ("Section Break", "Column Break", "Tab Break", "HTML", "Button", "Heading", "Image", "Fold", "Table")


class ESSHubFormLayout(Document):
	def validate(self):
		meta = frappe.get_meta(self.reference_doctype)
		seen = set()
		for row in self.form_fields:
			if not meta.has_field(row.fieldname):
				frappe.throw(_("Row #{0}: {1} is not a field of {2}").format(row.idx, row.fieldname, self.reference_doctype))
			if row.fieldname in seen:
				frappe.throw(_("Row #{0}: {1} is listed twice").format(row.idx, row.fieldname))
			seen.add(row.fieldname)

			df = meta.get_field(row.fieldname)
			row.field_label = df.label or df.fieldname
			row.hint = (
				_("Required: cannot be hidden")
				if must_stay(df)
				else _("Technical: hidden automatically")
				if is_technical(df, meta)
				else ""
			)
			if row.visibility == "Hide" and must_stay(df):
				frappe.msgprint(
					_("Row #{0}: {1} is required and has no default, so it stays visible.").format(row.idx, row.fieldname),
					indicator="orange",
					alert=True,
				)
			if row.visibility == "Hide" and cint(row.highlight):
				row.highlight = 0

		if sum(cint(r.highlight) for r in self.form_fields) > MAX_SUMMARY:
			frappe.throw(_("Choose at most {0} highlighted fields").format(MAX_SUMMARY))

	def on_update(self):
		frappe.local.ess_hub_layouts = {}

	def on_trash(self):
		frappe.local.ess_hub_layouts = {}


@frappe.whitelist()
def load_fields(doctype, existing=None):
	"""Rows for every field of ``doctype`` that is not in the table yet (Load Fields button)."""
	only_hr_admin()
	have = set(frappe.parse_json(existing) if isinstance(existing, str) else existing or [])
	meta = frappe.get_meta(doctype)
	rows = []
	for df in meta.fields:
		if df.fieldtype in SKIP or df.hidden:
			continue
		if df.fieldname in have:
			continue
		rows.append(
			{
				"fieldname": df.fieldname,
				"field_label": df.label or df.fieldname,
				"visibility": "Auto",
				"hint": _("Required: cannot be hidden")
				if must_stay(df)
				else _("Technical: hidden automatically")
				if is_technical(df, meta)
				else "",
			}
		)
	return rows
