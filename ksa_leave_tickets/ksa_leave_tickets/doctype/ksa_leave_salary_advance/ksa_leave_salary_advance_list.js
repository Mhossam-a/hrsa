frappe.listview_settings["KSA Leave Salary Advance"] = {
	add_fields: ["status"],
	get_indicator(doc) {
		const colors = {
			Draft: "gray", "Payroll Entry Created": "orange", "Salary Slip Created": "blue",
			"Salary Slip Submitted": "green", "Payroll Cancelled": "red", Cancelled: "red",
		};
		return [__(doc.status), colors[doc.status] || "gray", `status,=,${doc.status}`];
	},
};
