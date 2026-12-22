(() => {
	const ENTRY = "ksa_leave_tickets.insurance.entry";
	const last_month = frappe.datetime.add_months(frappe.datetime.month_start(), -1);
	const months = [__("January"), __("February"), __("March"), __("April"), __("May"), __("June"), __("July"), __("August"), __("September"), __("October"), __("November"), __("December")];

	frappe.query_reports["KSA Social Insurance"] = {
		filters: [
			{
				fieldname: "month",
				label: __("Month"),
				fieldtype: "Select",
				options: months.map((label, i) => ({ value: String(i + 1), label })),
				default: String(Number(last_month.slice(5, 7))),
				reqd: 1,
			},
			{ fieldname: "year", label: __("Year"), fieldtype: "Int", default: Number(last_month.slice(0, 4)), reqd: 1 },
			{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company"), reqd: 1 },
			{ fieldname: "department", label: __("Department"), fieldtype: "Link", options: "Department" },
			{
				fieldname: "group",
				label: __("Nationality Group"),
				fieldtype: "Select",
				options: ["", ...["Saudi", "Saudi (New System)", "GCC Citizen", "Non-Saudi"].map((x) => ({ value: x, label: __(x) }))],
			},
			{ fieldname: "employee", label: __("Employee"), fieldtype: "Link", options: "Employee" },
			{ fieldname: "only_attention", label: __("Only Needing Attention"), fieldtype: "Check" },
		],
		onload(report) {
			if (frappe.user.has_role(["HR Manager", "Accounts Manager", "System Manager"])) {
				report.page.add_inner_button(__("Entry for the Employer Share"), () => make_entry(report));
			}
			report.page.add_inner_button(__("Rates and Settings"), () => frappe.set_route("Form", "KSA HR Settings"));
		},
		formatter(value, row, column, data, default_formatter) {
			if (!data && column.disable_total) return "";
			value = default_formatter(value, row, column, data);
			if (data && data.problem && ["problem", "difference"].includes(column.fieldname)) {
				return `<span style="color:var(--red-600);font-weight:600">${value}</span>`;
			}
			return value;
		},
	};

	// The company's share is a cost of its own: it is in no salary slip, so it gets a draft Journal Entry
	function make_entry(report) {
		const { month, year, company } = report.get_values();
		const first = `${year}-${String(month).padStart(2, "0")}-01`;
		frappe.call({ method: `${ENTRY}.prepare`, args: { company, month: first }, freeze: true }).then((r) => {
			const p = r.message;
			if (p.entry) {
				frappe.msgprint(__("The employer share of this month is already in {0}", [`<a href="/app/journal-entry/${encodeURIComponent(p.entry)}">${p.entry}</a>`]));
				return;
			}
			const about = [__("{0} for {1} employees.", [`<b>${format_currency(p.amount, p.currency)}</b>`, p.employees])];
			if (p.problems) about.push(`<span style="color:var(--orange-600)">${__("{0} employees are not counted yet: see Needs Attention.", [p.problems])}</span>`);
			const accounts = (root_type) => () => ({ filters: { company, is_group: 0, root_type, account_type: ["not in", ["Payable", "Receivable"]] } });
			const d = new frappe.ui.Dialog({
				title: __("Employer Share of {0} {1}", [months[month - 1], year]),
				fields: [
					{ fieldname: "about", fieldtype: "HTML", options: `<p>${about.join("<br>")}</p>` },
					{ fieldname: "expense_account", fieldtype: "Link", options: "Account", label: __("Expense Account"), reqd: 1, default: p.expense_account, get_query: accounts("Expense") },
					{ fieldname: "payable_account", fieldtype: "Link", options: "Account", label: __("GOSI Payable Account"), reqd: 1, default: p.payable_account, get_query: accounts("Liability"), description: __("The same account as on the salary component of the employee share, so one payment settles both.") },
				],
				primary_action_label: __("Create a Draft"),
				primary_action(values) {
					frappe
						.call({ method: `${ENTRY}.create`, args: { company, month: first, expense_account: values.expense_account, payable_account: values.payable_account }, freeze: true })
						.then((x) => {
							d.hide();
							frappe.set_route("Form", "Journal Entry", x.message);
						});
				},
			});
			d.show();
		});
	}
})();
