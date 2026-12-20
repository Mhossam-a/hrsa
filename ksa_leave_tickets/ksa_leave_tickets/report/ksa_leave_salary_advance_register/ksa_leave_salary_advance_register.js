frappe.query_reports["KSA Leave Salary Advance Register"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "employee", label: __("Employee"), fieldtype: "Link", options: "Employee" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "\nPayroll Entry Created\nSalary Slip Created\nSalary Slip Submitted\nPayroll Cancelled\nCancelled" },
		{ fieldname: "from_date", label: __("From Month"), fieldtype: "Date", default: frappe.datetime.year_start() },
		{ fieldname: "to_date", label: __("To Month"), fieldtype: "Date", default: frappe.datetime.year_end() },
	],
	formatter(value, row, column, data, default_formatter) {
		if (!data && column.disable_total) return ""; // total row: this column is not a sum
		value = default_formatter(value, row, column, data);
		if (data && column.fieldname === "check" && data.check) return `<span style="color:var(--red-600)">${value}</span>`;
		return value;
	},
};
