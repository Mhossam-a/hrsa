// Final return ticket (Labor Law Article 40): the server decides who pays from the facts below.
frappe.ui.form.on("KSA Return Ticket Decision", {
	setup(frm) {
		frm.set_query("employee", () => ({ filters: { relieving_date: ["is", "set"] } }));
		frm.set_query("leaving_reason", () => ({ filters: { disabled: 0 } }));
	},
	leaving_reason(frm) {
		if (!frm.doc.leaving_reason) return;
		frappe.db.get_value("KSA Ticket Leaving Reason", frm.doc.leaving_reason, ["initiated_by", "legitimate"]).then((r) => {
			const reason = r.message || {};
			frm.set_value("is_legitimate_reason", reason.initiated_by !== "Employee" ? "" : reason.legitimate ? "Yes" : "No");
		});
	},
	refresh(frm) {
		frm.dashboard.clear_headline(); // a save refreshes the form twice, and each headline would stay
		if (frm.doc.paid_by) {
			const color = { Company: "blue", Employee: "orange", "No Ticket": "gray", "On Hold": "yellow" }[frm.doc.paid_by];
			frm.dashboard.set_headline_alert(
				`<span class="indicator ${color}">${__("Ticket paid by: {0}", [__(frm.doc.paid_by)])}</span> ${frappe.utils.escape_html(frm.doc.basis || "")}`
			);
		}
		if (frm.doc.employee && !frm.is_new()) {
			frm.add_custom_button(__("Employee"), () => frappe.set_route("Form", "Employee", frm.doc.employee), __("View"));
		}
	},
});
