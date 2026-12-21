// KSA Leave & Tickets: salary in advance from an approved leave
const KSA_ADVANCE = "ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_leave_salary_advance.ksa_leave_salary_advance";
const KSA_TICKET_LEAVE = "ksa_leave_tickets.tickets.leave";

frappe.ui.form.on("Leave Application", {
	refresh(frm) {
		if (frm.is_new()) return;
		show_tickets(frm);
		frappe.call({ method: `${KSA_ADVANCE}.get_for_leave`, args: { leave_application: frm.doc.name } }).then((r) => {
			const rows = r.message || [];
			if (rows.length) {
				const text = rows
					.map((a) => `<a href="/app/ksa-leave-salary-advance/${encodeURIComponent(a.name)}">${a.name}</a> · ${a.start_date.slice(0, 7)} · ${__(a.status)}${a.net_pay ? " · " + format_currency(a.net_pay, a.currency) : ""}`)
					.join("<br>");
				frm.dashboard.add_comment(`${__("Salary in advance")}:<br>${text}`, "blue", true);
			} else if (frm.doc.ksa_pay_salary_in_advance && frm.doc.docstatus === 1) {
				frm.dashboard.add_comment(__("The employee asked for the salary to be paid in advance."), "orange", true);
			}
			const can = frappe.user.has_role("HR Manager") || frappe.user.has_role("System Manager");
			if (can && frm.doc.docstatus === 1 && frm.doc.status === "Approved") {
				frm.add_custom_button(__("Pay Salary in Advance"), () => pay_in_advance(frm, rows));
			}
		});
	},
});

// the travel ticket that goes with this leave (proof of leave)
function show_tickets(frm) {
	frappe.call({ method: `${KSA_TICKET_LEAVE}.get_for_leave`, args: { leave_application: frm.doc.name } }).then((r) => {
		const data = r.message || {};
		const rows = data.requests || [];
		if (rows.length) {
			const text = rows
				.map((t) => `<a href="/app/ksa-ticket-request/${encodeURIComponent(t.name)}">${t.name}</a> · ${__(t.settlement)} · ${__(t.status)}${t.total_amount ? " · " + format_currency(t.total_amount, t.currency) : ""}`)
				.join("<br>");
			frm.dashboard.add_comment(`${__("Travel ticket")}:<br>${text}`, "blue", true);
		}
		if (data.entitlement && frappe.model.can_create("KSA Ticket Request")) {
			frm.add_custom_button(__("Request Ticket"), () => {
				frappe.new_doc("KSA Ticket Request", {
					employee: frm.doc.employee,
					leave_application: frm.doc.name,
					entitlement: data.entitlement,
					travel_date: frm.doc.from_date,
					return_date: frm.doc.to_date,
				});
			});
		}
	});
}

function leave_months(from, to) {
	const out = [];
	let d = frappe.datetime.str_to_obj(from);
	d = new Date(d.getFullYear(), d.getMonth(), 1);
	const end = frappe.datetime.str_to_obj(to);
	while (d <= end) {
		out.push(frappe.datetime.obj_to_str(d));
		d = new Date(d.getFullYear(), d.getMonth() + 1, 1);
	}
	return out;
}

function pay_in_advance(frm, existing) {
	const taken = new Set(existing.filter((a) => a.status !== "Cancelled" && a.status !== "Payroll Cancelled").map((a) => a.start_date));
	const months = leave_months(frm.doc.from_date, frm.doc.to_date).filter((m) => !taken.has(m));
	if (!months.length) {
		frappe.msgprint(__("Every month of this leave already has a salary advance."));
		return;
	}
	const d = new frappe.ui.Dialog({
		title: __("Pay Salary in Advance"),
		fields: [
			{
				fieldname: "month",
				fieldtype: "Select",
				label: __("Salary Month"),
				options: months.map((m) => ({ value: m, label: m.slice(0, 7) })),
				default: months[0],
				reqd: 1,
				description: __("The whole month's salary is paid through a Payroll Entry for this employee only. The company's regular payroll for that month will skip this employee."),
			},
		],
		primary_action_label: __("Create Payroll Entry"),
		primary_action(values) {
			d.hide();
			frappe.call({
				method: `${KSA_ADVANCE}.create_from_leave`,
				args: { leave_application: frm.doc.name, month: values.month },
				freeze: true,
			}).then((r) => {
				frappe.show_alert({ message: __("Payroll Entry {0} created. Continue there: Create Salary Slips, then Submit.", [r.message.payroll_entry]), indicator: "green" });
				frappe.set_route("Form", "Payroll Entry", r.message.payroll_entry);
			});
		},
	});
	d.show();
}
