frappe.listview_settings["KSA Ticket Request"] = {
	add_fields: ["status", "settlement"],
	has_indicator_for_draft: 1,
	get_indicator(doc) {
		const colors = { Draft: "gray", "Pending Approval": "orange", Approved: "blue", Issued: "green", Rejected: "red", Cancelled: "red" };
		return [__(doc.status), colors[doc.status] || "gray", `status,=,${doc.status}`];
	},
};
