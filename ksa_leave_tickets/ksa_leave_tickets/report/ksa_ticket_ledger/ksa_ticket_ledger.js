frappe.query_reports["KSA Ticket Ledger"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "employee", label: __("Employee"), fieldtype: "Link", options: "Employee" },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date", description: __("Empty: from the first ticket") },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today() },
	],
	formatter(value, row, column, data, default_formatter) {
		const number = value;
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		const colored = (text, color) => `<span dir="ltr" style="color:var(--${color}-600);font-weight:600">${text}</span>`;
		if (column.fieldname === "tickets") {
			if (!number) return "";
			return number > 0 ? colored(`+${number}`, "green") : colored(number, data.kind === "Used" || data.kind === "Cashed" ? "blue" : "red");
		}
		if (column.fieldname === "balance") return `<b>${value}</b>`;
		if (column.fieldname === "amount" && !number) return "";
		return value;
	},
};
