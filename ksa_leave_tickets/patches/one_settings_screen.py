"""KSA Leave Settings became KSA HR Settings, the one settings screen of the app (the end-of-service
settings join it in ksa_end_of_service.setup.merge_old_settings). Before the model sync, so the saved
values, comments and custom fields follow the new name."""

import frappe

OLD, NEW = "KSA Leave Settings", "KSA HR Settings"


def execute():
	if not frappe.db.exists("DocType", OLD) or frappe.db.exists("DocType", NEW):
		return
	frappe.rename_doc("DocType", OLD, NEW, force=True)
	# HR's own fields are at permission level 1 now. Permissions changed in the Role Permissions
	# Manager replace the standard ones, so they need the new level too.
	for perm in frappe.get_all(
		"Custom DocPerm", filters={"parent": NEW, "permlevel": 0}, fields=["role", "read", "write"]
	):
		if not frappe.db.exists("Custom DocPerm", {"parent": NEW, "permlevel": 1, "role": perm.role}):
			frappe.get_doc({"doctype": "Custom DocPerm", "parent": NEW, "permlevel": 1, **perm}).insert(
				ignore_permissions=True
			)
	frappe.clear_cache()
