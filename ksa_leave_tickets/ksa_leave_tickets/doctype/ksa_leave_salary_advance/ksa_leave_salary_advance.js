frappe.ui.form.on("KSA Leave Salary Advance", {
	setup(frm) {
		frm.set_query("leave_application", () => ({
			filters: { employee: frm.doc.employee, docstatus: 1, status: "Approved" },
		}));
	},
	refresh(frm) {
		if (frm.doc.payroll_entry) {
			frm.add_custom_button(__("Payroll Entry"), () => frappe.set_route("Form", "Payroll Entry", frm.doc.payroll_entry), __("View"));
		}
		if (frm.doc.salary_slip) {
			frm.add_custom_button(__("Salary Slip"), () => frappe.set_route("Form", "Salary Slip", frm.doc.salary_slip), __("View"));
		}
		if (frm.doc.docstatus === 1 && frm.doc.status === "Payroll Entry Created") {
			frm.dashboard.set_headline(__("Next: open the Payroll Entry, submit it to create the salary slip, then submit the slip and make the bank entry."));
		}
	},
});
