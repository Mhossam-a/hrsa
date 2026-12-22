frappe.query_reports["KSA Presence by Department"] = {
	filters: [
		{
			fieldname: "show",
			label: __("Show"),
			fieldtype: "Select",
			options: [
				{ value: "By Department", label: __("By Department") },
				{ value: "People on Leave", label: __("People on Leave") },
				{ value: "Everybody", label: __("Everybody") },
			],
			default: "By Department",
			reqd: 1,
		},
		{ fieldname: "date", label: __("Date"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "department", label: __("Department"), fieldtype: "Link", options: "Department" },
	],
	onload(report) {
		report.page.add_inner_button(__("People Board"), () => frappe.set_route("ksa-people-board"));
	},
};
