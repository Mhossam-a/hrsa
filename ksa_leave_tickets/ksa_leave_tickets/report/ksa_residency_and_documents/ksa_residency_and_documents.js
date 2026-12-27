frappe.query_reports["KSA Residency and Documents"] = {
	filters: [
		{
			fieldname: "show",
			label: __("Show"),
			fieldtype: "Select",
			options: [
				{ value: "To Renew", label: __("To Renew") },
				...["Expired", "Expires Soon", "Valid", "No Date", "All"].map((x) => ({ value: x, label: __(x) })),
			],
			default: "To Renew",
			reqd: 1,
		},
		{
			fieldname: "document",
			label: __("Document"),
			fieldtype: "Select",
			options: ["", ...["Iqama", "Work Permit", "Medical Insurance", "Passport"].map((x) => ({ value: x, label: __(x) }))],
		},
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "department", label: __("Department"), fieldtype: "Link", options: "Department" },
		{ fieldname: "employee", label: __("Employee"), fieldtype: "Link", options: "Employee" },
	],
	onload(report) {
		report.page.add_inner_button(__("Alert Days"), () => frappe.set_route("Form", "KSA HR Settings"));
		// "Renew" in a row opens the renewal of that document
		$(report.page.main).on("click", "[data-ksa-renew]", (e) => {
			const { employee, document, dependent } = JSON.parse(e.currentTarget.getAttribute("data-ksa-renew"));
			frappe.new_doc("KSA Document Renewal", { employee, document, dependent });
		});
	},
	formatter(value, row, column, data, default_formatter) {
		if (data && column.fieldname === "renew") {
			if (!frappe.model.can_create("KSA Document Renewal")) return "";
			const about = JSON.stringify({ employee: data.employee, document: data.document, dependent: data.dependent || "" });
			return `<button class="btn btn-default btn-xs" data-ksa-renew="${frappe.utils.escape_html(about)}">${__("Renew")}</button>`;
		}
		value = default_formatter(value, row, column, data);
		const color = data && (data.urgent ? "red" : { "Expires Soon": "orange" }[data.state]);
		if (color && ["days_left", "state_label", "expiry"].includes(column.fieldname)) {
			return `<span style="color:var(--${color}-600);font-weight:600">${value}</span>`;
		}
		return value;
	},
};
