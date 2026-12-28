const CONTRACT = "ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_employment_contract.ksa_employment_contract";
const RENEWAL = "Renewal";
const CHANGE = "Change of Terms";
// a change in any of these can change the preview
const WATCHED = [
	"id_number", "iqama_expiry",
	"contract_action", "contract_type", "end_date", "renews", "effective_from", "probation_days", "notice_days", "renewal_no",
	"first_contract_start", "income_tax_slab", "base", "variable", "leave_category", "leave_policy", "tickets_for",
	"ticket_policy", "ticket_destination", "shift_type", "shift_location", "holiday_list",
];

frappe.ui.form.on("KSA Employment Contract", {
	setup(frm) {
		frm.set_query("employee", () => ({ filters: { status: ["!=", "Left"] } }));
		frm.set_query("salary_structure", () => ({
			filters: { company: frm.doc.company || "", docstatus: 1, is_active: "Yes" },
		}));
		frm.set_query("leave_policy", () => ({ filters: { docstatus: 1 } }));
		frm.set_query("income_tax_slab", () => ({ filters: { currency: frm.doc.currency || "", docstatus: 1 } }));
		frm.set_query("ticket_policy", () => ({
			filters: { disabled: 0, company: ["in", ["", frm.doc.company || ""]] },
		}));
		ksa.salary.setup(frm, "salary_amounts");
		frappe.meta.docfield_map["KSA Contract Term"].for_new.hidden = 1; // a matter of the settings
		if (!frappe.model.can_read("Holiday List") && !frappe.model.can_select("Holiday List")) {
			// ERPNext 15 opens the holiday lists to HR Managers only, and an HR User prepares contracts too
			frm.set_query("holiday_list", () => ({ query: `${CONTRACT}.holiday_lists` }));
			frm.set_df_property("holiday_list", "ignore_link_validation", 1);
			frm.set_df_property("holiday_list", "only_select", 1);
		}
	},

	onload(frm) {
		// opened from the employee or from another contract
		if (frm.is_new() && frm.doc.employee && !frm.doc.amended_from && !frm.doc.start_date) {
			prefill(frm, frm.doc.contract_action);
		}
	},

	refresh(frm) {
		frm.salary_shown = null;
		frm.add_custom_button(__("Settings Guide"), () => frappe.set_route("ksa-settings-guide", "contract"));
		show_leave_days(frm);
		show_leaves(frm);
		show_print(frm);
		show_terms(frm);
		if (frm.doc.docstatus === 0) {
			show_intro(frm);
			preview(frm);
			return;
		}
		show_result(frm);
	},

	// the salary slip would be short, so submitting asks first
	async before_submit(frm) {
		const shown = frm.salary_shown || (await frappe.xcall(`${CONTRACT}.preview`, { doc: frm.doc })).salary; // still on its way
		const { not_paid = [], net } = shown || {};
		if (!not_paid.length) return;
		const what = not_paid.map((x) => `<b>${esc(x.label)} ${esc(x.amount)}</b>`).join(comma());
		const says = [__("Not in this salary: {0}.", [what])];
		if (net) says.push(__("The net salary is {0}.", [`<b>${esc(net)}</b>`]));
		return new Promise((done) => {
			frappe.confirm(
				`${says.join(" ")}<br>${__("Submit the contract anyway?")}`,
				done,
				() => {
					frappe.validated = false;
					done();
				}
			);
		});
	},

	employee(frm) {
		if (frm.doc.employee && !frm.filling) prefill(frm);
	},

	contract_action(frm) {
		if (frm.doc.employee && !frm.filling) prefill(frm, frm.doc.contract_action);
	},

	start_date(frm) {
		if (frm.filling || !frm.doc.start_date) return preview(frm);
		const start = frm.doc.start_date;
		const values = {};
		if (frm.doc.contract_type === "Fixed Term" && !frm.doc.end_date) {
			values.end_date = frappe.datetime.add_days(frappe.datetime.add_months(start, 12), -1);
		}
		const today = frappe.datetime.get_today();
		// a contract that started before today does not move back what is already running
		if (frm.keep_today !== undefined) values.effective_from = frm.keep_today && start < today ? today : start;
		// a saved draft or a copy: the date somebody chose stays while it is inside the contract
		else if (!frm.doc.effective_from || frm.doc.effective_from < start) values.effective_from = start;
		frm.set_value(values).then(() => preview(frm));
	},

	salary_structure(frm) {
		if (frm.filling) return;
		if (!frm.doc.salary_structure) {
			frm.clear_table("salary_amounts");
			frm.refresh_field("salary_amounts");
			return preview(frm);
		}
		frappe.db.get_value("Salary Structure", frm.doc.salary_structure, "currency").then((r) => {
			frm.set_value("currency", r.message && r.message.currency).then(() => preview(frm));
		});
	},

	renews(frm) {
		if (frm.doc.renews && !frm.doc.renewal_notice_days) frm.set_value("renewal_notice_days", 60);
	},

	leave_category: show_leave_days,
	leave_policy: show_leaves,
});

WATCHED.forEach((field) => frappe.ui.form.on("KSA Employment Contract", field, (frm) => preview(frm)));
["salary_structure", "holiday_list", "work_city", "daily_hours", "signed_copy"].forEach((field) =>
	frappe.ui.form.on("KSA Employment Contract", field, (frm) => show_print(frm))
);
frappe.ui.form.on("KSA Employee Dependent", {
	family_add: (frm) => preview(frm),
	family_remove: (frm) => preview(frm),
	dependent_name: (frm) => preview(frm),
	relation: (frm) => preview(frm),
	date_of_birth: (frm) => preview(frm),
	ticket_eligible: (frm) => preview(frm),
});

frappe.ui.form.on("KSA Contract Salary Amount", {
	amount(frm, cdt, cdn) {
		if (frm.doctype !== "KSA Employment Contract") return; // the job offer has this table too
		// the basic and the variable are typed in the table and kept in their own fields
		const { amount_field, amount } = locals[cdt][cdn];
		if (["base", "variable"].includes(amount_field)) frm.set_value(amount_field, amount);
		preview(frm);
	},
});

const esc = (text) => frappe.utils.escape_html(String(text == null ? "" : text));
const comma = () => (frappe.utils.is_rtl() ? "، " : ", ");

// what the employee has now, with the dates of a new contract, a renewal or a change
function prefill(frm, action) {
	frm.filling = true;
	const asked = frappe.call({
		method: `${CONTRACT}.prefill`,
		args: { employee: frm.doc.employee, contract_action: action },
	});
	return Promise.resolve(asked)
		.then((r) => {
			const { family, salary_amounts, extra_terms, __keep_today, ...values } = r.message;
			frm.keep_today = Boolean(__keep_today);
			Object.entries({ family, salary_amounts, extra_terms }).forEach(([field, rows]) => {
				frm.clear_table(field);
				(rows || []).forEach((row) => frm.add_child(field, row));
				frm.refresh_field(field);
			});
			return frm.set_value(values);
		})
		.finally(() => {
			frm.filling = false;
			show_intro(frm);
			show_leave_days(frm);
			show_leaves(frm);
			frm.refresh_fields();
			preview(frm);
			show_print(frm);
		});
}

function show_intro(frm) {
	frm.set_intro(""); // ERPNext 15 adds a line on every refresh
	frm.set_intro(
		frm.doc.employee
			? __("The fields show what the employee has now. Change what is different; an empty part is not touched.")
			: __("Choose the employee: the fields are filled with what the employee has now."),
		"blue"
	);
}

function show_leave_days(frm) {
	const wrapper = frm.get_field("leave_html").$wrapper.empty();
	const category = frm.doc.leave_category;
	if (!category) return;
	frappe.call({ method: `${CONTRACT}.leave_days`, args: { category } }).then((r) => {
		if (frm.doc.leave_category === category) {
			wrapper.html(`<div class="text-muted" style="padding-top:26px">${esc(r.message)}</div>`);
		}
	});
}

// what the Leave Policy gives: each leave, its days and how they are paid
function show_leaves(frm) {
	const wrapper = frm.get_field("policy_html").$wrapper.empty();
	const leave_policy = frm.doc.leave_policy;
	if (!leave_policy) return;
	frappe.call({ method: `${CONTRACT}.leaves_in`, args: { leave_policy } }).then((r) => {
		if (frm.doc.leave_policy !== leave_policy) return;
		const lines = r.message.map((x) => `<tr><td>${esc(x.leave)}</td><td>${x.days}</td><td>${esc(x.pay)}</td></tr>`);
		wrapper.html(table([__("Leave"), __("Days"), __("Pay of the Days")], lines, 0));
	});
}

// ------------------------------------------------------------------ before and after submitting

const table = (head, rows, width = 560) => `
	<div style="overflow-x:auto"><table class="table table-bordered" style="margin-bottom:10px;min-width:${width}px">
		<thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead>
		<tbody>${rows.join("")}</tbody></table></div>`;
const pill = (color, text) => `<span class="indicator-pill ${color}" style="white-space:nowrap">${esc(text)}</span>`;
const box = (...args) => ksa.salary.box(...args); // public/js/salary_box.js
const show_amounts = (frm, rows) => ksa.salary.show_amounts(frm, "salary_amounts", rows);

function show_salary(frm, salary) {
	frm.salary_shown = salary;
	ksa.salary.show(frm.get_field("salary_html").$wrapper, salary, frm.doc.salary_structure, {
		frm,
		reload: () => (frm.doc.docstatus === 0 ? preview(frm) : show_result(frm)),
	});
}

const preview = frappe.utils.debounce((frm) => {
	if (frm.doc.docstatus !== 0 || frm.filling || !frm.fields_dict.result_html) return; // the family is a table of the Employee too
	const wrapper = frm.get_field("result_html").$wrapper;
	if (!frm.doc.employee || !frm.doc.start_date) {
		const text = frm.doc.employee ? __("Enter the start date of the contract to see what will change.") : __("Choose an employee first.");
		wrapper.html(`<p class="text-muted">${text}</p>`);
		show_salary(frm);
		return;
	}
	const asked = (frm.preview_no = (frm.preview_no || 0) + 1);
	frappe
		.call({ method: `${CONTRACT}.preview`, args: { doc: frm.doc }, type: "POST", quiet: true })
		.then((r) => {
			if (asked !== frm.preview_no || frm.doc.docstatus !== 0) return; // a newer one is on its way
			const { rows, problems, notes, amounts, salary } = r.message;
			show_amounts(frm, amounts);
			show_salary(frm, salary);
			const lines = rows.map((x) => {
				const same = !x.action;
				return `<tr${same ? ' class="text-muted"' : ""}>
					<td>${esc(x.item)}</td><td>${esc(x.old) || "—"}</td>
					<td>${same ? esc(x.new) : `<b>${esc(x.new)}</b>`}</td>
					<td style="white-space:nowrap">${same ? "" : esc(x.from_date)}</td>
					<td>${same ? __("No change") : esc(x.action)}</td></tr>`;
			});
			wrapper.html(
				(problems.length ? box("red", __("Fix this before submitting"), problems) : "") +
					(notes.length ? box("orange", __("Please note"), notes) : "") +
					table([__("Item"), __("Now"), __("In the Contract"), __("From"), __("What Happens on Submit")], lines)
			);
		});
}, 400);

function show_result(frm) {
	const wrapper = frm.get_field("result_html").$wrapper;
	frappe.call({ method: `${CONTRACT}.result`, args: { name: frm.doc.name } }).then((r) => {
		const { rows, next, amounts, salary } = r.message;
		show_amounts(frm, amounts);
		show_salary(frm, salary);
		add_buttons(frm, next);
		if (!rows.length) {
			wrapper.html(`<p class="text-muted">${__("Nothing changed: the employee already had these terms.")}</p>`);
			return;
		}
		const color = { Done: "green", Waiting: "orange", Undone: "gray", "Left As Is": "blue" };
		const lines = rows.map((x) => {
			const gone = x.docstatus === 2 ? __("Cancelled") : x.docstatus === "deleted" ? __("Deleted") : "";
			const link = !x.reference_name
				? ""
				: x.docstatus === "deleted"
					? esc(x.reference_name)
					: `<a href="${frappe.utils.get_form_link(x.reference_doctype, x.reference_name)}">${esc(x.reference_name)}</a>`;
			return `<tr><td>${esc(x.item)}</td><td>${esc(x.old) || "—"}</td><td><b>${esc(x.new)}</b></td>
				<td style="white-space:nowrap">${esc(x.from_date)}</td>
				<td>${link}${gone ? ` <span class="text-muted">(${gone})</span>` : ""}</td>
				<td>${pill(color[x.result], __(x.result))}</td></tr>`;
		});
		const waiting = rows.some((x) => x.result === "Waiting");
		wrapper.html(
			(waiting ? `<p class="text-muted">${__("The waiting lines are applied on their date by the daily job.")}</p>` : "") +
				table([__("Item"), __("Before"), __("After"), __("From"), __("Document"), __("Result")], lines)
		);
	});
}

function add_buttons(frm, next) {
	if (frm.doc.docstatus !== 1) return;
	if (next) {
		frm.set_intro(
			__("This contract is followed by {0}.", [`<a href="${frappe.utils.get_form_link(frm.doctype, next)}">${esc(next)}</a>`]),
			"blue"
		);
		return;
	}
	if (!frappe.model.can_create(frm.doctype)) return;
	const start = (action) => frappe.new_doc(frm.doctype, { employee: frm.doc.employee, contract_action: action });
	if (frm.doc.contract_type === "Fixed Term") frm.add_custom_button(__("Renew"), () => start(RENEWAL)).addClass("btn-primary");
	frm.add_custom_button(__("Change Terms"), () => start(CHANGE));
}

// ------------------------------------------------------------------------- the printed contract

// what is still empty on the paper, and the steps until it is signed by both
const show_print = frappe.utils.debounce((frm) => {
	const { doc } = frm;
	if (frm.filling) return;
	if (!doc.employee || !doc.start_date || doc.docstatus === 2) return frm.get_field("print_html").$wrapper.empty();
	const asked = (frm.print_no = (frm.print_no || 0) + 1);
	frappe.call({ method: `${CONTRACT}.print_state`, args: { doc }, type: "POST", quiet: true }).then((r) => {
		if (asked !== frm.print_no) return;
		const label = (field) => `<b>${__(frappe.meta.get_label(frm.doctype, field))}</b>`;
		const signed = doc.docstatus === 1 && doc.signed_copy;
		const qiwa = __("Document the contract on Qiwa and write its number in {0}. The paper does not replace that.", [label("contract_number")]);
		const steps = {
			draft: [__("This is a draft, so the paper says it is for review. Submit the contract, then print the one to sign.")],
			signed: [...(doc.contract_number ? [] : [qiwa]), __("If you print it again, the details of the employee and the company are the ones of today.")],
			ready: [
				`1. ${__("Print two copies, and both sides sign them.")}`,
				`2. ${__("Scan a signed copy and attach it in {0}.", [label("signed_copy")])}`,
				`3. ${qiwa}`,
			],
		}[doc.docstatus === 0 ? "draft" : signed ? "signed" : "ready"];
		ksa.paper.show(frm, "print_html", {
			// what was still empty was written by hand before they signed
			state: signed ? { ...r.message, missing: [], wishes: [], notes: [] } : r.message,
			file: signed,
			own: __("This contract"),
			person: doc.employee_name,
			ready: signed
				? __("The signed copy is attached, so what is printed on it stays as it was signed.")
				: __("Nothing is missing on the printed contract."),
			steps,
			fill: (values) => frappe.xcall(`${CONTRACT}.fill_in`, { doc: frm.doc, values }),
			reload: () => show_print(frm),
			guide: "print-contract",
			email: {
				label: __("Email It to the Employee"),
				recipient: r.message && r.message.email,
				subject: __("Employment contract {0}", [doc.name]),
				message: doc.docstatus === 0 ? __("Please review the attached employment contract.") : __("Please find your employment contract attached."),
			},
		});
	});
}, 500);

function show_terms(frm) {
	const { grid } = frm.get_field("extra_terms");
	const for_new = grid.get_docfield("for_new"); // the first contract that is opened was drawn before ``setup``
	if (!for_new.hidden) {
		for_new.hidden = 1;
		grid.reset_grid();
	}
	grid.add_custom_button(__("Add Saved Terms"), () => add_terms(frm)).toggle(frm.doc.docstatus < 2 && !frm.doc.signed_copy);
}

function add_terms(frm) {
	frappe.xcall(`${CONTRACT}.terms_to_add`).then((saved) => {
		const have = (frm.doc.extra_terms || []).map((x) => x.text);
		const rows = saved.filter((x) => !have.includes(x.text));
		if (!rows.length) {
			const where = `<b>${__("KSA HR Settings")} › ${__("Contracts")} › ${__("Additional Terms")}</b>`;
			return frappe.msgprint(
				saved.length ? __("Every saved term is in this contract already.") : __("No terms are saved yet. Add them once in {0}, and every contract can use them.", [where])
			);
		}
		ksa.paper.choose_terms(rows, {
			add(chosen) {
				chosen.forEach((x) => frm.add_child("extra_terms", x));
				frm.refresh_field("extra_terms");
				frm.dirty();
			},
		});
	});
}
