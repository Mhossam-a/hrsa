frappe.query_reports["KSA Employment Contracts"] = {
	filters: [
		{
			fieldname: "show",
			label: __("Show"),
			fieldtype: "Select",
			options: [
				{ value: "Ending Soon", label: __("Ending Soon") },
				{ value: "Ended, Not Renewed", label: __("Ended, Not Renewed") },
				{ value: "All Running", label: __("All Running") },
				{ value: "Employees Without a Contract", label: __("Employees Without a Contract") },
			],
			default: "Ending Soon",
			reqd: 1,
		},
		{ fieldname: "days", label: __("Ending in (Days)"), fieldtype: "Int", default: 90, depends_on: "eval:doc.show=='Ending Soon'" },
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "department", label: __("Department"), fieldtype: "Link", options: "Department" },
		{ fieldname: "employee", label: __("Employee"), fieldtype: "Link", options: "Employee" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && column.fieldname === "days_left" && data.days_left !== null && data.days_left <= 30) {
			return `<span style="color:var(--red-600);font-weight:600">${value}</span>`;
		}
		return value;
	},
};
