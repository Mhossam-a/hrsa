"""The Mobile App tab of KSA HR Settings: its checks, and the buttons on the tab."""

import re

import frappe
from frappe import _
from frappe.utils import cint, flt

from ksa_leave_tickets.ksa_mobile_app.utils import only_hr_admin

HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}){1,2}$")


def validate(settings):
	for field in ("primary_color", "accent_color"):
		value = (settings.get(field) or "").strip()
		if value and not HEX.match(value):
			frappe.throw(_("{0} must be a hex color such as #0F766E").format(_(settings.meta.get_label(field))))

	if cint(settings.enable_geofence):
		if not (flt(settings.office_latitude) or flt(settings.office_longitude)):
			frappe.throw(_("Set the workplace latitude and longitude to use the geofence."))
		if cint(settings.geofence_radius) < 20:
			frappe.throw(_("Geofence radius must be at least 20 meters (GPS accuracy)."))

	seen = set()
	for row in settings.modules or []:
		key = (row.module_type, row.builtin_key if row.module_type == "Built-in" else row.reference_doctype)
		if key in seen:
			frappe.throw(_("Row #{0}: {1} is already in the list").format(row.idx, key[1]))
		seen.add(key)


@frappe.whitelist()
def reset_default_modules():
	"""Desk button: put the recommended screens back (keeps the other rows)."""
	only_hr_admin()
	from ksa_leave_tickets.ksa_mobile_app.setup import seed_default_modules

	return {"added": seed_default_modules(only_missing=True)}
