frappe.ui.form.on("ESS Hub Form Layout", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Load Fields"), () => {
			frappe.call({
				method: "ksa_leave_tickets.ksa_mobile_app.doctype.ess_hub_form_layout.ess_hub_form_layout.load_fields",
				args: { doctype: frm.doc.reference_doctype, existing: (frm.doc.form_fields || []).map((r) => r.fieldname) },
				freeze: true,
			}).then((r) => {
				const rows = r.message || [];
				rows.forEach((row) => frm.add_child("form_fields", row));
				frm.refresh_field("form_fields");
				frappe.show_alert({ message: __("{0} fields added", [rows.length]), indicator: "green" });
			});
		});
		frm.add_custom_button(__("Open in App"), () => window.open("/ess/m/" + encodeURIComponent(frm.doc.reference_doctype), "_blank"));
	},
});
