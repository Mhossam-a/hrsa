frappe.ui.form.on("KSA Ticket Entitlement", {
	refresh(frm) {
		if (!frm.is_new() && frappe.model.can_write("KSA Ticket Entitlement")) {
			frm.add_custom_button(__("Ticket Ledger"), () => {
				frappe.route_options = { employee: frm.doc.employee, company: frm.doc.company };
				frappe.set_route("query-report", "KSA Ticket Ledger");
			});
		}
		if (frm.doc.status === "Available" && !frm.is_new()) {
			frm.add_custom_button(__("Request Ticket"), () => {
				frappe.new_doc("KSA Ticket Request", { employee: frm.doc.employee, entitlement: frm.doc.name });
			});
		}
	},
});
