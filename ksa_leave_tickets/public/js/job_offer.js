// The job offer of HRMS, for a Saudi company: the salary as the contract shows it, and over the printed offer
// what it still needs and the steps until the candidate becomes an employee.
(() => {
	const OFFER = "Job Offer";
	const API = "ksa_leave_tickets.offers.api";
	const AMOUNTS = "ksa_salary_amounts";
	const CONTRACT = "KSA Employment Contract";
	const WATCHED = [
		"offer_date", "offer_valid_till", "date_of_joining", "designation", "department", "reports_to", "ksa_nationality", "ksa_gosi_new_system",
		"ksa_id_number", "ksa_other_name", "ksa_work_city", "holiday_list", "working_hours", "probation_period_days", "ksa_contract_type",
		"ksa_contract_months", "salary_structure", "base", "variable", "ksa_leave_category", "ksa_tickets_for", "ksa_ticket_policy",
		"ksa_ticket_destination", "status",
	];
	const hrms16 = (frm) => Boolean(frm.fields_dict.offer_letter_print_format);

	const show = frappe.utils.debounce((frm) => {
		if (!frm.fields_dict.ksa_print_html) return; // the fields were taken off the form
		const asked = (frm.ksa_asked = (frm.ksa_asked || 0) + 1);
		if (!frm.doc.company || frm.doc.docstatus === 2) return draw(frm, {});
		frappe.call({ method: `${API}.screen`, args: { doc: frm.doc }, type: "POST", quiet: true }).then((r) => {
			if (asked === frm.ksa_asked) draw(frm, r.message || {}); // or a newer one is on its way
		});
	}, 400);

	function draw(frm, { amounts, salary, print, employee, contract }) {
		if (amounts) ksa.salary.show_amounts(frm, AMOUNTS, amounts);
		// HRMS 16 has its own fields for the basic and the variable, so the table may have nothing to ask for
		frm.toggle_display(AMOUNTS, Boolean((frm.doc[AMOUNTS] || []).length));
		ksa.salary.show(frm.get_field("ksa_salary_html").$wrapper, salary, frm.doc.salary_structure, { frm, reload: () => show(frm) });
		ksa.paper.show(frm, "ksa_print_html", {
			state: print,
			own: __("This offer"),
			ready: __("Nothing is missing on the printed offer."),
			steps: steps(frm, employee, contract),
			fill: (values) => frappe.xcall(`${API}.fill_in`, { doc: frm.doc, values }),
			reload: () => show(frm),
			guide: "job-offer",
			email: !hrms16(frm) && {
				label: __("Email It to the Candidate"),
				recipient: frm.doc.applicant_email,
				subject: __("Job offer {0}", [frm.doc.name]),
				message: __("Please find your job offer attached. If you accept it, sign it and send it back to us."),
			},
		});
		const wrapper = frm.get_field("ksa_print_html").$wrapper;
		if (employee && !contract && frappe.model.can_create(CONTRACT)) {
			$(`<button type="button" class="btn btn-primary btn-sm">${__("Make the Contract")}</button>`)
				.prependTo(wrapper.find(".ksa-paper-buttons"))
				.on("click", () => frappe.new_doc(CONTRACT, { employee }));
		}
	}

	function steps(frm, employee, contract) {
		const { doc } = frm;
		const link = (doctype, name) => `<a href="${frappe.utils.get_form_link(doctype, name)}">${frappe.utils.escape_html(name)}</a>`;
		if (doc.docstatus === 0) return [__("This is a draft, so the paper says it is for review. Submit the offer, then print it or email it.")];
		if (contract) return [__("The employee {0} was made from this offer, and the contract is {1}.", [link("Employee", employee), link(CONTRACT, contract)])];
		if (employee) return [__("The employee {0} was made from this offer. The contract starts with the terms of the offer.", [link("Employee", employee)])];
		if (doc.status === "Rejected") return [];
		// the button and the status are named as HRMS names them
		const hire = __("Press {0}. The contract of the employee then starts with the terms of this offer.", [`<b>${__("Create Employee")}</b>`]);
		if (doc.status === "Accepted") return [hire];
		return [
			`1. ${__("Print the offer or email it to the candidate.")}`,
			`2. ${__("When the signed copy comes back, attach it here and change the status to {0}.", [`<b>${__("Accepted")}</b>`])}`,
			`3. ${hire}`,
		];
	}

	// a new offer: what is still empty, or came from the company that was there before. ``take_list``: HRMS 16
	// puts the newest holiday list of the system, whatever company it is of, so the list of the company goes over it
	function start(frm, take_list) {
		const { company } = frm.doc;
		if (!frm.is_new() || frm.doc.amended_from || !company) return;
		frappe.xcall(`${API}.starting_values`, { company }).then((values) => {
			if (frm.doc.company !== company) return;
			const before = frm.ksa_started || {};
			Object.entries(values).forEach(([field, value]) => {
				const now = frm.doc[field];
				const free = !now || now === before[field] || (field === "holiday_list" && take_list && value);
				if (free && (now || "") !== (value || "") && frm.fields_dict[field]) frm.set_value(field, value || "");
			});
			frm.ksa_started = values;
		});
	}

	frappe.ui.form.on(OFFER, {
		setup(frm) {
			if (!frm.fields_dict[AMOUNTS]) return;
			ksa.salary.setup(frm, AMOUNTS);
			frm.set_query("salary_structure", () => ({ filters: { company: frm.doc.company || "", docstatus: 1, is_active: "Yes" } }));
			frm.set_query("department", () => ({ filters: { company: frm.doc.company || "", is_group: 0 } }));
			frm.set_query("reports_to", () => ({ filters: { company: frm.doc.company || "", status: "Active" } }));
			frm.set_query("ksa_ticket_policy", () => ({ filters: { disabled: 0, company: ["in", ["", frm.doc.company || ""]] } }));
			if (!frappe.model.can_read("Holiday List") && !frappe.model.can_select("Holiday List")) {
				// ERPNext 15 opens the holiday lists to HR Managers only, and an HR User makes the offers
				const lists = "ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_employment_contract.ksa_employment_contract.holiday_lists";
				frm.set_query("holiday_list", () => ({ query: lists }));
				frm.set_df_property("holiday_list", "ignore_link_validation", 1);
				frm.set_df_property("holiday_list", "only_select", 1);
			}
		},
		onload: (frm) => start(frm, !frm.doc.holiday_list),
		refresh: show,
		company(frm) {
			start(frm, true);
			show(frm);
		},
	});
	WATCHED.forEach((field) => frappe.ui.form.on(OFFER, field, show));

	frappe.ui.form.on("KSA Contract Salary Amount", {
		amount(frm, cdt, cdn) {
			if (frm.doctype !== OFFER) return;
			// the basic and the variable are typed in the table and kept in their own fields
			const { amount_field, amount } = locals[cdt][cdn];
			if (["base", "variable"].includes(amount_field)) frm.set_value(amount_field, amount);
			// HRMS 16 works out its own table again when one of its fields changes
			else if (hrms16(frm)) frm.trigger("variable");
			show(frm);
		},
	});
})();
