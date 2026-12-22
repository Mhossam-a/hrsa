frappe.ui.form.on("EOSB Provision Settings", {
	setup(frm) {
		[
			"default_expense_account",
			"default_provision_account",
			"leave_expense_account",
			"leave_provision_account",
			"opening_counter_account",
		].forEach((field) =>
			frm.set_query(field, "company_accounts", (doc, cdt, cdn) => ({
				filters: { company: locals[cdt][cdn].company, is_group: 0 },
			}))
		);
		frm.set_query("cost_center", "company_accounts", (doc, cdt, cdn) => ({
			filters: { company: locals[cdt][cdn].company, is_group: 0 },
		}));
	},

	refresh(frm) {
		if (!frm.doc.gratuity_rule || !(frm.doc.company_accounts || []).length) {
			frm.set_intro(
				__("Choose the Gratuity Rule, then add one row per company in Company Accounts (Journal Entries section)."),
				"blue"
			);
		}
		frm.add_custom_button(__("Create Saudi Gratuity Rule"), () => create_saudi_rule(frm));
		frm.add_custom_button(__("Settings Guide"), () => frappe.set_route("ksa-settings-guide", "eosb"));
		frappe.call({ method: "ksa_leave_tickets.ksa_end_of_service.setup.legacy_status" }).then((r) => {
			if (r.message) frm.dashboard.add_comment(r.message, "orange", true);
		});
	},
});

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
				.call({ method: "ksa_leave_tickets.ksa_end_of_service.saudi_rule.create_saudi_rule", args: values, freeze: true })
				.then((r) => {
					d.hide();
					frm.set_value("gratuity_rule", r.message);
					frappe.show_alert({ message: __("Gratuity Rule {0} created. Save the settings to use it.", [r.message]), indicator: "green" });
				});
		},
	});
	d.show();
}
