// Annual leave days for a group of employees
const KSA_CATEGORY = "ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_leave_category.ksa_leave_category";

frappe.ui.form.on("KSA Leave Category", {
	refresh(frm) {
		if (frm.is_new()) return;
		show_members(frm);
		if (!frappe.user.has_role(["HR Manager", "System Manager"])) return;
		const button = frm.add_custom_button(__("Add Employees"), () =>
			frappe.require("ksa_leave_category.bundle.js", () =>
				ksa_hr.leave_category_dialog({ category: frm.doc.name, done: () => show_members(frm) })
			)
		);
		button.removeClass("btn-default").addClass("btn-primary-light");
	},
	same_days_every_year(frm) {
		if (frm.doc.same_days_every_year) {
			frm.set_value("days_after_threshold", frm.doc.days_before_threshold);
			frm.set_value("threshold_years", 0);
		}
	},
});

function show_members(frm) {
	frappe.call({ method: `${KSA_CATEGORY}.get_members`, args: { category: frm.doc.name } }).then((r) => {
		const data = r.message || { current: 0, employees: [] };
		const names = data.employees
			.map((e) => `<a href="/app/employee/${encodeURIComponent(e.name)}">${frappe.utils.escape_html(e.employee_name || e.name)}</a>`)
			.join(__(", "));
		const more = data.current > data.employees.length ? " …" : "";
		frm.get_field("employees_html").$wrapper.html(
			`<p class="text-muted">${__("Active employees in this category today: {0}", [data.current])}</p>` +
				(names ? `<p>${names}${more}</p>` : "")
		);
	});
}
