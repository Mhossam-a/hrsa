// Settings Guide: a tab for each topic of guide/<lang>/. Route: ksa-settings-guide/<topic or section>.
// The page itself is public/js/ksa_settings_guide.bundle.js
frappe.pages["ksa-settings-guide"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Settings Guide"), single_column: true });
	frappe.require("ksa_settings_guide.bundle.js", () => {
		wrapper.ksa_guide = new frappe.ksa_settings_guide(page);
	});
};

frappe.pages["ksa-settings-guide"].on_page_show = function (wrapper) {
	wrapper.ksa_guide && wrapper.ksa_guide.follow_route();
};
