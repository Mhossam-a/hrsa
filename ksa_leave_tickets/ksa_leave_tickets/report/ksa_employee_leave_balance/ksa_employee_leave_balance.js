frappe.query_reports["KSA Employee Leave Balance"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "employee", label: __("Employee"), fieldtype: "Link", options: "Employee" },
		{ fieldname: "as_on", label: __("As On"), fieldtype: "Date", default: frappe.datetime.get_today() },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		if (column.fieldname === "residence_status") {
			if (data.residence_status.startsWith(__("Expired"))) return `<span style="color:var(--red-600)">${value}</span>`;
			if (data.residence_status.startsWith(__("Expires"))) return `<span style="color:var(--orange-600)">${value}</span>`;
		}
		if (column.fieldname === "unpaid_ytd" && data.unpaid_ytd) return `<b>${value}</b>`;
		return value;
	},
};
