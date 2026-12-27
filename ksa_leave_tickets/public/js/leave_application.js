// KSA Leave & Tickets: the pay of a sick leave, salary in advance and tickets of an approved leave
const KSA_ADVANCE = "ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_leave_salary_advance.ksa_leave_salary_advance";
const KSA_TICKET_LEAVE = "ksa_leave_tickets.tickets.leave";
const KSA_SICK_PAY = "ksa_leave_tickets.leaves.sick.explain";

// how the days of a sick leave will be paid, under their number and before the request is sent
const show_pay = frappe.utils.debounce((frm) => {
	const { employee, leave_type, from_date, to_date, half_day, half_day_date, status } = frm.doc;
	const asked = (frm.ksa_pay_asked = (frm.ksa_pay_asked || 0) + 1);
	const show = (text) => {
		if (asked !== frm.ksa_pay_asked) return;
		// a date stays on one line, and is read as in the fields above, also inside an Arabic sentence
		const parts = (text || "").split(/(\d+(?:[-/.]\d+){2})/);
		const html = parts.map((x, i) => (i % 2 ? `<span class="text-nowrap" dir="ltr">${x}</span>` : frappe.utils.escape_html(x)));
		frm.set_df_property("total_leave_days", "description", html.join(""));
	};
	if (!employee || !leave_type || !from_date || !to_date || ["Rejected", "Cancelled"].includes(status)) return show();
	const args = { employee, leave_type, from_date, to_date, half_day, half_day_date, name: frm.is_new() ? null : frm.doc.name };
	frappe.call({ method: KSA_SICK_PAY, args }).then((r) => show(r.message));
}, 300);
["employee", "leave_type", "from_date", "to_date", "half_day", "half_day_date"].forEach((field) =>
	frappe.ui.form.on("Leave Application", field, (frm) => show_pay(frm))
);
frappe.ui.form.on("Leave Application", "leave_type", (frm) => {
	// HRMS counts the days when a date changes, and not for whoever chooses the dates first
	if (frm.doc.leave_type) frm.trigger("calculate_total_days");
});

frappe.ui.form.on("Leave Application", {
	refresh(frm) {
		show_pay(frm);
		if (frm.is_new()) return;
		show_tickets(frm);
		frappe.call({ method: `${KSA_ADVANCE}.get_for_leave`, args: { leave_application: frm.doc.name } }).then((r) => {
			const rows = r.message || [];
			if (rows.length) {
				const text = rows
					.map((a) => `<a href="/app/ksa-leave-salary-advance/${encodeURIComponent(a.name)}">${a.name}</a> · ${a.start_date.slice(0, 7)} · ${__(a.advance_type || "Whole Month")} · ${__(a.status)}${a.amount && a.advance_type === "Leave Days Only" ? " · " + format_currency(a.amount, a.currency) : a.net_pay ? " · " + format_currency(a.net_pay, a.currency) : ""}`)
					.join("<br>");
				frm.dashboard.add_comment(`${__("Salary in advance")}:<br>${text}`, "blue", true);
			} else if (frm.doc.ksa_pay_salary_in_advance && frm.doc.docstatus === 1) {
				frm.dashboard.add_comment(__("The employee asked for the salary to be paid in advance."), "orange", true);
			}
			const can = frappe.user.has_role("HR Manager") || frappe.user.has_role("System Manager");
			if (can && frm.doc.docstatus === 1 && frm.doc.status === "Approved") {
				frm.add_custom_button(__("Pay Salary in Advance"), () => pay_in_advance(frm));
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

function pay_in_advance(frm) {
	frappe.call({ method: `${KSA_ADVANCE}.get_plan`, args: { leave_application: frm.doc.name } }).then((r) => {
		const plan = r.message || [];
		if (!plan.length) {
			frappe.msgprint(__("Every month of this leave already has a salary advance."));
			return;
		}
		const fields = [
			{
				fieldname: "help",
				fieldtype: "HTML",
				options: `<p class="text-muted small">${__(
					"Whole Month: the month's salary slip is made now, for this employee only, and the company payroll skips the employee that month. Leave Days Only: only the leave days of the month are added to the previous month's salary, then taken back from this month's salary."
				)}</p>`,
			},
		];
		plan.forEach((p, i) => {
			fields.push({
				fieldname: `m${i}`,
				fieldtype: "Select",
				label: __("Salary of {0}", [p.month.slice(0, 7)]),
				options: [
					{ value: "Whole Month", label: __("Whole Month") },
					{ value: "Leave Days Only", label: __("Leave Days Only") },
					{ value: "", label: __("Don't Pay Early") },
				],
				default: p.advance_type,
				description: __("Leave Days Only: {0} days = {1}, added to the salary of {2}", [
					p.days,
					format_currency(p.amount, p.currency),
					p.paid_with.slice(0, 7),
				]),
			});
		});
		const d = new frappe.ui.Dialog({
			title: __("Pay Salary in Advance"),
			fields,
			primary_action_label: __("Create"),
			primary_action(values) {
				const chosen = plan
					.map((p, i) => ({ month: p.month, advance_type: values[`m${i}`] || "" }))
					.filter((row) => row.advance_type);
				if (!chosen.length) {
					d.hide();
					return;
				}
				frappe
					.call({ method: `${KSA_ADVANCE}.create_for_leave`, args: { leave_application: frm.doc.name, plan: chosen }, freeze: true })
					.then((res) => {
						d.hide();
						const lines = (res.message || []).map((a) => {
							const month = a.month.slice(0, 7);
							if (!a.payroll_entry) {
								const amount = format_currency(a.amount, a.currency);
								return __("{0}: {1} added to the previous month's salary and taken back from this month.", [month, amount]);
							}
							const entry = frappe.utils.get_form_link("Payroll Entry", a.payroll_entry, true);
							return __("{0}: Payroll Entry {1}. Continue there: Create Salary Slips, then Submit.", [month, entry]);
						});
						frappe.msgprint({ title: __("Salary in Advance"), message: lines.join("<br>"), indicator: "green" });
						frm.reload_doc();
					});
			},
		});
		d.show();
	});
}
