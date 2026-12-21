frappe.ui.form.on("KSA Ticket Policy", {
	refresh(frm) {
		frm.add_custom_button(__("Settings Guide"), () => frappe.set_route("ksa-settings-guide", "ticket-policy"));
		if (frm.is_new() || frm.doc.disabled) return;
		frm.add_custom_button(__("Entitlements"), () =>
			frappe.set_route("List", "KSA Ticket Entitlement", { ticket_policy: frm.doc.name }), __("View"));
		if (frappe.user.has_role(["HR Manager", "System Manager"])) {
			// braces: a returned frappe.call (jQuery Deferred, no .finally) breaks Frappe's button handling
			frm.add_custom_button(__("Generate Entitlements Now"), () => {
				frappe.call({
					method: "ksa_leave_tickets.tickets.entitlements.generate_now",
					args: { policy: frm.doc.name },
					freeze: true,
					callback: (r) => frappe.show_alert({
						message: __("Started in the background for {0} employee(s). Open the entitlements in a minute.", [r.message]),
						indicator: "green",
					}, 7),
				});
			});
		}
	},
});
