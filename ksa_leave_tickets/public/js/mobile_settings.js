// KSA HR Settings, Mobile App tab: the app's link, and the buttons that work on its screens
const MOBILE = "ksa_leave_tickets.ksa_mobile_app";

frappe.ui.form.on("KSA HR Settings", {
	refresh(frm) {
		// the link in the mobile app opens this tab (v16 does it by itself)
		if (window.location.hash === "#mobile_tab" && !frm.opened_mobile_tab) {
			frm.opened_mobile_tab = true;
			frm.layout.tabs.find((tab) => tab.df.fieldname === "mobile_tab").set_active();
		}
		const link = `${window.location.origin}/ess`;
		const wrapper = frm.get_field("mobile_html").$wrapper.html(`
			<p>${__("Employees open this link on the phone, then choose Install the app from their profile:")}
				<a href="/ess" target="_blank" dir="ltr"><b>${frappe.utils.escape_html(link)}</b></a></p>
			<p class="text-muted small">${__("The same settings are inside the app, under Profile, App control center.")}</p>
			<div class="mobile-buttons" style="display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px"></div>`);
		const button = (label, action) =>
			$(`<button class="btn btn-default btn-sm">${label}</button>`).appendTo(wrapper.find(".mobile-buttons")).on("click", action);

		button(__("Open the App"), () => window.open("/ess", "_blank"));
		button(__("Copy the Link"), () => frappe.utils.copy_to_clipboard(link));
		if (!(frm.perm[1] && frm.perm[1].write)) return; // the tab belongs to HR
		button(__("Add DocTypes to the App"), () => saved(frm, () => add_doctypes(frm)));
		button(__("Change How a Request Looks"), change_form);
		button(__("Put Back the Recommended Screens"), () =>
			saved(frm, () =>
				frappe
					.call({ method: `${MOBILE}.settings.reset_default_modules`, freeze: true })
					.then((r) => done(frm, r.message.added))
			)
		);
	},
});

// these buttons save on the server and reload the form
function saved(frm, action) {
	if (frm.is_dirty()) return frappe.msgprint(__("Save your changes first."));
	action();
}

function done(frm, added) {
	frappe.show_alert({ message: __("{0} screens added", [added]), indicator: added ? "green" : "blue" });
	if (added) frm.reload_doc();
}

function add_doctypes(frm) {
	frappe.call({ method: `${MOBILE}.api.admin.discover`, freeze: true }).then(({ message: rows }) => {
		if (!(rows || []).length) {
			return frappe.msgprint(__("Nothing new to add. All suitable DocTypes are already in the list."));
		}
		const d = new frappe.ui.Dialog({
			title: __("Add DocTypes to the App"),
			fields: [
				{
					fieldname: "doctypes",
					fieldtype: "MultiCheck",
					label: __("DocTypes"),
					columns: 2,
					options: rows.map((r) => ({ label: __(r.name), value: r.name })),
				},
			],
			primary_action_label: __("Add"),
			primary_action: ({ doctypes }) => {
				if (!(doctypes || []).length) return;
				d.hide();
				frappe
					.call({ method: `${MOBILE}.api.admin.add_doctypes`, args: { doctypes }, freeze: true })
					.then((r) => done(frm, r.message.added));
			},
		});
		d.show();
	});
}

function change_form() {
	const d = new frappe.ui.Dialog({
		title: __("Change How a Request Looks"),
		fields: [{ fieldname: "doctype", fieldtype: "Link", options: "DocType", label: __("DocType"), reqd: 1 }],
		primary_action_label: __("Open"),
		primary_action: ({ doctype }) => {
			d.hide();
			frappe.db.exists("ESS Hub Form Layout", doctype).then((exists) => {
				if (exists) frappe.set_route("Form", "ESS Hub Form Layout", doctype);
				else frappe.new_doc("ESS Hub Form Layout", { reference_doctype: doctype });
			});
		},
	});
	d.show();
}
