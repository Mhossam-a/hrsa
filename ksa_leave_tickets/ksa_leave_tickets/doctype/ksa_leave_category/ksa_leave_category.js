// Annual leave days for a group of employees, and a tool to add the category to many employees.
const KSA_CATEGORY = "ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_leave_category.ksa_leave_category";

frappe.ui.form.on("KSA Leave Category", {
	refresh(frm) {
		frm.layout.show_message(); // refresh runs again after save: clear before adding the hint
		frm.set_intro(
			__(
				"Employees without a category get the days in KSA Leave Settings (Labor Law: 21, then 30 after 5 years). Add this category to an employee in the Annual Leave Category table on the Employee, with the date it starts."
			),
			"blue"
		);
		if (frm.is_new()) return;
		show_members(frm);
		if (frappe.user.has_role(["HR Manager", "System Manager"])) {
			frm.add_custom_button(__("Assign to Employees"), () => assign_dialog(frm));
		}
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
			.join("، ");
		const more = data.current > data.employees.length ? " …" : "";
		frm.get_field("employees_html").$wrapper.html(
			`<p class="text-muted">${__("Active employees in this category today: {0}", [data.current])}</p>` +
				(names ? `<p>${names}${more}</p>` : "")
		);
	});
}

function assign_dialog(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Assign {0} to Employees", [frm.doc.name]),
		fields: [
			{ fieldname: "from_date", fieldtype: "Date", label: __("From Date"), reqd: 1, default: frappe.datetime.get_today(),
			  description: __("The days of this category start on this date. Earlier months keep the employee's previous days.") },
			{ fieldname: "reason", fieldtype: "Data", label: __("Reason") },
			{ fieldname: "only_without_category", fieldtype: "Check", label: __("Only employees without a category"), default: 1 },
			{ fieldname: "sb", fieldtype: "Section Break", label: __("Which Employees (leave empty for all active)") },
			{ fieldname: "company", fieldtype: "Link", options: "Company", label: __("Company") },
			{ fieldname: "department", fieldtype: "Link", options: "Department", label: __("Department") },
			{ fieldname: "branch", fieldtype: "Link", options: "Branch", label: __("Branch") },
			{ fieldname: "cb", fieldtype: "Column Break" },
			{ fieldname: "grade", fieldtype: "Link", options: "Employee Grade", label: __("Grade") },
			{ fieldname: "designation", fieldtype: "Link", options: "Designation", label: __("Designation") },
			{ fieldname: "employment_type", fieldtype: "Link", options: "Employment Type", label: __("Employment Type") },
		],
		primary_action_label: __("Assign"),
		primary_action(values) {
			const filters = {};
			["company", "department", "branch", "grade", "designation", "employment_type"].forEach((k) => {
				if (values[k]) filters[k] = values[k];
			});
			frappe
				.call({
					method: `${KSA_CATEGORY}.assign`,
					args: {
						category: frm.doc.name,
						from_date: values.from_date,
						reason: values.reason,
						only_without_category: values.only_without_category ? 1 : 0,
						filters,
					},
					freeze: true,
					freeze_message: __("Assigning..."),
				})
				.then((r) => {
					d.hide();
					const res = r.message || {};
					let msg = __("Added to {0} employee(s). Skipped {1}.", [res.added || 0, res.skipped || 0]);
					if ((res.failed || []).length) {
						msg += "<br><br>" + __("Not saved:") + "<br>" + res.failed.map(frappe.utils.escape_html).join("<br>");
					}
					frappe.msgprint({ message: msg, title: __("Assign to Employees"), indicator: res.failed && res.failed.length ? "orange" : "green" });
					show_members(frm);
				});
		},
	});
	d.show();
}
