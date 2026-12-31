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
		frm.ksa_letter = by_reason ? letter : null;
		if (by_reason) frm.set_df_property("ksa_leaving_reason", "options", ["", ...reasons]);
		show_intro(frm);
	});
}

// What the award can't be calculated without comes first, then the resignation letter
function show_intro(frm) {
	frm.set_intro("");
	const missing = (frm.ksa_missing || []).join(" ");
	if (missing) frm.set_intro(frappe.utils.escape_html(missing), "orange");
	else if (frm.ksa_letter && !frm.doc.ksa_leaving_reason) {
		frm.set_intro(__("This employee has a resignation letter dated {0}. Choose the reason for leaving.", [frappe.datetime.str_to_user(frm.ksa_letter)]), "blue");
	}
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

// ---- the employee's account with the company, settled with the award (the server does the calculation too)
const ACCOUNT = "ksa_leave_tickets.ksa_end_of_service.final_account";
const SLIP = "Salary Slip";

frappe.ui.form.on("Gratuity", {
	refresh(frm) {
		const table = frm.get_field("ksa_account_rows");
		["cannot_add_rows", "cannot_delete_rows", "cannot_delete_all_rows"].forEach((x) => (table.df[x] = true));
		table.grid.refresh();
		if (frm.doc.docstatus === 0) frm.doc.ksa_pay_by = paid_by(frm);
		frm.refresh_field("ksa_pay_by");
		if (frm.doc.docstatus !== 0) show_columns(frm);
		load_account(frm);
	},
	employee(frm) {
		frm.ksa_missing = [];
		frm.clear_table("ksa_account_rows");
		["ksa_award_due", "ksa_award_total", "ksa_from_salary", "ksa_still_owed"].forEach((x) => (frm.doc[x] = 0));
		show_net(frm);
		load_account(frm);
	},
	ksa_pay_by(frm) {
		frm.set_value("pay_via_salary_slip", frm.doc.ksa_pay_by === SLIP ? 1 : 0);
		if (frm.doc.ksa_pay_by === SLIP && !frm.doc.payroll_date) {
			frappe.db.get_value("Employee", frm.doc.employee, "relieving_date").then((r) => frm.set_value("payroll_date", r.message.relieving_date));
		}
	},
	pay_via_salary_slip(frm) {
		if (frm.doc.ksa_pay_by !== paid_by(frm)) frm.set_value("ksa_pay_by", paid_by(frm));
		show_net(frm);
	},
});

frappe.ui.form.on("KSA Account Balance", {
	settle(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		const amount = Math.min(Math.max(flt(row.settle, 2), 0), row.not_here ? 0 : flt(row.balance));
		if (amount !== flt(row.settle, 2)) {
			frappe.show_alert({ message: row.not_here || __("The balance is {0}", [format_currency(row.balance)]), indicator: "orange" });
		}
		row.settle = amount;
		row.by_hand = 1;
		show_net(frm);
	},
});

const paid_by = (frm) => (frm.doc.pay_via_salary_slip ? SLIP : "Payment Entry");

// The balances don't wait for the award: they show as soon as the employee is chosen, even when the award
// can't be calculated yet. Once it is, the server sends the rows with it.
function load_account(frm) {
	const checks = frm.get_field("ksa_checks_html");
	checks.$wrapper.empty();
	const employee = frm.doc.employee;
	if (!employee || frm.doc.docstatus !== 0 || !frm.perm[0].write) return;
	frappe.call({ method: `${ACCOUNT}.get`, args: { employee, award: frm.doc.ksa_award_due || 0 } }).then((r) => {
		if (!r.message || frm.doc.employee !== employee || frm.doc.docstatus !== 0) return;
		show_checks(checks.$wrapper, r.message.checks);
		frm.ksa_missing = r.message.checks.filter((x) => x.needed && !x.done).map((x) => x.text);
		show_intro(frm);
		if ((frm.doc.ksa_account_rows || []).length || !r.message.rows.length) return show_columns(frm);
		r.message.rows.forEach((row) => frm.add_child("ksa_account_rows", row));
		show_columns(frm);
		show_net(frm);
		if (!frm.is_new()) frm.dirty(); // a draft from before: the balances are saved with it first
	});
}

// Without an Employee Advance document, its empty column gives its place to the name of the account
function show_columns(frm) {
	const { grid } = frm.get_field("ksa_account_rows");
	const documents = (frm.doc.ksa_account_rows || []).some((r) => r.employee_advance);
	grid.update_docfield_property("employee_advance", "in_list_view", documents ? 1 : 0);
	grid.update_docfield_property("account", "columns", documents ? 2 : 4);
	grid.reset_grid();
}

function show_net(frm) {
	const { doc } = frm;
	const sum = (side, field) => (doc.ksa_account_rows || []).filter((r) => r.side === side).reduce((total, r) => total + flt(r[field]), 0);
	doc.ksa_award_total = flt(doc.ksa_award_due);
	doc.ksa_added = flt(sum("To the Employee", "settle"), 2);
	doc.ksa_deducted = flt(sum("By the Employee", "settle"), 2);
	doc.ksa_still_owed = flt(sum("By the Employee", "balance") - doc.ksa_deducted, 2);
	const net = flt(doc.ksa_award_total + doc.ksa_added - doc.ksa_deducted, 2);
	doc.amount = doc.ksa_net_pay = Math.max(net, 0);
	doc.ksa_from_salary = Math.max(-net, 0);
	frm.refresh_fields();
	if (doc.ksa_from_salary && !doc.pay_via_salary_slip) {
		frappe.show_alert({
			message: __("More is deducted than there is to pay. Choose Salary Slip in How It Is Paid to take the rest from the last salary."),
			indicator: "orange",
		});
	}
}

function show_checks(wrapper, checks) {
	const esc = frappe.utils.escape_html;
	wrapper.html(`<div class="ksa-checks">${checks
		.map(
			(x, i) => `<p style="margin-bottom: 6px"><span class="indicator ${x.done ? "green" : "orange"}"></span>
				<a href="#" data-check="${i}">${esc(x.text)}</a></p>`
		)
		.join("")}</div>`);
	wrapper.find("a[data-check]").on("click", (e) => {
		e.preventDefault();
		const [kind, doctype, about] = checks[e.currentTarget.dataset.check].route;
		if (kind === "New") return frappe.new_doc(doctype, about);
		if (kind === "Allow") return allow_submit();
		if (kind === "List") frappe.route_options = about || {};
		frappe.set_route(kind, doctype, ...(kind === "Form" ? [about] : []));
	});
}

function allow_submit() {
	if (!frappe.user.has_role("System Manager")) {
		return frappe.msgprint(__("Ask a System Manager to open this screen and press it."));
	}
	frappe.confirm(__("Let the HR Manager role submit and cancel the gratuity?"), () =>
		frappe.call({ method: `${ACCOUNT}.allow_submit`, freeze: true }).then(() => {
			frappe.show_alert({ message: __("Done. The page loads again."), indicator: "green" });
			setTimeout(() => window.location.reload(), 1200);
		})
	);
}
