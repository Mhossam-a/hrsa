frappe.query_reports["KSA Leave Accrual Statement"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "employee", label: __("Employee"), fieldtype: "Link", options: "Employee" },
		{ fieldname: "from_month", label: __("From Month"), fieldtype: "Date", default: frappe.datetime.year_start() },
		{ fieldname: "to_month", label: __("To Month"), fieldtype: "Date", default: frappe.datetime.get_today() },
		{ fieldname: "show", label: __("Show"), fieldtype: "Select", options: "Posted\nIncluding Preview", default: "Posted" },
	],
	formatter(value, row, column, data, default_formatter) {
		if (!data && column.disable_total) return ""; // total row: this column is not a sum
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		if (column.fieldname === "difference" && Math.abs(data.difference || 0) >= 0.001) return `<span style="color:var(--red-600)">${value}</span>`;
		if (column.fieldname === "status" && data.status !== __("Posted")) return `<span style="color:var(--orange-600)">${value}</span>`;
		if (column.fieldname === "unpaid_days" && data.unpaid_days) return `<b>${value}</b>`;
		return value;
	},
};
