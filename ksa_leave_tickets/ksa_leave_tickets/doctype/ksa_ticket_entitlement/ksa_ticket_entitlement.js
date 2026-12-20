frappe.ui.form.on("KSA Ticket Entitlement", {
	refresh(frm) {
		if (frm.doc.status === "Available" && !frm.is_new()) {
			frm.add_custom_button(__("Request Ticket"), () => {
				frappe.new_doc("KSA Ticket Request", { employee: frm.doc.employee, entitlement: frm.doc.name });
			});
		}
	},
});
