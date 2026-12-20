frappe.listview_settings["KSA Leave Accrual Log"] = {
	add_fields: ["status", "entry_type", "accrued_days"],
	get_indicator(doc) {
		const colors = { Posted: "green", Preview: "blue", Skipped: "orange", Reversed: "red" };
		const label = doc.status === "Posted" && doc.entry_type === "Correction" ? __("Correction") : __(doc.status);
		return [label, colors[doc.status] || "gray", `status,=,${doc.status}`];
	},
};
