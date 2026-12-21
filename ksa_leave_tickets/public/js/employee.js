// End of service, shown once a relieving date is set: the leave settlement (Labor Law Article 111)
// and the final return ticket decision (Article 40).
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
		frm.add_custom_button(__("Return Ticket Decision"), () => {
			frappe.db
				.get_value("KSA Return Ticket Decision", { employee: frm.doc.name, docstatus: ["<", 2] }, "name")
				.then((r) => {
					const name = r.message && r.message.name;
					if (name) {
						frappe.set_route("Form", "KSA Return Ticket Decision", name);
					} else {
						frappe.new_doc("KSA Return Ticket Decision", { employee: frm.doc.name });
					}
				});
		});
	},
});
