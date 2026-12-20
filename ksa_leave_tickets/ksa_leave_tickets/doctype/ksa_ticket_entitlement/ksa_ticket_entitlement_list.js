frappe.listview_settings["KSA Ticket Entitlement"] = {
	add_fields: ["status"],
	get_indicator(doc) {
		const colors = { Available: "green", Requested: "orange", Used: "blue", Cashed: "blue", Expired: "gray", Cancelled: "red" };
		return [__(doc.status), colors[doc.status] || "gray", `status,=,${doc.status}`];
	},
};
