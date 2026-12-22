const ENGINE = "ksa_leave_tickets.accrual.engine";

const EOSB = "ksa_leave_tickets.ksa_end_of_service";
const BY_REASON = "By the Reason for Leaving";

frappe.ui.form.on("KSA HR Settings", {
	setup(frm) {
		const company_only = (doc, cdt, cdn) => ({ filters: { company: locals[cdt][cdn].company, is_group: 0 } });
		[
			"cost_center",
			"default_expense_account",
			"default_provision_account",
			"leave_expense_account",
			"leave_provision_account",
			"opening_counter_account",
		].forEach((field) => frm.set_query(field, "company_accounts", company_only));
	},

	refresh(frm) {
		frm.set_query("annual_leave_type", () => ({
			filters: { is_lwp: 0, is_earned_leave: 0, is_compensatory: 0 },
		}));

		if (frm.doc.enabled) {
			frm.add_custom_button(__("Run Now"), () => run(frm), __("Accrual"));
			frm.add_custom_button(__("Recalculate From Month"), () => recalculate(frm), __("Accrual"));
		}
		frm.add_custom_button(__("Explain One Employee"), () => explain(), __("Accrual"));
		frm.add_custom_button(__("Accrual Log"), () => frappe.set_route("List", "KSA Leave Accrual Log"), __("View"));
		frm.add_custom_button(__("Accrual Statement"), () =>
			frappe.set_route("query-report", "KSA Leave Accrual Statement"), __("View"));
		frm.add_custom_button(__("Settings Guide"), () => frappe.set_route("ksa-settings-guide", "leave-settings"));

		const mode = frm.doc.enabled ? frm.doc.mode : __("Disabled");
		frm.dashboard.clear_headline();
		frm.dashboard.set_headline_alert(
			`<div>${__("Mode")}: <b>${__(mode)}</b>${
				frm.doc.last_run_on ? ` · ${__("Last run: {0}", [frappe.datetime.str_to_user(frm.doc.last_run_on)])}` : ""
			}</div>`,
			frm.doc.mode === "Live" && frm.doc.enabled ? "green" : "orange"
		);
		load_preflight(frm);
		load_law(frm);
		show_my_page(frm);
		frm.set_query("gosi_components", () => ({ filters: { type: "Earning", disabled: 0 } }));
		frm.set_query("gosi_component", () => ({ filters: { type: "Deduction", disabled: 0 } }));
		show_insurance(frm);
		show_rule(frm);
		show_leaving(frm);
		show_list(frm, "categories_html", {
			doctype: "KSA Leave Category",
			fields: ["days_before_threshold", "days_after_threshold", "threshold_years", "same_days_every_year"],
			empty: __("Everyone follows the days above. For a group with other days, add a category and choose it on the employee."),
			text: (x) =>
				x.same_days_every_year
					? __("{0} days every year", [x.days_before_threshold])
					: __("{0} days, then {1} after {2} years", [x.days_before_threshold, x.days_after_threshold, x.threshold_years]),
		});
		show_list(frm, "tickets_html", {
			doctype: "KSA Ticket Policy",
			fields: ["disabled", "company", "cycle_years"],
			empty: __("No ticket policy yet. A policy says who gets a ticket, how often, for which family members and the fares."),
			text: (x) => [__("Every {0} years", [x.cycle_years]), x.company, x.disabled ? __("Disabled") : ""].filter(Boolean).join(" · "),
		});
		frappe.call({ method: "ksa_leave_tickets.setup.takeover.legacy_status" }).then((r) => {
			(r.message || []).forEach((text) => frm.dashboard.add_comment(text, "orange", true));
		});
	},
	gratuity_rule: show_rule,
	award_when_leaving(frm) {
		show_leaving(frm);
		const empty = !(frm.doc.leaving_reasons || []).length && !(frm.doc.award_steps || []).length;
		if (frm.doc.award_when_leaving === BY_REASON && empty) fill_leaving(frm);
	},
	annual_leave_type: load_preflight,
	start_month: load_preflight,
	accept_existing_allocations: load_preflight,
});

// What the insurance calculation still needs, each line with the click that settles it
const INSURANCE = "ksa_leave_tickets.insurance";
function show_insurance(frm) {
	const wrapper = frm.get_field("insurance_html").$wrapper;
	frappe.call({ method: `${INSURANCE}.monthly.readiness` }).then((r) => {
		const x = r.message;
		const esc = frappe.utils.escape_html;
		const edit = can_edit(frm);
		const missing = x.groups[""] || 0;
		const lines = [];
		const line = (done, text, button) => lines.push({ done, text, button });

		line(
			!missing,
			missing ? __("{0} of {1} employees have no nationality group yet.", [missing, x.employees]) : __("Every active employee has a nationality group."),
			missing && [__("Show Them"), () => frappe.set_route("List", "Employee", { status: "Active", ksa_nationality_group: ["is", "not set"] })]
		);
		line(
			x.components.length,
			x.components.length ? __("Insured wage: {0}", [esc(x.components.join(" + "))]) : __("Choose the basic and housing components: the insured wage is their total."),
			!x.components.length && edit && [__("Find Them for Me"), () => guess_components(frm)]
		);
		if (!x.component) {
			line(
				false,
				__("Choose the deduction component of the employee share. Without it the report can't compare with the salary slips."),
				edit && frappe.model.can_create("Salary Component") && [__("Create One"), () => create_gosi_component(frm)]
			);
		} else if (x.automatic) {
			line(!x.structures.length, x.structures.length
				? __("{0} is in these salary structures already: {1}. Their amount stays as it is, and the report compares it with the calculated one.", [esc(x.component), esc(x.structures.join(__(", ")))])
				: __("{0} is added to every salary slip with the calculated amount.", [esc(x.component)]));
			if (x.account_missing.length) {
				line(false, __("{0} has no account for: {1}", [esc(x.component), esc(x.account_missing.join(__(", ")))]), [
					__("Open It"),
					() => frappe.set_route("Form", "Salary Component", x.component),
				]);
			}
		} else {
			line(x.structures.length, x.structures.length
				? __("{0} comes from your salary structures, and the report compares it with the calculated amount.", [esc(x.component)])
				: __("{0} is in no active salary structure, so nothing is deducted.", [esc(x.component)]));
		}

		wrapper.html(`
			<p>${__("The app calculates the share of the employee and of the company from the rates below. The company's share is recorded from the report with one click.")}</p>
			<ul style="list-style:none;padding:0;margin:0 0 12px">${lines
				.map(
					(l, i) => `<li style="display:flex;gap:10px;align-items:center;padding:7px 0;border-bottom:1px solid var(--border-color)">
						<span class="indicator-pill ${l.done ? "green" : "orange"} no-indicator-dot" style="flex:none">${l.done ? __("Done") : __("Missing")}</span>
						<span style="flex:1">${l.text}</span>${l.button ? `<button class="btn btn-default btn-xs" data-line="${i}">${l.button[0]}</button>` : ""}</li>`
				)
				.join("")}</ul>
			${x.rates.length ? `<table class="table table-bordered" style="margin-bottom:12px"><thead><tr><th>${__("Rates Today")}</th><th>${__("Employee %")}</th><th>${__("Employer %")}</th><th>${__("Total %")}</th></tr></thead><tbody>${x.rates
				.map((g) => `<tr><td>${esc(g.label)}</td><td>${g.employee}</td><td>${g.employer}</td><td>${flt(g.employee + g.employer, 2)}</td></tr>`)
				.join("")}</tbody></table>` : ""}
			<button class="btn btn-default btn-sm" data-report style="margin-bottom:12px">${__("Open the Monthly Report")}</button>`);
		wrapper.find("[data-line]").on("click", (e) => lines[Number(e.currentTarget.dataset.line)].button[1]());
		wrapper.find("[data-report]").on("click", () => frappe.set_route("query-report", "KSA Social Insurance"));
		if (!edit || (frm.doc.gosi_rates || []).length) return;
		$(`<button class="btn btn-default btn-sm" style="margin:0 8px 12px">${__("Fill the Published Rates")}</button>`)
			.appendTo(wrapper)
			.on("click", () =>
				frappe.call({ method: `${INSURANCE}.setup.default_rates` }).then((y) => {
					y.message.forEach((row) => frm.add_child("gosi_rates", row));
					frm.refresh_field("gosi_rates");
					frm.dirty();
				})
			);
	});
}

function guess_components(frm) {
	frappe.call({ method: `${INSURANCE}.monthly.guess_components` }).then((r) => {
		if (!r.message.length) {
			frappe.msgprint(__("No earning component has basic or housing in its name. Choose them in the field below."));
			return;
		}
		r.message.forEach((salary_component) => frm.add_child("gosi_components", { salary_component }));
		frm.refresh_field("gosi_components");
		frm.dirty();
		frappe.show_alert({ message: __("Filled: {0}. Check them, then save.", [r.message.join(" + ")]), indicator: "blue" });
	});
}

function create_gosi_component(frm) {
	frappe.call({ method: `${INSURANCE}.setup.create_component`, freeze: true }).then((r) => {
		frm.set_value("gosi_component", r.message);
		frappe.show_alert({ message: __("Created. Add the company's GOSI payable account on it, then save here."), indicator: "blue" });
	});
}

function show_my_page(frm) {
	const wrapper = frm.get_field("my_page_html").$wrapper.html(`
		<p>${__("One desk page for each employee: leave balance, tickets, contract, salary, shift, the requests they can make and where each request stands. HR can open the page of any employee.")}</p>
		<p>${__("The types of request are the screens of the Mobile App tab that allow creating, so one list serves both.")}</p>
		<button class="btn btn-default btn-sm" style="margin-bottom:12px">${__("Open My Page")}</button>`);
	wrapper.find("button").on("click", () => frappe.set_route("my-page"));
}

// how the values compare with the Labor Law, and one click to go back to it
function load_law(frm) {
	const wrapper = frm.get_field("law_html").$wrapper;
	frappe.call({ method: "ksa_leave_tickets.ksa_law.compare_settings" }).then((r) => {
		const { rows, defaults } = r.message;
		const color = { law: "green", better: "blue", less: "orange" };
		const cell = (t) => frappe.utils.escape_html(t);
		wrapper.html(`
			<table class="table table-bordered" style="margin-bottom:10px"><thead><tr>
				<th>${__("Rule")}</th><th>${__("Now")}</th><th>${__("Labor Law")}</th><th style="width:1%"></th>
			</tr></thead><tbody>${rows
				.map(
					(x) => `<tr><td>${cell(x.rule)}</td><td>${cell(x.now)}</td><td>${cell(x.law)}</td>
						<td><span class="indicator-pill ${color[x.state]}" style="white-space:nowrap">${cell(x.state_label)}</span></td></tr>`
				)
				.join("")}</tbody></table>`);
		// the award comes from the Gratuity Rule, the rest are fields of this screen
		if (!can_edit(frm) || rows.every((x) => x.state === "law" || x.in_rule)) return;
		$(`<button class="btn btn-default btn-sm">${__("Use the Labor Law Values")}</button>`)
			.appendTo(wrapper)
			.on("click", () => {
				frm.set_value(defaults).then(() =>
					frappe.show_alert({ message: __("Labor Law values filled in. Save to keep them."), indicator: "blue" })
				);
			});
	});
}

// HR's own fields; Accounts Manager edits only the End of Service tab
const can_edit = (frm) => Boolean(frm.perm[1] && frm.perm[1].write);

// the documents a tab depends on, listed inside the tab
function show_list(frm, field, { doctype, fields, text, empty }) {
	const wrapper = frm.get_field(field).$wrapper.empty();
	if (!frappe.model.can_read(doctype)) return;
	const route = frappe.router.slug(doctype);
	const esc = frappe.utils.escape_html;
	frappe.db.get_list(doctype, { fields: ["name", ...fields], limit: 20, order_by: "name" }).then((rows) => {
		wrapper.html(`
			<div style="font-weight:500;margin-bottom:6px"><a href="/app/${route}">${__(doctype)}</a></div>
			${rows
				.map(
					(x) => `<div style="padding:6px 0;border-bottom:1px solid var(--border-color)">
						<a href="/app/${route}/${encodeURIComponent(x.name)}">${esc(x.name)}</a>
						<span class="text-muted small" style="margin-inline-start:8px">${esc(text(x))}</span></div>`
				)
				.join("")}
			${rows.length ? "" : `<p class="text-muted small">${empty}</p>`}`);
		if (!frappe.model.can_create(doctype)) return;
		$(`<button class="btn btn-default btn-xs" style="margin:8px 0 12px">${__("Add {0}", [__(doctype)])}</button>`)
			.appendTo(wrapper)
			.on("click", () => frappe.new_doc(doctype));
	});
}

// what the chosen Gratuity Rule says: its earnings are the wage, its slabs the months for each year
function show_rule(frm) {
	const wrapper = frm.get_field("rule_html").$wrapper.empty();
	frm.toggle_display("slab_calculation", false);
	const name = frm.doc.gratuity_rule;
	const add_button = () => {
		if (!frappe.model.can_create("Gratuity Rule")) return;
		$(`<button class="btn btn-default btn-sm" style="margin-bottom:12px">${__("Create Saudi Gratuity Rule")}</button>`)
			.appendTo(wrapper)
			.on("click", () => create_saudi_rule(frm));
	};
	if (!name) {
		wrapper.html(`<p class="text-muted small">${__("Choose a rule, or create the Saudi one: you only say which earnings are part of the wage.")}</p>`);
		return add_button();
	}
	if (!frappe.model.can_read("Gratuity Rule")) return;
	frappe.db.get_doc("Gratuity Rule", name).then((rule) => {
		if (frm.doc.gratuity_rule !== name) return;
		const esc = frappe.utils.escape_html;
		const slab = (x) =>
			x.to_year
				? __("Years {0} to {1}: {2} of a month's wage for each year", [x.from_year, x.to_year, x.fraction_of_applicable_earnings])
				: __("After {0} years: {1} of a month's wage for each year", [x.from_year, x.fraction_of_applicable_earnings]);
		const row = (label, value) => `<tr><td class="text-muted" style="width:35%">${label}</td><td>${value}</td></tr>`;
		wrapper.html(`<table class="table table-bordered table-sm small" style="margin-bottom:10px">
			${row(__("Earnings in the Wage"), rule.applicable_earnings_component.map((x) => esc(__(x.salary_component))).join(" + ") || "-")}
			${row(__("Months for Each Year"), rule.gratuity_rule_slabs.map(slab).join("<br>") || "-")}
			${row(__("Years Are Counted By"), esc(__(rule.work_experience_calculation_function)))}
			${rule.minimum_year_for_gratuity ? row(__("Minimum Years"), rule.minimum_year_for_gratuity) : ""}
			</table><p class="small"><a href="/app/gratuity-rule/${encodeURIComponent(name)}">${__("Open the rule to change it")}</a></p>`);
		// only this kind of rule gives another amount
		frm.toggle_display("slab_calculation", rule.calculate_gratuity_amount_based_on === "Current Slab");
	});
}

// the reasons for leaving and the resignation shares: two tables HR edits, and a button for the law's values
function show_leaving(frm) {
	const wrapper = frm.get_field("leaving_html").$wrapper.empty();
	if (frm.doc.award_when_leaving !== BY_REASON || !frm.perm[0].write) return;
	wrapper.html(`<p class="text-muted small">${__("The provision keeps counting the full award, because the reason is known only when the employee leaves.")}</p>`);
	$(`<button class="btn btn-default btn-sm" style="margin-bottom:12px">${__("Fill In the Labor Law Reasons and Shares")}</button>`)
		.appendTo(wrapper)
		.on("click", () => {
			const used = (frm.doc.leaving_reasons || []).length || (frm.doc.award_steps || []).length;
			if (!used) return fill_leaving(frm);
			frappe.confirm(__("Replace the reasons and shares in the two tables with the Labor Law ones?"), () => fill_leaving(frm));
		});
}

function fill_leaving(frm) {
	return frappe.call({ method: `${EOSB}.award.law_rules` }).then((r) => {
		for (const [table, rows] of Object.entries(r.message)) {
			frm.clear_table(table);
			rows.forEach((row) => frm.add_child(table, row));
			frm.refresh_field(table);
		}
		frm.dirty();
		frappe.show_alert({ message: __("Labor Law values filled in. Save to keep them."), indicator: "blue" });
	});
}

// Labor Law Article 84 as a Gratuity Rule; HR only says which earnings are part of the wage
function create_saudi_rule(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Create Saudi Gratuity Rule"),
		fields: [
			{
				fieldname: "help",
				fieldtype: "HTML",
				options: `<p class="text-muted small">${__(
					"Labor Law Article 84: half a month's wage for each of the first five years, and a month's wage for each year after them. Parts of a year count in proportion."
				)}</p>`,
			},
			{ fieldname: "rule_name", fieldtype: "Data", label: __("Rule Name"), reqd: 1, default: "KSA Labor Law - Article 84" },
			{
				fieldname: "components",
				fieldtype: "MultiSelectList",
				label: __("Earnings That Are Part of the Wage"),
				reqd: 1,
				description: __("Basic, housing and every fixed allowance paid monthly."),
				get_data: (txt) => frappe.db.get_link_options("Salary Component", txt, { type: "Earning", disabled: 0 }),
			},
		],
		primary_action_label: __("Create"),
		primary_action(values) {
			if (!(values.components || []).length) return;
			frappe
				.call({ method: `${EOSB}.saudi_rule.create_saudi_rule`, args: values, freeze: true })
				.then((r) => {
					d.hide();
					frm.set_value("gratuity_rule", r.message);
					frappe.show_alert({ message: __("Gratuity Rule {0} created. Save the settings to use it.", [r.message]), indicator: "green" });
				});
		},
	});
	d.show();
}

function run(frm) {
	frappe.confirm(
		frm.doc.mode === "Live"
			? __("Post the accrual now for every completed month that needs it?")
			: __("Calculate the preview now?"),
		() =>
			frappe.call({ method: `${ENGINE}.run_now`, freeze: true }).then((r) => {
				const msg = r.message && r.message.text ? r.message.text : __("Started in the background. Refresh in a minute.");
				frappe.msgprint(msg);
				frm.reload_doc();
			})
	);
}

function recalculate(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Recalculate From Month"),
		fields: [
			{
				fieldname: "from_month",
				fieldtype: "Date",
				label: __("From Month"),
				reqd: 1,
				default: frm.doc.start_month,
				description: __("Every completed month from this one is recalculated. Differences are posted as corrections."),
			},
		],
		primary_action_label: __("Recalculate"),
		primary_action(values) {
			d.hide();
			frappe.call({ method: `${ENGINE}.run_now`, args: values, freeze: true }).then((r) => {
				frappe.msgprint(r.message && r.message.text ? r.message.text : __("Started in the background."));
				frm.reload_doc();
			});
		},
	});
	d.show();
}

function explain() {
	const d = new frappe.ui.Dialog({
		title: __("Explain One Employee"),
		fields: [
			{ fieldname: "employee", fieldtype: "Link", options: "Employee", label: __("Employee"), reqd: 1 },
			{ fieldname: "month", fieldtype: "Date", label: __("Any Day of the Month"), reqd: 1, default: frappe.datetime.add_months(frappe.datetime.get_today(), -1) },
			{ fieldname: "result", fieldtype: "HTML" },
		],
		primary_action_label: __("Calculate"),
		primary_action(values) {
			frappe.call({ method: `${ENGINE}.explain`, args: values }).then((r) => {
				const x = r.message;
				d.fields_dict.result.$wrapper.html(`
					<table class="table table-bordered table-sm">
						<tr><td>${__("Month")}</td><td>${x.month}</td></tr>
						<tr><td>${__("Calculated")}</td><td><b>${x.accrued}</b></td></tr>
						<tr><td>${__("Already posted")}</td><td>${x.posted}</td></tr>
						<tr><td>${__("Unpaid days")}</td><td>${x.unpaid_days}</td></tr>
						<tr><td>${__("Breakdown")}</td><td>${frappe.utils.escape_html(x.breakdown)}</td></tr>
					</table>`);
			});
		},
	});
	d.show();
}

function load_preflight(frm) {
	const wrapper = frm.get_field("preflight_html").$wrapper;
	// the accountant opens this screen for the end of service tab; these checks are for HR
	if (!["HR Manager", "System Manager"].some((role) => frappe.user.has_role(role))) {
		wrapper.empty();
		return;
	}
	if (!frm.doc.annual_leave_type) {
		wrapper.html(`<p class="text-muted">${__("Choose the annual leave type to see the checks.")}</p>`);
		return;
	}
	if (frm.is_dirty()) {
		wrapper.html(`<p class="text-muted">${__("Save to refresh the checks.")}</p>`);
		return;
	}
	frappe.call({ method: `${ENGINE}.preflight` }).then((r) => {
		const x = r.message || {};
		const list = (items, color) =>
			(items || []).map((t) => `<div class="indicator-pill ${color}" style="white-space:normal;height:auto;margin:2px 0;padding:4px 10px">${frappe.utils.escape_html(t)}</div>`).join("");
		let html = list(x.errors, "red") + list(x.warnings, "orange") + list(x.info, "blue");
		if (!html) html = `<div class="indicator-pill green">${__("No problems found")}</div>`;
		if ((x.allocations || []).length) {
			const kind = { policy: __("Leave Policy (skipped)"), manual: __("Manual"), managed: __("KSA accrual") };
			html += `<table class="table table-bordered table-sm" style="margin-top:10px"><thead><tr>
				<th>${__("Allocation")}</th><th>${__("Employee")}</th><th>${__("From")}</th><th>${__("To")}</th><th>${__("Total")}</th><th>${__("Kind")}</th>
				</tr></thead><tbody>${x.allocations
					.map((a) => `<tr><td><a href="/app/leave-allocation/${encodeURIComponent(a.name)}">${a.name}</a></td>
						<td>${frappe.utils.escape_html(a.employee_name || a.employee)}</td><td>${a.from_date}</td><td>${a.to_date}</td>
						<td>${a.total}</td><td>${kind[a.kind] || a.kind}</td></tr>`)
					.join("")}</tbody></table>`;
		}
		wrapper.html(html);
	});
}
