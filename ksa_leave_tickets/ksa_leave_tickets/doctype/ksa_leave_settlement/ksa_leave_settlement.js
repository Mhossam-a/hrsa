frappe.ui.form.on("KSA Leave Settlement", {
	setup(frm) {
		frm.set_query("employee", () => ({ filters: { relieving_date: ["is", "set"] } }));
		frm.set_query("salary_component", () => ({ filters: { type: "Earning" } }));
	},
	onload(frm) {
		if (!frm.is_new()) return;
		// show the defaults from the settings before the first save (the server fills them too)
		frappe.db
			.get_value("KSA Leave Settings", "KSA Leave Settings", ["leave_payout_component", "settlement_wage_basis"])
			.then((r) => {
				const s = r.message || {};
				if (!frm.doc.salary_component && s.leave_payout_component) {
					frm.set_value("salary_component", s.leave_payout_component);
				}
				if (!frm.doc.wage_basis && s.settlement_wage_basis) {
					frm.set_value("wage_basis", s.settlement_wage_basis);
				}
			});
	},
	refresh(frm) {
		frm.add_custom_button(__("Settings Guide"), () => frappe.set_route("ksa-settings-guide", "end-of-service"));
		if (frm.doc.docstatus === 0) {
			frm.set_intro(
				frm.is_new()
					? __("Choose the employee and save: the days and the amount are calculated up to the relieving date.")
					: __("Submitting adds the amount to the last salary as an Additional Salary. Save again to recalculate."),
				"blue"
			);
		}
	},
	employee(frm) {
		frm.set_value("payroll_date", null);
	},
});
