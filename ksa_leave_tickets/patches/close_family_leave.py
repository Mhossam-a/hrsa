"""Article 113 gives the 5 days for the spouse, the ascendants and the descendants, so for grandparents and
grandchildren too. The leave was named "(Spouse, Parent or Child)", and the Leave Types store that name in
the field Labor Law Leave. Their own names, the balances and the requests stay as they are."""

import frappe

from ksa_leave_tickets.leaves import CLOSE_FAMILY, KIND

BEFORE = "Bereavement Leave (Spouse, Parent or Child)"


def execute():
	if frappe.db.has_column("Leave Type", KIND):  # an older site gets the field after the patches
		frappe.db.set_value("Leave Type", {KIND: BEFORE}, KIND, CLOSE_FAMILY, update_modified=False)
