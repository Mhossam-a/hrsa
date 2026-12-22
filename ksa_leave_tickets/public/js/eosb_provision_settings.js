// the settings screen of the stand-alone eosb_provision app, while that app is still installed
frappe.ui.form.on("EOSB Provision Settings", {
	refresh(frm) {
		frm.disable_form();
		frm.set_intro(
			`${__("This screen is not used any more. Its settings are in:")} <a href="/app/ksa-hr-settings">${__("KSA HR Settings")}</a>`,
			"orange"
		);
	},
});
