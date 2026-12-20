frappe.query_reports["KSA Unpaid Leave Impact"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "employee", label: __("Employee"), fieldtype: "Link", options: "Employee" },
		{ fieldname: "from_month", label: __("From Month"), fieldtype: "Date", default: frappe.datetime.year_start() },
		{ fieldname: "to_month", label: __("To Month"), fieldtype: "Date", default: frappe.datetime.get_today() },
	],
};
