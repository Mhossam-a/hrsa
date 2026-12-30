// The employee's contract: opens the last one (or its draft), or starts one.
frappe.ui.form.on("Employee", {
	refresh(frm) {
		if (frm.is_new() || !frappe.model.can_create("KSA Employment Contract")) return;
		frm.add_custom_button(__("Contract"), () => {
			frappe
				.call({
					method: "ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_employment_contract.ksa_employment_contract.open_for",
					args: { employee: frm.doc.name },
				})
				.then((r) => {
					if (r.message) frappe.set_route("Form", "KSA Employment Contract", r.message);
					else frappe.new_doc("KSA Employment Contract", { employee: frm.doc.name });
				});
		});
	},
});

// The employee's own page (leave, tickets, contract, requests), as HR sees it
frappe.ui.form.on("Employee", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.status !== "Active" || !frappe.user.has_role(["HR Manager", "HR User", "System Manager"])) return;
		frm.add_custom_button(__("Employee Page"), () => {
			frappe.ksa_my_page_of = frm.doc.name;
			frappe.set_route("my-page");
		});
		if (!frm.doc.ksa_ticket_policy) return;
		frm.add_custom_button(__("Ticket Ledger"), () => {
			frappe.route_options = { employee: frm.doc.name, company: frm.doc.company };
			frappe.set_route("query-report", "KSA Ticket Ledger");
		});
	},
});

// End-of-service leave settlement (Labor Law Article 111): shown once a relieving date is set.
frappe.ui.form.on("Employee", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.relieving_date) return;
		if (!frappe.user.has_role(["HR Manager", "System Manager"])) return;
		frm.add_custom_button(__("Leave Settlement"), () => {
			frappe.db
				.get_value("KSA Leave Settlement", { employee: frm.doc.name, docstatus: ["<", 2] }, "name")
				.then((r) => {
					const name = r.message && r.message.name;
					if (name) {
						frappe.set_route("Form", "KSA Leave Settlement", name);
					} else {
						frappe.new_doc("KSA Leave Settlement", { employee: frm.doc.name });
					}
				});
		});
		// the final return ticket (Labor Law Article 40)
		frm.add_custom_button(__("Return Ticket Decision"), () => {
			frappe.db
				.get_value("KSA Return Ticket Decision", { employee: frm.doc.name, docstatus: ["<", 2] }, "name")
				.then((r) => {
					const name = r.message && r.message.name;
					if (name) frappe.set_route("Form", "KSA Return Ticket Decision", name);
					else frappe.new_doc("KSA Return Ticket Decision", { employee: frm.doc.name });
				});
		});
	},
});

// Iqama, work permit, medical insurance, passport: the days left on each, what to renew now, and a way
// to the fields that are still empty (the passport ones are ERPNext's own, in another tab)
frappe.ui.form.on("Employee", {
	refresh(frm) {
		show_documents(frm);
		const { employee, field } = frappe.ksa_go_to || {}; // from a ticket request: where a missing date goes
		frappe.ksa_go_to = null;
		if (employee === frm.doc.name) setTimeout(() => frm.scroll_to_field(field), 500);
	},
	ksa_nationality_group: show_documents,
});

function show_documents(frm) {
	const field = frm.get_field("ksa_documents_html");
	if (!field || frm.is_new()) return;
	const wrapper = field.$wrapper;
	frappe.call({ method: "ksa_leave_tickets.residency.documents.for_employee", args: { employee: frm.doc.name } }).then((r) => {
		const rows = r.message || [];
		const esc = frappe.utils.escape_html;
		const comma = frappe.utils.is_rtl() ? "، " : ", ";
		const color = (x) => (x.urgent ? "red" : { "Expires Soon": "orange", Valid: "green" }[x.state] || "gray");
		const can_renew = frappe.model.can_create("KSA Document Renewal");
		const button = (data, text) => `<button class="btn btn-default btn-xs" style="white-space:nowrap" ${data}>${text}</button>`;
		// an employee can open their own record, and only read it
		const go = (to, text) => (to && frm.perm[0]?.write ? button(`data-go="${esc(to)}"`, text) : "");
		const left = (x) =>
			x.days_left < 0 ? __("Expired {0} days ago", [-x.days_left]) : x.days_left === 0 ? __("Ends today") : __("{0} days left", [x.days_left]);
		const name = (x) => esc(x.label) + (x.dependent ? ` (${esc(x.dependent)})` : "");
		const line = (tone, title, text) =>
			`<div class="small" style="margin-bottom:8px;padding:8px 12px;border-inline-start:3px solid var(--${tone}-500);background:var(--subtle-fg)"><b>${title}</b> ${text}</div>`;

		const urgent = rows.filter((x) => x.urgent).map((x) => `${name(x)}: ${left(x)}`);
		const empty = rows.filter((x) => x.state === "No Date").map(name);
		const says = [];
		if (!frm.doc.ksa_nationality_group) says.push(line("orange", __("Choose the nationality group."), __("It decides which documents this employee needs.")));
		if (urgent.length) says.push(line("red", __("Renew now:"), urgent.join(comma)));
		if (empty.length) says.push(line("gray", __("No date yet:"), `${empty.join(comma)}. ${__("Nobody is alerted about them until a date is entered.")}`));

		const head = [__("Document"), __("Number"), __("Expiry Date"), __("Days Left"), __("Status")].map((x) => `<th>${x}</th>`).join("");
		const body = rows.map((x, i) => {
			const number = esc(x.number || "") || go(x.number_field, __("Enter the Number")) || "—";
			const action = !x.expiry ? go(x.field, __("Enter the Date")) : can_renew ? button(`data-renew="${i}"`, __("Renew")) : "";
			return `<tr><td>${name(x)}</td><td>${number}</td><td style="white-space:nowrap">${x.expiry ? esc(frappe.datetime.str_to_user(x.expiry)) : "—"}</td>
				<td>${x.days_left == null ? "—" : x.days_left}</td><td><span class="indicator-pill ${color(x)}" style="white-space:nowrap">${esc(x.state_label)}</span></td><td>${action}</td></tr>`;
		});
		const table = `<div style="overflow-x:auto"><table class="table table-bordered" style="margin-bottom:12px;min-width:560px"><thead><tr>${head}<th style="width:1%"></th></tr></thead><tbody>${body.join("")}</tbody></table></div>`;
		wrapper.html(says.join("") + (rows.length ? table : `<p class="text-muted small">${__("Enter the expiry dates above, and the app warns HR before each one ends.")}</p>`));

		wrapper.find("[data-go]").on("click", (e) => frm.scroll_to_field(e.currentTarget.dataset.go));
		wrapper.find("[data-renew]").on("click", (e) => {
			const { document, dependent } = rows[Number(e.currentTarget.dataset.renew)];
			frappe.new_doc("KSA Document Renewal", { employee: frm.doc.name, document, dependent: dependent || "" });
		});
	});
}
