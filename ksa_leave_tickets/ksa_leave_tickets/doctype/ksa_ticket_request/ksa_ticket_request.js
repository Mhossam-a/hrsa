const REQUEST = "ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_ticket_request.ksa_ticket_request";
const WHO = ["Employee and Family", "Employee Only", "Family Only"];

// The rows of the Travellers table for the choice, at once, so it is clear who gets a ticket
function fill_travellers(frm, choice) {
	const d = frm.doc;
	if (!d.employee || !d.entitlement || d.docstatus) return;
	const args = { employee: d.employee, entitlement: d.entitlement, travelling: choice, travel_date: d.travel_date, name: frm.is_new() ? null : d.name };
	return frappe.call({ method: `${REQUEST}.travellers_for`, args }).then((r) => {
		const { choices, travelling, rows } = r.message;
		show_choices(frm, choices);
		frm.clear_table("travellers");
		rows.forEach((row) => frm.add_child("travellers", row));
		frm.refresh_field("travellers");
		if (d.travelling !== travelling) {
			frm.filling = true; // our own change: the table is filled already
			frm.set_value("travelling", travelling).then(() => (frm.filling = false));
		}
	});
}

function show_choices(frm, choices) {
	const options = WHO.filter((x) => choices.includes(x));
	frm.set_df_property("travelling", "options", ["", ...(options.length ? options : WHO)].join("\n"));
}

function show_left_out(frm) {
	const left = !frm.is_new() && frm.doc.__onload && frm.doc.__onload.left_out;
	if (!left || frm.is_dirty()) return;
	const names = left.names.map((x) => frappe.utils.escape_html(x)).join(__(", "));
	if (left.kept_until) {
		frm.set_intro(__("Not travelling in this request: {0}. Their tickets stay available until {1}.", [names, frappe.datetime.str_to_user(left.kept_until)]), "blue");
	} else {
		frm.set_intro(__("Not travelling in this request: {0}. Their tickets are lost, because the policy does not let the family travel separately.", [names]), "orange");
	}
}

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
			method: `${REQUEST}.get_available_entitlements`,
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
		fill_travellers(frm);
	},
	travelling(frm) {
		if (!frm.filling) fill_travellers(frm, frm.doc.travelling);
	},
	refresh(frm) {
		show_left_out(frm);
		if (frm.is_new() && frm.doc.entitlement && !(frm.doc.travellers || []).length) fill_travellers(frm, frm.doc.travelling);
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
