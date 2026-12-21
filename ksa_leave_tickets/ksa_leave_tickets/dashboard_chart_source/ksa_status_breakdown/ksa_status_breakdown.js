frappe.provide("frappe.dashboards.chart_sources");

frappe.dashboards.chart_sources["KSA Status Breakdown"] = {
	method: "ksa_leave_tickets.ksa_leave_tickets.dashboard_chart_source.ksa_status_breakdown.ksa_status_breakdown.get",
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
		},
	],
};
