// The employee's contract: opens the last one (or its draft), or starts one.
frappe.ui.form.on("Employee", {
	refresh(frm) {
		if (frm.is_new() || !frappe.model.can_create("KSA Employment Contract")) return;
		frm.add_custom_button(__("Contract"), () => {
			frappe
				.call({
					method: "ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_employment_contract.ksa_employment_contract.open_for",
					args: { employee: frm.doc.name },
				})
				.then((r) => {
					if (r.message) frappe.set_route("Form", "KSA Employment Contract", r.message);
					else frappe.new_doc("KSA Employment Contract", { employee: frm.doc.name });
				});
		});
	},
});

// The employee's own page (leave, tickets, contract, requests), as HR sees it
frappe.ui.form.on("Employee", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.status !== "Active" || !frappe.user.has_role(["HR Manager", "HR User", "System Manager"])) return;
		frm.add_custom_button(__("Employee Page"), () => {
			frappe.ksa_my_page_of = frm.doc.name;
			frappe.set_route("my-page");
		});
	},
});

// End-of-service leave settlement (Labor Law Article 111): shown once a relieving date is set.
frappe.ui.form.on("Employee", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.relieving_date) return;
		if (!frappe.user.has_role(["HR Manager", "System Manager"])) return;
		frm.add_custom_button(__("Leave Settlement"), () => {
			frappe.db
				.get_value("KSA Leave Settlement", { employee: frm.doc.name, docstatus: ["<", 2] }, "name")
				.then((r) => {
					const name = r.message && r.message.name;
					if (name) {
						frappe.set_route("Form", "KSA Leave Settlement", name);
					} else {
						frappe.new_doc("KSA Leave Settlement", { employee: frm.doc.name });
					}
				});
		});
	},
});
