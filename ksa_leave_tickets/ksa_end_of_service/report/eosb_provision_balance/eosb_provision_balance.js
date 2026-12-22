frappe.query_reports["EOSB Provision Balance"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			reqd: 1,
			default: frappe.defaults.get_user_default("Company"),
		},
		{
			fieldname: "as_of_date",
			label: __("As of Date"),
			fieldtype: "Date",
			reqd: 1,
			default: frappe.datetime.get_today(),
		},
		{ fieldname: "department", label: __("Department"), fieldtype: "Link", options: "Department" },
		{ fieldname: "employee", label: __("Employee"), fieldtype: "Link", options: "Employee" },
		{
			fieldname: "show",
			label: __("Show"),
			fieldtype: "Select",
			options: [
				{ value: "All", label: __("All") },
				{ value: "In Provision", label: __("In Provision") },
				{ value: "Not in Provision", label: __("Not in Provision") },
			],
			default: "All",
		},
		// unticked checkboxes are not sent to the server, so these are "Hide" filters (default off = show)
		{
			fieldname: "hide_booked",
			label: __("Hide Booked Amounts"),
			fieldtype: "Check",
			default: 0,
		},
		{
			fieldname: "hide_gl",
			label: __("Hide GL"),
			fieldtype: "Check",
			default: 0,
		},
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		if (["eosb_unbooked", "leave_unbooked"].includes(column.fieldname) && data[column.fieldname]) {
			value = `<span style="color:#a45a06;font-weight:600">${value}</span>`;
		}
		if (column.fieldname === "note" && data.note) {
			value = `<span style="color:#b42318">${value}</span>`;
		}
		return value;
	},
};
