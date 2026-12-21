frappe.ui.form.on("KSA Ticket Request", {
	setup(frm) {
		frm.set_query("entitlement", () => ({
			filters: { employee: frm.doc.employee, status: ["in", ["Available", "Requested"]] },
		}));
		frm.set_query("leave_application", () => ({
			filters: { employee: frm.doc.employee, docstatus: ["<", 2], status: ["in", ["Open", "Approved"]] },
		}));
	},
	leave_application(frm) {
		if (!frm.doc.leave_application || frm.doc.settlement !== "Company Booking") return;
		frappe.db.get_value("Leave Application", frm.doc.leave_application, ["from_date", "to_date"]).then((r) => {
			const leave = r.message || {};
			if (!frm.doc.travel_date) frm.set_value("travel_date", leave.from_date);
			if (!frm.doc.return_date) frm.set_value("return_date", leave.to_date);
		});
	},
	employee(frm) {
		if (!frm.doc.employee) return;
		frappe.call({
			method: "ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_ticket_request.ksa_ticket_request.get_available_entitlements",
			args: { employee: frm.doc.employee },
		}).then((r) => {
			const rows = r.message || [];
			if (rows.length && !frm.doc.entitlement) frm.set_value("entitlement", rows[0].name);
			if (!rows.length) frappe.show_alert({ message: __("No available ticket entitlement for this employee"), indicator: "orange" });
		});
	},
	entitlement(frm) {
		frm.clear_table("travellers");
		frm.refresh_field("travellers");
	},
	refresh(frm) {
		if (frm.doc.docstatus === 0 && !frm.is_new()) {
			frm.add_custom_button(__("Refill Travellers"), () => {
				frm.clear_table("travellers");
				frm.save();
			});
		}
		if (frm.doc.additional_salary) {
			frm.add_custom_button(__("Additional Salary"), () => frappe.set_route("Form", "Additional Salary", frm.doc.additional_salary), __("View"));
		}
	},
});
