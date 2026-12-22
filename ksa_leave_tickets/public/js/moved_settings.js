// the settings screens of the stand-alone apps (eosb_provision, ess_hub), while such an app is still installed
["EOSB Provision Settings", "ESS Hub Settings"].forEach((doctype) =>
	frappe.ui.form.on(doctype, {
		refresh(frm) {
			frm.disable_form();
			frm.clear_custom_buttons();
			frm.set_intro(
				`${__("This screen is not used any more. Its settings are in:")} <a href="/app/ksa-hr-settings">${__("KSA HR Settings")}</a>`,
				"orange"
			);
		},
	})
);
