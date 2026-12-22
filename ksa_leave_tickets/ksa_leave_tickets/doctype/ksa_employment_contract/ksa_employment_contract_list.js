frappe.listview_settings["KSA Employment Contract"] = {
	add_fields: ["status", "end_date", "contract_type"],
	has_indicator_for_draft: 1,
	has_indicator_for_cancelled: 1,
	get_indicator(doc) {
		const color = { Draft: "red", "Not Started": "blue", Active: "green", Ended: "orange", Replaced: "gray", Cancelled: "red" };
		if (doc.status === "Active" && doc.contract_type === "Fixed Term" && doc.end_date) {
			const left = frappe.datetime.get_day_diff(doc.end_date, frappe.datetime.get_today());
			if (left <= 60) return [__("Ends in {0} days", [left]), "orange", "status,=,Active"];
		}
		return [__(doc.status), color[doc.status] || "gray", `status,=,${doc.status}`];
	},
};
