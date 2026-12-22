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
					.map((a) => `<a href="/app/ksa-leave-salary-advance/${encodeURIComponent(a.name)}">${a.name}</a> · ${a.start_date.slice(0, 7)} · ${__(a.advance_type || "Whole Month")} · ${__(a.status)}${a.amount && a.advance_type === "Leave Days Only" ? " · " + format_currency(a.amount, a.currency) : a.net_pay ? " · " + format_currency(a.net_pay, a.currency) : ""}`)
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
	const previews = months.map((m) =>
		frappe
			.call({ method: `${KSA_ADVANCE}.preview_leave_days`, args: { leave_application: frm.doc.name, month: m } })
			.then((r) => r.message)
			.catch(() => null)
	);
	Promise.all(previews).then((info) => {
		const fields = [
			{
				fieldname: "help",
				fieldtype: "HTML",
				options: `<p class="text-muted small">${__(
					"Whole Month: the month's salary slip is made now, for this employee only, and the company payroll skips the employee that month. Leave Days Only: only the leave days of the month are added to the previous month's salary, then taken back from this month's salary."
				)}</p>`,
			},
		];
		months.forEach((m, i) => {
			const first = frappe.datetime.str_to_obj(m);
			const end = new Date(first.getFullYear(), first.getMonth() + 1, 0); // payday: last day of the month
			const away_on_payday = frappe.datetime.str_to_obj(frm.doc.to_date) >= end;
			const p = info[i];
			fields.push({
				fieldname: `m${i}`,
				fieldtype: "Select",
				label: __("Salary of {0}", [m.slice(0, 7)]),
				options: [
					{ value: "Whole Month", label: __("Whole Month") },
					{ value: "Leave Days Only", label: __("Leave Days Only") },
					{ value: "", label: __("Don't Pay Early") },
				],
				default: away_on_payday || i === 0 ? "Whole Month" : "Leave Days Only",
				description: p
					? __("Leave Days Only: {0} days = {1}, added to the salary of {2}", [p.days, format_currency(p.amount, p.currency), p.paid_with.slice(0, 7)])
					: "",
			});
		});
		const d = new frappe.ui.Dialog({
			title: __("Pay Salary in Advance"),
			fields,
			primary_action_label: __("Create"),
			primary_action(values) {
				const plan = months.map((m, i) => ({ month: m, advance_type: values[`m${i}`] || "" })).filter((r) => r.advance_type);
				if (!plan.length) {
					d.hide();
					return;
				}
				frappe
					.call({ method: `${KSA_ADVANCE}.create_for_leave`, args: { leave_application: frm.doc.name, plan }, freeze: true })
					.then((r) => {
						d.hide();
						const made = r.message || [];
						const lines = made.map((a) =>
							a.payroll_entry
								? __("{0}: Payroll Entry {1}. Continue there: Create Salary Slips, then Submit.", [a.month.slice(0, 7), a.payroll_entry])
								: __("{0}: {1} added to the previous month's salary and taken back from this month.", [a.month.slice(0, 7), format_currency(a.amount, a.currency)])
						);
						frappe.msgprint({ title: __("Salary in Advance"), message: lines.join("<br>"), indicator: "green" });
						frm.reload_doc();
					});
			},
		});
		d.show();
	});
}
