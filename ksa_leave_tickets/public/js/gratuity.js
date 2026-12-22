const AWARD = "ksa_leave_tickets.ksa_end_of_service.award";

// the award by the reason for leaving: only when KSA HR Settings says so (the server does the calculation)
frappe.ui.form.on("Gratuity", {
	refresh: load_rule,
	employee: load_rule,
	ksa_leaving_reason: recalculate,
	ksa_share_by_hand: recalculate,
	ksa_award_share(frm) {
		if (frm.doc.ksa_share_by_hand) recalculate(frm);
	},
	current_work_experience(frm) {
		if (frm.doc.ksa_by_reason && frm.doc.gratuity_rule && frm.ksa_manual) recalculate(frm);
	},
	gratuity_rule: is_manual,
});

function load_rule(frm) {
	if (frm.doc.docstatus !== 0) return;
	is_manual(frm);
	frappe.call({ method: `${AWARD}.leaving_rule`, args: { employee: frm.doc.employee } }).then((r) => {
		const { by_reason, reasons, resignation_letter_date: letter } = r.message;
		if (frm.doc.docstatus !== 0) return;
		if (Boolean(frm.doc.ksa_by_reason) !== by_reason) {
			frm.doc.ksa_by_reason = by_reason ? 1 : 0;
			frm.refresh_fields();
		}
		frm.set_intro("");
		if (!by_reason) return;
		frm.set_df_property("ksa_leaving_reason", "options", ["", ...reasons]);
		if (letter && !frm.doc.ksa_leaving_reason) {
			frm.set_intro(__("This employee has a resignation letter dated {0}. Choose the reason for leaving.", [frappe.datetime.str_to_user(letter)]), "blue");
		}
	});
}

function is_manual(frm) {
	if (!frm.doc.gratuity_rule) return;
	frappe.db
		.get_value("Gratuity Rule", frm.doc.gratuity_rule, "work_experience_calculation_function")
		.then((r) => (frm.ksa_manual = r.message && r.message.work_experience_calculation_function === "Manual"));
}

function recalculate(frm) {
	if (frm.doc.docstatus !== 0 || !frm.doc.ksa_by_reason) return;
	frm.events.calculate_work_experience_and_amount(frm);
}
