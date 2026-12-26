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

// Iqama, work permit, medical insurance, passport: the days left on each, and a button to renew it
frappe.ui.form.on("Employee", {
	refresh: show_documents,
	ksa_nationality_group: show_documents,
});

function show_documents(frm) {
	const field = frm.get_field("ksa_documents_html");
	if (!field || frm.is_new()) return;
	const wrapper = field.$wrapper;
	frappe.call({ method: "ksa_leave_tickets.residency.documents.for_employee", args: { employee: frm.doc.name } }).then((r) => {
		const rows = r.message || [];
		if (!rows.length) {
			wrapper.html(`<p class="text-muted small">${__("Enter the expiry dates above, and the app warns HR before each one ends.")}</p>`);
			return;
		}
		const esc = frappe.utils.escape_html;
		const color = { Expired: "red", "Expires Soon": "orange", Valid: "green", "No Date": "gray" };
		const can_renew = frappe.model.can_create("KSA Document Renewal");
		wrapper.html(`<table class="table table-bordered" style="margin-bottom:12px"><thead><tr>
				<th>${__("Document")}</th><th>${__("Number")}</th><th>${__("Expiry Date")}</th><th>${__("Days Left")}</th><th>${__("Status")}</th>${can_renew ? '<th style="width:1%"></th>' : ""}
			</tr></thead><tbody>${rows
				.map(
					(x, i) => `<tr><td>${esc(x.label)}${x.dependent ? ` <span class="text-muted">(${esc(x.dependent)})</span>` : ""}</td>
						<td>${esc(x.number || "")}</td><td>${x.expiry ? esc(frappe.datetime.str_to_user(x.expiry)) : ""}</td><td>${x.days_left == null ? "" : x.days_left}</td>
						<td><span class="indicator-pill ${color[x.state]}" style="white-space:nowrap">${esc(x.state_label)}</span></td>
						${can_renew ? `<td><button class="btn btn-default btn-xs" data-renew="${i}">${__("Renew")}</button></td>` : ""}</tr>`
				)
				.join("")}</tbody></table>`);
		wrapper.find("[data-renew]").on("click", (e) => {
			const { document, dependent } = rows[Number(e.currentTarget.dataset.renew)];
			frappe.new_doc("KSA Document Renewal", { employee: frm.doc.name, document, dependent: dependent || "" });
		});
	});
}
