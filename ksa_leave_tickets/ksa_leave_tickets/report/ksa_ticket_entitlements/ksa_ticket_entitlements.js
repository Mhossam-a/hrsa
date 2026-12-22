frappe.query_reports["KSA Ticket Entitlements"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "employee", label: __("Employee"), fieldtype: "Link", options: "Employee" },
		{ fieldname: "ticket_policy", label: __("Ticket Policy"), fieldtype: "Link", options: "KSA Ticket Policy" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "\nAvailable\nRequested\nUsed\nCashed\nExpired\nCancelled" },
		{ fieldname: "tickets_for", label: __("Tickets For"), fieldtype: "Select", options: ["", { value: "Employee Only", label: __("Employee Only") }, { value: "With Family", label: __("With Family") }] },
		{ fieldname: "from_date", label: __("Due From"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("Due To"), fieldtype: "Date" },
	],
	formatter(value, row, column, data, default_formatter) {
		if (!data && column.disable_total) return ""; // total row: this column is not a sum
		value = default_formatter(value, row, column, data);
		if (data && column.fieldname === "days_left" && data.days_left !== null && data.days_left <= 30) {
			return `<span style="color:var(--red-600);font-weight:600">${value}</span>`;
		}
		return value;
	},
};
