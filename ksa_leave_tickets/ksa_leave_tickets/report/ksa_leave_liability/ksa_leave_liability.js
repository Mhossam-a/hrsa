frappe.query_reports["KSA Leave Liability"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", reqd: 1, default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "as_on", label: __("As On"), fieldtype: "Date", reqd: 1, default: frappe.datetime.get_today() },
		{ fieldname: "department", label: __("Department"), fieldtype: "Link", options: "Department" },
		{ fieldname: "leave_type", label: __("Leave Type"), fieldtype: "Link", options: "Leave Type", description: __("Default: the annual leave type in KSA Leave Settings") },
		{ fieldname: "wage_basis", label: __("Wage Basis"), fieldtype: "Select", options: "\nSalary Structure Assignment Base\nLast Salary Slip Gross\nGratuity Rule Components", description: __("Empty: as in KSA Leave Settings") },
		{ fieldname: "divisor", label: __("Days in a Month"), fieldtype: "Int", description: __("Empty: as in KSA Leave Settings") },
		{ fieldname: "include_zero", label: __("Include Zero Balances"), fieldtype: "Check" },
	],
	formatter(value, row, column, data, default_formatter) {
		if (!data && column.disable_total) return ""; // total row: this column is not a sum
		return default_formatter(value, row, column, data);
	},
};
