frappe.query_reports["KSA Leave Balance Reconciliation"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "as_on", label: __("As On"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "employee", label: __("Employee"), fieldtype: "Link", options: "Employee" },
		{ fieldname: "leave_type", label: __("Leave Type"), fieldtype: "Link", options: "Leave Type", description: __("Default: the annual leave type in KSA Leave Settings") },
		{ fieldname: "only_issues", label: __("Only Issues"), fieldtype: "Check" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && column.fieldname === "status") {
			const color = data.status === __("OK") ? "green" : "red";
			return `<span class="indicator-pill ${color}">${value}</span>`;
		}
		return value;
	},
};
