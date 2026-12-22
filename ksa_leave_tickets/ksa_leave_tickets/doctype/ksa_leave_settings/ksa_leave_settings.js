const ENGINE = "ksa_leave_tickets.accrual.engine";

frappe.ui.form.on("KSA Leave Settings", {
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
		show_end_of_service(frm);
	},
	annual_leave_type: load_preflight,
	start_month: load_preflight,
	accept_existing_allocations: load_preflight,
});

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
		if (!frm.perm[0] || !frm.perm[0].write || rows.every((x) => x.state === "law")) return;
		$(`<button class="btn btn-default btn-sm">${__("Use the Labor Law Values")}</button>`)
			.appendTo(wrapper)
			.on("click", () => {
				frm.set_value(defaults).then(() =>
					frappe.show_alert({ message: __("Labor Law values filled in. Save to keep them."), indicator: "blue" })
				);
			});
	});
}

function show_end_of_service(frm) {
	const link = (route, label, text) =>
		`<div style="padding:8px 0;border-bottom:1px solid var(--border-color)">
			<a href="/app/${route}" style="font-weight:600">${label}</a><div class="text-muted small">${text}</div></div>`;
	frm.get_field("end_html").$wrapper.html(
		link("eosb-provision-settings", __("EOSB Provision Settings"), __("Gratuity Rule, accounts and the monthly provision entry.")) +
			link("gratuity-rule", __("Gratuity Rule"), __("Which salary components count, and the fraction for each year of service.")) +
			link("eosb-provision", __("EOSB Provision"), __("The provision of each month: end of service and unused leave per employee.")) +
			link("ksa-leave-settlement", __("KSA Leave Settlement"), __("Pays the unused annual leave with the last salary."))
	);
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
