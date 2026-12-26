frappe.listview_settings["KSA Return Ticket Decision"] = {
	get_indicator(doc) {
		const colors = { Draft: "red", "Company Pays": "blue", "Employee Pays": "orange", "No Ticket": "gray", Issued: "green", Cancelled: "darkgrey" };
		return [__(doc.status), colors[doc.status] || "gray", `status,=,${doc.status}`];
	},
};
