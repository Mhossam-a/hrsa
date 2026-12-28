frappe.query_reports["KSA Leave Balances"] = {
	filters: [
		{
			fieldname: "show",
			label: __("Show"),
			fieldtype: "Select",
			options: [
				"Everyone",
				"Needs Attention",
				"Waiting for Approval",
				"Below Zero",
				"Asked for More Than the Balance",
				"Days That End Soon",
				"More Than a Year's Days",
				"No Leave for a Year",
				"Without a Balance",
			].map((value) => ({ value, label: __(value) })),
			default: "Everyone",
			reqd: 1,
		},
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "as_on", label: __("As On"), fieldtype: "Date", reqd: 1, default: frappe.datetime.get_today(), description: __("A date ahead adds the days earned by then") },
		{ fieldname: "department", label: __("Department"), fieldtype: "Link", options: "Department" },
		{ fieldname: "employee", label: __("Employee"), fieldtype: "Link", options: "Employee" },
		{ fieldname: "leave_type", label: __("Leave Type"), fieldtype: "Link", options: "Leave Type", description: __("Default: the annual leave type in KSA HR Settings") },
		{ fieldname: "other_leaves", label: __("Other Leaves"), fieldtype: "Check", default: 1 },
	],
	formatter(value, row, column, data, default_formatter) {
		if (!data && column.disable_total) return ""; // total row: this column is not a sum
		const amount = value;
		const field = column.fieldname;
		value = default_formatter(value, row, column, data);
		// in Arabic the minus would jump to the other side of the number
		if (typeof amount === "number" && amount < 0) value = `<span dir="ltr">${value}</span>`;
		if (!data) return value;
		// nothing there: an empty cell is easier to read than 0.00
		if (amount === null || amount === undefined || amount === "") return "";
		if (!amount && ["carried", "taken", "lapsed", "to_lapse", "booked", "waiting", "sick_used"].includes(field)) return "";
		if (field === "sick_pay") value = `${flt(amount, 1)}%`;
		if (["balance", "expected", "available"].includes(field)) {
			value = amount < 0 ? `<span style="color:var(--red-600);font-weight:600">${value}</span>` : `<b>${value}</b>`;
		} else if (["attention", "waiting"].includes(field) || (field === "sick_pay" && amount < 100)) {
			value = `<span style="color:var(--orange-600);font-weight:600">${value}</span>`;
		}
		// a click on the days opens what they are made of
		const link = amount && frappe.query_reports["KSA Leave Balances"].ksa_link(field, data);
		return link ? `<a href="${link}" target="_blank">${value}</a>` : value;
	},
	ksa_link(field, data) {
		const open = (path, more) => `/app/${path}?` + new URLSearchParams({ employee: data.employee, ...more });
		if (field === "added" && data.live) {
			// month by month
			return open("query-report/KSA Leave Accrual Statement", { company: data.company, from_month: data.period_from, to_month: data.period_to });
		}
		if (["taken", "booked"].includes(field)) return open("leave-application", { leave_type: data.leave_type, docstatus: 1 });
		if (field === "waiting") return open("leave-application", { leave_type: data.leave_type, status: "Open" });
	},
};
