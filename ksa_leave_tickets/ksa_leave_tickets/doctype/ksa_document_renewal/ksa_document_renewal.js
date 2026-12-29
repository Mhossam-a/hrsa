const ABOUT = "ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_document_renewal.ksa_document_renewal.about";
const FAMILY_DOCUMENTS = ["Iqama", "Passport"];

frappe.ui.form.on("KSA Document Renewal", {
	refresh: load,
	employee: load,
	document(frm) {
		if (!FAMILY_DOCUMENTS.includes(frm.doc.document)) frm.set_value("dependent", "");
		load(frm);
	},
	dependent: load,
	old_expiry: suggest,
});

function load(frm) {
	if (!frm.doc.employee || !frm.doc.document || frm.doc.docstatus) return;
	const args = { employee: frm.doc.employee, document: frm.doc.document, dependent: frm.doc.dependent };
	frappe.call({ method: ABOUT, args }).then((r) => {
		if (frm.doc.docstatus) return;
		frm.set_df_property("dependent", "options", r.message.family);
		if (frm.fields_dict.dependent.set_data) frm.fields_dict.dependent.set_data(r.message.family);
		if ((frm.doc.old_expiry || null) !== (r.message.old_expiry || null)) frm.set_value("old_expiry", r.message.old_expiry);
	});
}

// an Iqama is normally renewed for a year from its old date; one that ended long ago, for more
function suggest(frm) {
	if (frm.doc.docstatus || !frm.is_new() || !frm.doc.old_expiry || frm.doc.document === "Passport") return;
	let years = 1;
	const after = () => frappe.datetime.add_months(frm.doc.old_expiry, 12 * years);
	while (after() <= frappe.datetime.get_today()) years++;
	frm.set_value("new_expiry", after());
}
