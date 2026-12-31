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

		show_basic(frm);
		show_headline(frm);
		show_chart(frm);
		show_timing(frm);
		show_categories(frm);
		show_other_leaves(frm);
		load_preflight(frm);
		load_law(frm);
		show_my_page(frm);
		["leave_policy_men", "leave_policy_women"].forEach((field) => frm.set_query(field, () => ({ filters: { docstatus: 1 } })));
		frm.set_query("gosi_components", () => ({ filters: { type: "Earning", disabled: 0 } }));
		["gosi_component", "debts_component"].forEach((field) => frm.set_query(field, () => ({ filters: { type: "Deduction", disabled: 0 } })));
		frm.set_query("credits_component", () => ({ filters: { type: "Earning", disabled: 0 } }));
		show_insurance(frm);
		show_terms(frm);
		show_email(frm);
		show_rule(frm);
		show_leaving(frm);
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
	accrual_timing: show_timing,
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

// ---- basic settings and all settings
// The screen opens with what each company decides for itself. The rest already follows the Labor Law
// (or a usual value), so it waits behind one button. A tab or a section here hides what is inside it.
const MORE_SETTINGS = [
	"company",
	"sick_pay_section",
	"rules_tab",
	"wage_days_in_month",
	"advance_min_leave_days",
	"advance_section",
	"gosi_partial_months",
	"gosi_rates_section",
	"residency_last_call_days",
	"passport_travel_days",
	"residency_alerted_on",
	"earnings_source",
	"relieving_date_handling",
	"leave_provision_mode",
	"use_ksa_leave",
	"posting_section",
	"balances_section",
	"accent_color",
	"tile_style",
	"default_theme",
	"default_language",
	"require_location",
	"allow_outside_geofence",
	"min_gap_seconds",
	"stale_in_hours",
	"privacy_section",
	"home_section",
	"auto_add_new_doctypes",
	"advanced_tab",
];
const SHOW_ALL = "ksa_hr_settings_show_all";
const shows_all = () => localStorage.getItem(SHOW_ALL) === "1";

function show_basic(frm) {
	const all = shows_all();
	const tabs = frm.layout.tabs;
	MORE_SETTINGS.forEach((field) => {
		const tab = tabs.find((x) => x.df.fieldname === field);
		if (!tab) return frm.set_df_property(field, "hidden", all ? 0 : 1);
		tab.df.hidden = all ? 0 : 1;
		tab.refresh();
		if (!all && tab.is_active()) tabs[0].set_active();
	});
	const names = [__("Show Basic Settings Only"), __("Show All Settings")];
	names.forEach((name) => frm.remove_custom_button(name));
	frm.add_custom_button(names[all ? 0 : 1], () => {
		localStorage.setItem(SHOW_ALL, all ? "0" : "1");
		frm.refresh();
	});
}

// ---- the first tab: how the settings work together, with the values that are saved now
function show_chart(frm) {
	frappe.require("ksa_settings_chart.bundle.js", () =>
		frappe.call({ method: "ksa_leave_tickets.settings_chart.get" }).then((r) =>
			ksa_hr.settings_chart(frm.get_field("chart_html").$wrapper[0], r.message, (place) => open_place(frm, place))
		)
	);
}

function open_place(frm, { field, route }) {
	if (!field) {
		const [kind, name, about] = route;
		if (kind === "List") {
			frappe.route_options = about || {};
			return frappe.set_route(kind, name);
		}
		return frappe.set_route(...route);
	}
	const { tab, section } = frm.get_field(field);
	const hidden = [field, tab?.df.fieldname, section?.df.fieldname].some((x) => MORE_SETTINGS.includes(x));
	if (hidden && !shows_all()) {
		localStorage.setItem(SHOW_ALL, "1");
		show_basic(frm);
		show_headline(frm);
		frappe.show_alert(__("All settings are shown now, because this one is not a basic setting."));
	}
	frm.scroll_to_field(field, false);
}

// settings out of sight that HR changed: named, so nothing works in silence
function changed_out_of_sight(frm) {
	if (shows_all()) return [];
	let tab, section;
	return frm.meta.fields
		.filter((df) => {
			if (df.fieldtype === "Tab Break") [tab, section] = [df.fieldname, null];
			if (df.fieldtype === "Section Break") section = df.fieldname;
			if (![df.fieldname, tab, section].some((x) => MORE_SETTINGS.includes(x))) return false;
			if (df.read_only || !["Check", "Int", "Float", "Select", "Data", "Color"].concat(df.fieldname === "company" ? "Link" : []).includes(df.fieldtype)) return false;
			const [now, usual] = [frm.doc[df.fieldname], df.default];
			return ["Check", "Int", "Float"].includes(df.fieldtype) ? flt(now) !== flt(usual) : (now || "") !== (usual || "");
		})
		.map((df) => __(df.label));
}

function show_headline(frm) {
	const mode = frm.doc.enabled ? frm.doc.mode : __("Disabled");
	const last = frm.doc.last_run_on ? ` · ${__("Last run: {0}", [frappe.datetime.str_to_user(frm.doc.last_run_on)])}` : "";
	const changed = changed_out_of_sight(frm);
	const basic = shows_all()
		? ""
		: `<div class="small">${__("These are the basic settings. The others follow the Labor Law or a usual value, so you can leave them.")}
			${changed.length ? __("Changed among the others: {0}.", [changed.map(frappe.utils.escape_html).join(__(", "))]) : ""}</div>`;
	frm.dashboard.clear_headline();
	frm.dashboard.set_headline_alert(
		`<div>${__("Annual leave days")}: <b>${__(mode)}</b>${last}</div>${basic}`,
		frm.doc.mode === "Live" && frm.doc.enabled ? "green" : "orange"
	);
}

// ---- step 3: what the chosen timing means
function show_timing(frm) {
	const about = {
		"End of the Month": [
			__("The days of a month are added when it ends."),
			__("Example: the days of January are added in the night of 1 February."),
		],
		"Start of the Month": [
			__("The days of the whole month are added on its first day."),
			__("Example: the days of January are added on 1 January. If the employee then takes unpaid leave or leaves the company, the difference is taken back automatically."),
		],
		"Joining Day of Each Month": [
			__("Each employee gets the days on the day of the month they joined on, for the month of service that has just ended."),
			__("Example: joined on 15 March, so days are added on the 15th of every month."),
		],
		"Every Day": [
			__("Every night the share of the day that has ended is added."),
			__("Example: 21 days a year is about 0.058 of a day each night, and 30 days a year about 0.082."),
		],
	};
	const [text, example] = about[frm.doc.accrual_timing] || about["End of the Month"];
	frm.get_field("timing_html").$wrapper.html(`
		<div style="border-inline-start:3px solid var(--primary);padding:4px 12px;margin:8px 0 12px">
			<div style="font-weight:500">${text}</div>
			<div class="text-muted small" style="margin-top:4px">${example}</div>
			<div class="text-muted small" style="margin-top:4px">${__("The total over the year is the same whichever you choose.")}</div>
		</div>`);
}

// ---- step 2: who gets how many days
const CATEGORY = "ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_leave_category.ksa_leave_category";
function show_categories(frm) {
	const wrapper = frm.get_field("categories_html").$wrapper;
	if (!frappe.model.can_read("KSA Leave Category")) return;
	const esc = frappe.utils.escape_html;
	const edit = can_edit(frm);
	frappe.require("ksa_leave_category.bundle.js", () =>
		frappe.call({ method: `${CATEGORY}.overview` }).then((r) => {
			const { categories, others } = r.message;
			const text = ksa_hr.leave_category_text;
			const line = (name, days, count, button) =>
				`<tr><td>${name}</td><td>${esc(days)}</td><td>${count}</td><td style="width:1%;white-space:nowrap">${button}</td></tr>`;
			wrapper.html(`
				<table class="table table-bordered" style="margin-bottom:10px">
					<thead><tr><th>${__("Category")}</th><th>${__("Days per Year")}</th><th>${__("Employees Now")}</th><th></th></tr></thead>
					<tbody>
						${categories
							.map((x) =>
								line(
									`<a href="/app/ksa-leave-category/${encodeURIComponent(x.name)}">${esc(x.name)}</a>`,
									text(x),
									x.employees,
									edit ? `<button type="button" class="btn btn-default btn-xs" data-category="${esc(x.name)}">${__("Add Employees")}</button>` : ""
								)
							)
							.join("")}
						${line(categories.length ? __("Everyone else") : __("Everyone"), text(frm.doc), others, "")}
					</tbody></table>
				${edit ? `<button type="button" class="btn btn-primary btn-sm" data-new style="margin-bottom:12px">${__("Add a Leave Category")}</button>` : ""}`);
			const done = () => show_categories(frm);
			wrapper.find("[data-new]").on("click", () => ksa_hr.leave_category_dialog({ done }));
			wrapper.find("[data-category]").on("click", (e) => ksa_hr.leave_category_dialog({ category: e.currentTarget.dataset.category, done }));
		})
	);
}

// ---- the other leaves: what the law gives, what is here, and one click for the rest
const LEAVES = "ksa_leave_tickets.leaves.setup";
function show_other_leaves(frm) {
	const wrapper = frm.get_field("law_leaves_html").$wrapper;
	frappe.call({ method: `${LEAVES}.overview` }).then((r) => {
		const { rows, missing, policies, can_add } = r.message;
		const esc = frappe.utils.escape_html;
		const link = (name) => `<a href="${frappe.utils.get_form_link("Leave Type", name)}">${esc(__(name))}</a>`;
		const days = (x, who) => (x[who] == null ? "—" : x[who]);
		const has_policy = Object.values(policies).some(Boolean);
		wrapper.html(`
			<p>${__("Sick leave, marriage, bereavement and the rest: ordinary leave types of HRMS, with the days of the law. A contract gives them, the balance is added again every year, and the salary slip works out the sick pay.")}</p>
			<div style="overflow-x:auto"><table class="table table-bordered" style="margin-bottom:10px;min-width:640px">
				<thead><tr><th>${__("Leave")}</th><th>${__("Labor Law")}</th><th>${__("Leave Type Here")}</th>
				${has_policy ? `<th>${__("Men")}</th><th>${__("Women")}</th>` : ""}</tr></thead>
				<tbody>${rows
					.map(
						(x) => `<tr>
							<td>${esc(x.label)}</td>
							<td>${esc(x.law)} <span class="text-muted" style="white-space:nowrap">(${__("Article {0}", [x.article])})</span></td>
							<td>${x.types.length ? x.types.map(link).join(__(", ")) : `<span class="indicator-pill orange no-indicator-dot">${__("Missing")}</span>`}</td>
							${
								!has_policy
									? ""
									: x.on_request
										? `<td colspan="2" class="text-muted" style="white-space:nowrap">${__("When it happens")}</td>`
										: `<td>${days(x, "men")}</td><td>${days(x, "women")}${x.less ? ` <span class="indicator-pill orange no-indicator-dot">${__("Less than the law")}</span>` : ""}</td>`
							}</tr>`
					)
					.join("")}</tbody></table></div>
			${has_policy ? `<p class="text-muted small">${__("When it happens: these are in no policy. Add a Leave Allocation for the employee with the days of that leave, then the leave can be requested.")}</p>` : ""}`);
		if (!can_add || (!missing && policies.Male && policies.Female)) return;
		$(`<button type="button" class="btn btn-primary btn-sm" style="margin-bottom:12px">${missing ? __("Add the Leaves of the Labor Law") : __("Make the Leave Policies")}</button>`)
			.appendTo(wrapper)
			.on("click", () => (frm.is_dirty() ? frappe.msgprint(__("Save your changes first.")) : add_leaves(frm)));
	});
}

// HR sees every leave before anything is made, and can give more days or use a type that is here
function add_leaves(frm) {
	frappe.call({ method: `${LEAVES}.proposal` }).then((r) => {
		const usable = () => ({ filters: { is_lwp: 0, is_ppl: 0, is_earned_leave: 0, is_compensatory: 0, name: ["!=", frm.doc.annual_leave_type || ""] } });
		// the limits that Add raises on the leave types that are here, as the server will do it
		let told = "";
		const tell = (freeze = false) =>
			frappe.call({ method: `${LEAVES}.changes`, args: { rows: r.message }, freeze }).then((x) => {
				told = x.message.join("\n");
				const list = x.message.map((line) => `<li>${frappe.utils.escape_html(line)}</li>`).join("");
				d.get_field("changes").$wrapper.html(
					list && `<div class="alert alert-warning" role="status" style="margin-bottom:0"><b>${__("This will change when you press {0}:", [__("Add")])}</b><ul style="margin:4px 0 0">${list}</ul></div>`
				);
			});
		const d = new frappe.ui.Dialog({
			title: __("Leaves of the Labor Law"),
			size: "extra-large",
			fields: [
				{
					fieldname: "help",
					fieldtype: "HTML",
					// the grid's own checkboxes would look like a second Add
					options: `<style>.ksa-leaves .row-check { display: none; }</style>
						<p>${__("A new leave type is made for each ticked row, or the one you choose is used. Then two leave policies are made, one for men and one for women, and new contracts show them filled in.")}</p>
						<p class="text-muted small">${__("A leave type you choose keeps its name, its balances and its requests. It is marked with the leave of the law, holidays inside the leave count, and a request is not refused for a short balance. The salary slip then works out the sick pay by the steps of the law.")}</p>`,
				},
				{
					fieldname: "rows",
					fieldtype: "Table",
					cannot_add_rows: true,
					cannot_delete_rows: true,
					in_place_edit: true,
					data: r.message,
					get_data: () => r.message,
					fields: [
						{ fieldname: "add", fieldtype: "Check", label: __("Add"), in_list_view: 1, columns: 1, onchange: () => tell() },
						// room for the longest name: 10 columns in all on 15, pixels on 16
						{ fieldname: "leave", fieldtype: "Data", label: __("Leave"), in_list_view: 1, read_only: 1, columns: 5, width: 370 },
						{ fieldname: "days", fieldtype: "Float", precision: 1, label: __("Days"), in_list_view: 1, columns: 1, onchange: () => tell() },
						{ fieldname: "leave_type", fieldtype: "Link", options: "Leave Type", label: __("Use This Leave Type"), in_list_view: 1, columns: 3, get_query: usable, onchange: () => tell() },
					],
				},
				{ fieldname: "changes", fieldtype: "HTML" },
			],
			primary_action_label: __("Add"),
			async primary_action({ rows }) {
				// pressed straight after a row was changed: what that changes is read first
				const read = told;
				await tell(true);
				if (told && told !== read) {
					return frappe.show_alert({ message: __("Read what will change, then press {0} again.", [__("Add")]), indicator: "orange" });
				}
				frappe.call({ method: `${LEAVES}.create`, args: { rows }, type: "POST", freeze: true }).then((x) => {
					d.hide();
					const { new: added, existing, policies, kept } = x.message;
					const list = (label, names) => (names.length ? `<p><b>${label}</b><br>${names.map(frappe.utils.escape_html).join("<br>")}</p>` : "");
					frappe.msgprint({
						title: __("Done"),
						indicator: "green",
						message:
							list(__("New leave types"), added) +
							list(__("Leave types that were here"), existing) +
							list(__("New leave policies"), policies) +
							(kept.length && added.length
								? `<p>${__("The leave policies that were here did not change: {0}. To give a new leave with them, duplicate the policy, add the leave, submit it and choose it here.", [kept.map(frappe.utils.escape_html).join(__(", "))])}</p>`
								: ""),
					});
					frm.reload_doc();
				});
			},
		});
		d.$wrapper.addClass("ksa-leaves");
		d.show();
		tell();
	});
}

// What the insurance calculation still needs, each line with the click that settles it
// clause 15 of the printed contract: HR writes the terms, or starts from the usual ones
function show_terms(frm) {
	const wrapper = frm.get_field("contract_terms_html").$wrapper.empty();
	if (!can_edit(frm)) return;
	$(`<button type="button" class="btn btn-default btn-sm" style="margin:0 0 12px">${__("Add the Usual Terms")}</button>`)
		.appendTo(wrapper)
		.on("click", () => {
			frappe.xcall("ksa_leave_tickets.contracts.terms.usual").then((usual) => {
				const have = (frm.doc.contract_terms || []).map((x) => x.title);
				const rows = usual.filter((x) => !have.includes(x.title));
				if (!rows.length) return frappe.msgprint(__("All of them are in the table already."));
				ksa.paper.choose_terms(rows, {
					help: __("Written inside the limits of the Labor Law. Let your lawyer read them, and change what does not fit your work."),
					add(chosen) {
						chosen.forEach((x) => frm.add_child("contract_terms", x));
						frm.refresh_field("contract_terms");
						frm.dirty();
						frappe.show_alert({ message: __("Added. Open a row to read or change its text, then save."), indicator: "blue" });
					},
				});
			});
		});
}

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

// who sends the alerts, who gets them, and a test
const MAIL = "ksa_leave_tickets.mail";
function show_email(frm) {
	const wrapper = frm.get_field("email_html").$wrapper.empty();
	if (!can_edit(frm)) return;
	if (!frappe.model.can_read("Email Account")) {
		// an HR Manager chooses the account by name; its server and password stay with the System Manager
		frm.set_df_property("alert_email_account", "ignore_link_validation", 1);
		frm.set_df_property("alert_email_account", "only_select", 1);
	}
	frm.set_query("alert_email_account", () => ({ query: `${MAIL}.outgoing_accounts` }));
	frappe.call({ method: `${MAIL}.status` }).then((r) => {
		const x = r.message;
		const esc = frappe.utils.escape_html;
		const from = x.sender || x.default;
		const creates = frappe.model.can_create("Email Account");
		wrapper.html(`
			${x.stopped ? `<p><span class="indicator-pill orange">${__("Attention")}</span> ${__("{0} no longer sends email, so the default account is used.", [esc(x.stopped)])}</p>` : ""}
			<p>${from
				? __("Sent from: {0}", [`<b dir="ltr">${esc(from)}</b>`])
				: `<span class="indicator-pill orange">${__("Missing")}</span> ${creates
					? __("No account sends email yet. Add one with Enable Outgoing, then choose it here.")
					: __("No account sends email yet. Ask the System Manager to add an Email Account with Enable Outgoing.")}`}</p>
			<p>${x.recipients.length
				? __("Sent to every HR Manager: {0}", [`<span dir="ltr">${esc(x.recipients.join(", "))}</span>`])
				: __("Nobody gets the alerts: no enabled user with the HR Manager role has an email address.")}</p>
			<div class="email-buttons" style="display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px"></div>`);
		const button = (label, action) =>
			$(`<button type="button" class="btn btn-default btn-sm">${label}</button>`).appendTo(wrapper.find(".email-buttons")).on("click", action);
		if (from) button(__("Send Me a Test Email"), () => test_email(frm));
		if (creates) button(__("Add an Email Account"), () => frappe.new_doc("Email Account", { enable_outgoing: 1 }));
	});
}

function test_email(frm) {
	if (frm.is_dirty()) return frappe.msgprint(__("Save your changes first."));
	frappe
		.call({ method: `${MAIL}.send_test`, type: "POST", freeze: true, freeze_message: __("Sending...") })
		.then((r) => r.message && frappe.show_alert({ message: __("Sent to {0}. Check the inbox, and the spam folder.", [frappe.utils.escape_html(r.message)]), indicator: "green" }));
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
		const { rows, defaults, sick_pay_steps } = r.message;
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
				frm.clear_table("sick_pay_steps");
				sick_pay_steps.forEach((row) => frm.add_child("sick_pay_steps", row));
				frm.refresh_field("sick_pay_steps");
				frm.set_value(defaults).then(() => {
					frm.dirty();
					frappe.show_alert({ message: __("Labor Law values filled in. Save to keep them."), indicator: "blue" });
				});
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
			? __("Add the days that are due to the balances now?")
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
				description: __("Everything already added from this month on is recalculated. Differences are posted as corrections."),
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
						<tr><td>${__("Already posted")}</td><td>${x.posted}${x.added_until ? ` (${__("until {0}", [frappe.datetime.str_to_user(x.added_until)])})` : ""}</td></tr>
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
			(items || []).map((t) => `<div class="indicator-pill ${color}" style="display:flex;width:fit-content;white-space:normal;height:auto;margin:4px 0;padding:4px 10px;border-radius:8px">${frappe.utils.escape_html(t)}</div>`).join("");
		let html = list(x.errors, "red") + list(x.warnings, "orange") + list(x.info, "blue");
		if (!html) html = `<div class="indicator-pill green">${__("No problems found")}</div>`;
		if ((x.allocations || []).length) {
			const kind = { policy: __("Leave Policy (skipped)"), manual: __("Manual"), managed: __("KSA accrual") };
			// folded: with many employees the list would push the last step off the screen
			html += `<details style="margin:10px 0"><summary style="cursor:pointer;display:list-item">${__("Show the leave allocations ({0})", [x.allocations.length])}</summary>
				<div style="max-height:320px;overflow:auto;margin-top:8px"><table class="table table-bordered table-sm" style="margin:0"><thead><tr>
				<th>${__("Allocation")}</th><th>${__("Employee")}</th><th>${__("From")}</th><th>${__("To")}</th><th>${__("Total")}</th><th>${__("Kind")}</th>
				</tr></thead><tbody>${x.allocations
					.map((a) => `<tr><td><a href="/app/leave-allocation/${encodeURIComponent(a.name)}">${a.name}</a></td>
						<td>${frappe.utils.escape_html(a.employee_name || a.employee)}</td><td>${a.from_date}</td><td>${a.to_date}</td>
						<td>${a.total}</td><td>${kind[a.kind] || a.kind}</td></tr>`)
					.join("")}</tbody></table></div></details>`;
		}
		wrapper.html(html);
	});
}
