frappe.query_reports["KSA Ticket Register"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "employee", label: __("Employee"), fieldtype: "Link", options: "Employee" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "\nDraft\nPending Approval\nApproved\nIssued\nRejected\nCancelled" },
		{ fieldname: "settlement", label: __("Settlement"), fieldtype: "Select", options: "\nCompany Booking\nCash in Lieu" },
		{ fieldname: "travelling", label: __("Who Is Travelling"), fieldtype: "Select", options: "\nEmployee and Family\nEmployee Only\nFamily Only" },
		{ fieldname: "from_date", label: __("Request Date From"), fieldtype: "Date", default: frappe.datetime.year_start() },
		{ fieldname: "to_date", label: __("Request Date To"), fieldtype: "Date", default: frappe.datetime.year_end() },
		{ fieldname: "only_attention", label: __("Only Needing Attention"), fieldtype: "Check" },
	],
	formatter(value, row, column, data, default_formatter) {
		if (!data && column.disable_total) return ""; // total row: this column is not a sum
		value = default_formatter(value, row, column, data);
		if (data && column.fieldname === "attention" && data.attention) {
			return `<span style="color:var(--red-600);font-weight:600">${value}</span>`;
		}
		if (data && column.fieldname === "leave_status" && data.leave_problem) {
			return `<span style="color:var(--red-600);font-weight:600">${value}</span>`;
		}
		if (data && column.fieldname === "over_fare" && data.over_fare > 0) {
			return `<span style="color:var(--orange-600);font-weight:600">${value}</span>`;
		}
		return value;
	},
};
