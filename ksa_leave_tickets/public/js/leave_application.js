// KSA Leave & Tickets: the pay of a sick leave, salary in advance and tickets of an approved leave
const KSA_ADVANCE = "ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_leave_salary_advance.ksa_leave_salary_advance";
const KSA_TICKETS = "ksa_leave_tickets.tickets.ledger.for_leave";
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

// the tickets of the employee during this leave, and the request that goes with it
const show_tickets = frappe.utils.debounce((frm) => {
	const { employee, leave_type, from_date, to_date, total_leave_days } = frm.doc;
	const asked = (frm.ksa_tickets_asked = (frm.ksa_tickets_asked || 0) + 1);
	const show = (data) => {
		if (asked !== frm.ksa_tickets_asked) return;
		frm.toggle_display("ksa_tickets_section", !!data);
		frm.get_field("ksa_tickets")?.$wrapper.html(data ? tickets_html(frm, data) : "");
		frm.remove_custom_button(__("Request Ticket"));
		if (!data?.entitlement || !frappe.model.can_create("KSA Ticket Request")) return;
		frm.add_custom_button(__("Request Ticket"), () =>
			frappe.new_doc("KSA Ticket Request", {
				employee: frm.doc.employee,
				leave_application: frm.doc.name,
				entitlement: data.entitlement,
				travel_date: frm.doc.from_date,
				return_date: frm.doc.to_date,
			})
		);
	};
	if (!employee || !leave_type) return show();
	const args = { employee, leave_type, from_date, to_date, days: total_leave_days, name: frm.is_new() ? null : frm.doc.name };
	frappe.call({ method: KSA_TICKETS, args }).then((r) => show(r.message));
}, 300);
["employee", "leave_type", "from_date", "to_date", "total_leave_days"].forEach((field) =>
	frappe.ui.form.on("Leave Application", field, (frm) => show_tickets(frm))
);

function tickets_html(frm, { rows, requests, available, next_due, why }) {
	const esc = frappe.utils.escape_html;
	const day = (value) => `<span class="text-nowrap" dir="ltr">${frappe.datetime.str_to_user(value)}</span>`;
	const link = (doctype, name) => frappe.utils.get_form_link(doctype, name, true);
	const about = [];
	if (!available && next_due) about.push(__("The next tickets fall due on {0}, and can be requested from that day.", [day(next_due)]));
	if (why) about.push(`<span class="text-warning">${esc(why)}</span>`);
	requests.forEach((r) => {
		const parts = [`<b>${link("KSA Ticket Request", r.name)}</b>`, __("Tickets: {0}", [r.tickets]), __(r.settlement), __(r.status)];
		if (r.total_amount) parts.push(format_currency(r.total_amount, r.currency));
		about.push(`${__("Request of this leave")}: ${parts.join(" · ")}`);
	});
	if (["HR User", "HR Manager", "System Manager"].some((role) => frappe.user.has_role(role))) {
		const filters = new URLSearchParams({ employee: frm.doc.employee, company: frm.doc.company || "" });
		about.push(`<a class="btn btn-xs btn-default" href="/app/query-report/${encodeURIComponent("KSA Ticket Ledger")}?${filters}">${__("Ticket Ledger")}</a>`);
	}
	const lost = rows.some((r) => r.lost);
	const heads = [__("Tickets Due On"), __("Tickets For"), __("Tickets Due"), __("Used"), ...(lost ? [__("Expired or Lost")] : []), __("Requested"), __("Available to Request"), __("Valid Until")];
	const table = `<div style="overflow-x:auto"><table class="table table-bordered small" style="min-width:620px"><thead><tr>${heads.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows
		.map((r) => {
			const cells = [`<a href="${frappe.utils.get_form_link("KSA Ticket Entitlement", r.entitlement)}">${day(r.due_date)}</a>`, esc(r.travellers), r.due, r.used];
			if (lost) cells.push(r.lost);
			cells.push(r.waiting, `<b style="color:var(--${r.available ? "green" : "gray"}-600)">${r.available}</b>`, day(r.expiry_date));
			return `<tr>${cells.map((c) => `<td>${c}</td>`).join("")}</tr>`;
		})
		.join("")}</tbody></table></div>`;
	// the number to look at first: the tickets that go with this leave, or those the employee can still ask for
	const going = requests.filter((r) => !["Rejected", "Cancelled"].includes(r.status)).reduce((sum, r) => sum + r.tickets, 0);
	const first = going ? __("Tickets of this leave: {0}", [`<b>${going}</b>`]) : __("Tickets this employee can ask for now: {0}", [`<b>${available}</b>`]);
	return `<p style="font-size:var(--text-lg)">${first}</p>
		${rows.length ? table : ""}<div class="small">${about.map((x) => `<div class="mb-1">${x}</div>`).join("")}</div>`;
}

frappe.ui.form.on("Leave Application", "leave_type", (frm) => {
	// HRMS counts the days when a date changes, and not for whoever chooses the dates first
	if (frm.doc.leave_type) frm.trigger("calculate_total_days");
});

frappe.ui.form.on("Leave Application", {
	refresh(frm) {
		show_pay(frm);
		show_tickets(frm);
		if (frm.is_new()) return;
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

function pay_in_advance(frm) {
	frappe.call({ method: `${KSA_ADVANCE}.get_plan`, args: { leave_application: frm.doc.name } }).then((r) => {
		const plan = r.message || [];
		if (!plan.length) {
			frappe.msgprint(__("Every month of this leave already has a salary advance."));
			return;
		}
		// nothing can be paid, like a salary that was never entered: only the reason and where to correct it
		if (plan.every((p) => p.stops["Whole Month"] && p.stops["Leave Days Only"])) {
			const reasons = [...new Set(plan.flatMap((p) => [p.stops["Whole Month"], p.stops["Leave Days Only"]]))];
			frappe.msgprint({ title: __("Pay Salary in Advance"), message: reasons.join("<br><br>"), indicator: "orange" });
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
			const days = __("Leave Days Only: {0} days = {1}, added to the salary of {2}", [
				p.days,
				format_currency(p.amount, p.currency),
				p.paid_with.slice(0, 7),
			]);
			const stop = (kind) => p.stops[kind] && `<div class="mt-1" style="color:var(--orange-600)"><b>${__(kind)}</b> · ${__("Not possible now")}: ${p.stops[kind]}</div>`;
			fields.push({
				fieldname: `m${i}`,
				fieldtype: "Select",
				label: __("Salary of {0}", [p.month.slice(0, 7)]),
				options: [
					{ value: "Whole Month", label: __("Whole Month") },
					{ value: "Leave Days Only", label: __("Leave Days Only") },
					{ value: "", label: __("Don't Pay Early") },
				].filter((o) => !p.stops[o.value]),
				default: p.advance_type,
				description: [stop("Whole Month"), stop("Leave Days Only") || days].filter(Boolean).join(""),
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
