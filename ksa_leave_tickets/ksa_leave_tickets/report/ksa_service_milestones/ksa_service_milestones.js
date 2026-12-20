frappe.query_reports["KSA Service Milestones"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "as_on", label: __("As On"), fieldtype: "Date", default: frappe.datetime.get_today() },
		{ fieldname: "months_ahead", label: __("Months Ahead"), fieldtype: "Int", default: 3 },
		{ fieldname: "months_back", label: __("Months Back"), fieldtype: "Int", default: 1 },
	],
};
