const CONTRACT = "ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_employment_contract.ksa_employment_contract";
const RENEWAL = "Renewal";
const CHANGE = "Change of Terms";
// a change in any of these can change the preview
const WATCHED = [
	"contract_action", "contract_type", "end_date", "effective_from", "probation_days", "notice_days", "renewal_no",
	"first_contract_start", "income_tax_slab", "base", "variable", "leave_category", "tickets_for", "ticket_policy",
	"ticket_destination", "shift_type", "shift_location", "holiday_list",
];

frappe.ui.form.on("KSA Employment Contract", {
	setup(frm) {
		frm.set_query("employee", () => ({ filters: { status: ["!=", "Left"] } }));
		frm.set_query("salary_structure", () => ({
			filters: { company: frm.doc.company || "", docstatus: 1, is_active: "Yes" },
		}));
		frm.set_query("income_tax_slab", () => ({ filters: { currency: frm.doc.currency || "", docstatus: 1 } }));
		frm.set_query("ticket_policy", () => ({
			filters: { disabled: 0, company: ["in", ["", frm.doc.company || ""]] },
		}));
		// the rows follow the salary structure: only the amounts are typed
		frm.set_df_property("salary_amounts", "cannot_add_rows", 1);
		frm.set_df_property("salary_amounts", "cannot_delete_rows", 1);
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
		frm.add_custom_button(__("Settings Guide"), () => frappe.set_route("ksa-settings-guide", "contract"));
		show_leave_days(frm);
		if (frm.doc.docstatus === 0) {
			show_intro(frm);
			preview(frm);
			return;
		}
		show_result(frm);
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

	leave_category: show_leave_days,
});

WATCHED.forEach((field) => frappe.ui.form.on("KSA Employment Contract", field, (frm) => preview(frm)));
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
		// the basic and the variable are typed in the table and kept in their own fields
		const { amount_field, amount } = locals[cdt][cdn];
		if (["base", "variable"].includes(amount_field)) frm.set_value(amount_field, amount);
		preview(frm);
	},
});

const esc = (text) => frappe.utils.escape_html(String(text == null ? "" : text));

// what the employee has now, with the dates of a new contract, a renewal or a change
function prefill(frm, action) {
	frm.filling = true;
	const asked = frappe.call({
		method: `${CONTRACT}.prefill`,
		args: { employee: frm.doc.employee, contract_action: action },
	});
	return Promise.resolve(asked)
		.then((r) => {
			const { family, salary_amounts, __keep_today, ...values } = r.message;
			frm.keep_today = Boolean(__keep_today);
			Object.entries({ family, salary_amounts }).forEach(([field, rows]) => {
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
			frm.refresh_fields();
			preview(frm);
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

// ------------------------------------------------------------------ before and after submitting

const table = (head, rows) => `
	<div style="overflow-x:auto"><table class="table table-bordered" style="margin-bottom:10px;min-width:560px">
		<thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead>
		<tbody>${rows.join("")}</tbody></table></div>`;
const pill = (color, text) => `<span class="indicator-pill ${color}" style="white-space:nowrap">${esc(text)}</span>`;
const box = (color, title, lines) => `
	<div style="border-inline-start:3px solid var(--${color}-500);padding:8px 12px;margin-bottom:10px;background:var(--subtle-fg)">
		<div style="font-weight:600;margin-bottom:4px">${title}</div>
		<ul style="margin:0;padding-inline-start:18px">${lines.map((l) => `<li>${frappe.dom.remove_script_and_style(l)}</li>`).join("")}</ul>
	</div>`;

// the rows change with the structure; what is typed stays, and so does the cell somebody is in
function show_amounts(frm, rows) {
	if (!rows) return;
	const fields = (list) => (list || []).map((row) => row.amount_field).join();
	if (fields(rows) === fields(frm.doc.salary_amounts)) return;
	frm.clear_table("salary_amounts");
	rows.forEach((row) => frm.add_child("salary_amounts", row));
	frm.refresh_field("salary_amounts");
}

function show_salary(frm, salary) {
	const wrapper = frm.get_field("salary_html").$wrapper;
	if (!salary) return wrapper.empty();
	const how = (x) => {
		if (x.later) return __("Calculated in the salary slip");
		if (x.gosi) return x.problem || (x.how ? `${__("Added automatically")} · ${x.how}` : __("Added automatically"));
		const from = x.how ? `<bdi dir="ltr">${esc(x.how)}</bdi>` : __("Fixed amount");
		return x.outside ? `${__("Shown only, not in the total")} · ${from}` : from;
	};
	const side = (title, rows, label, total) => `
		<div style="flex:1 1 300px;min-width:0;border:1px solid var(--border-color);border-radius:10px;overflow:hidden;display:flex;flex-direction:column">
			<div style="padding:8px 14px;font-weight:600;background:var(--subtle-fg)">${title}</div>
			<div style="flex:1">${
				rows
					.map(
						(x) => `<div style="display:flex;justify-content:space-between;gap:14px;padding:8px 14px;border-top:1px solid var(--border-color)">
							<div style="min-width:0;overflow-wrap:anywhere">${esc(x.name)}<div class="text-muted small">${x.gosi ? esc(how(x)) : how(x)}</div></div>
							<div class="${x.outside ? "text-muted" : ""}" style="white-space:nowrap">${esc(x.amount) || "—"}</div></div>`
					)
					.join("") || `<div class="text-muted" style="padding:8px 14px">${__("Nothing")}</div>`
			}</div>
			<div style="display:flex;justify-content:space-between;padding:8px 14px;border-top:1px solid var(--border-color);font-weight:600"><span>${label}</span><span>${esc(total)}</span></div>
		</div>`;
	const unused = salary.not_read.map((x) => `<bdi>${esc(x.label)} (<code>${esc(x.field)}</code>)</bdi>`).join(frappe.utils.is_rtl() ? "، " : ", ");
	wrapper.html(
		(salary.error
			? box("orange", __("The salary can't be calculated"), [esc(salary.error)])
			: `<div class="text-muted small" style="margin-bottom:8px">${__("A full month without absence or additional salaries. The salary slip calculates the same way.")}</div>
				<div style="display:flex;flex-wrap:wrap;gap:12px">
					${side(__("Earnings"), salary.earnings, __("Total Earnings"), salary.gross)}
					${side(__("Deductions"), salary.deductions, __("Total Deductions"), salary.deducted)}
				</div>
				<div style="display:flex;justify-content:space-between;margin-top:12px;padding:11px 14px;border-radius:10px;background:var(--subtle-fg);font-weight:600;font-size:15px">
					<span>${__("Net Salary")}</span><span>${esc(salary.net)}</span></div>`) +
			(unused
				? `<p class="text-muted small" style="margin-top:10px">${__("Not used by this structure: {0}. To pay one, write its field name in the formula of its component.", [unused])}</p>`
				: "")
	);
}

const preview = frappe.utils.debounce((frm) => {
	if (frm.doc.docstatus !== 0 || frm.filling) return;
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
		const { rows, next, salary } = r.message;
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
