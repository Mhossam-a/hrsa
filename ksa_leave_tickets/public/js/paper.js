// What the screens of the printed contract and the printed job offer share: what the paper still needs, the
// window that fills it, printing, sending, and the saved terms.
frappe.provide("ksa.paper");

(() => {
	const COMPANY = "KSA Company Details";
	const esc = (text) => frappe.utils.escape_html(String(text == null ? "" : text));
	const comma = () => (frappe.utils.is_rtl() ? "، " : ", ");
	const box = (color, title, lines) => `
		<div style="border-inline-start:3px solid var(--${color}-500);padding:8px 12px;margin-bottom:10px;background:var(--subtle-fg)">
			<div style="font-weight:600">${title}</div>
			${lines.map((line) => `<div style="margin-top:4px">${line}</div>`).join("")}
		</div>`;

	// ``state`` comes from the server; ``own`` is what the form itself is called, and its fields are filled on it;
	// ``file`` is the signed copy
	ksa.paper.show = (frm, field, { state, own, person, ready, steps, fill, reload, email, guide, file }) => {
		const wrapper = frm.get_field(field).$wrapper.empty();
		if (!state) return;
		// whose fields they are
		const names = {
			Employee: `${__("Employee")} ${person}`,
			Designation: `${__("Designation")} ${state.designation || ""}`,
			"KSA Ticket Destination": `${__("Ticket Destination")} ${state.destination || ""}`,
			[COMPANY]: `${__("Company")} ${frm.doc.company}`,
			[frm.doctype]: own,
		};
		const groups = [...new Set(state.missing.map((x) => x.group))];
		const lines = groups.map((group) => {
			const labels = state.missing
				.filter((x) => x.group === group)
				.map((x) => (group === frm.doctype ? `<a class="ksa-go" data-field="${esc(x.field)}">${esc(x.label)}</a>` : esc(x.label)));
			const who =
				group === frm.doctype || state.can_fill[group]
					? ""
					: ` <span class="text-muted">(${group === COMPANY ? __("an HR Manager fills these") : __("you have no permission to change it")})</span>`;
			return `<b>${esc(names[group])}:</b> ${labels.join(comma())}${who}`;
		});
		const here = [...state.missing, ...state.wishes].filter((x) => x.group !== frm.doctype && state.can_fill[x.group]);
		wrapper.html(
			(state.missing.length
				? box("orange", __("Still empty on the paper: {0}", [state.missing.length]), [
						...lines,
						`<span class="text-muted small">${__("They are printed as dots until somebody fills them.")}</span>`,
					])
				: box("green", ready, [])) +
				(state.notes.length ? box("orange", __("Please note"), state.notes.map(esc)) : "") +
				`<div class="ksa-paper-buttons" style="display:flex;flex-wrap:wrap;gap:8px;margin-bottom:8px"></div>
				<div class="text-muted small" style="margin-bottom:6px">${steps.map((x) => `<div>${x}</div>`).join("")}
					<a class="ksa-guide">${__("Settings Guide")}</a></div>`
		);
		wrapper.find(".ksa-guide").on("click", () => frappe.set_route("ksa-settings-guide", guide));
		wrapper.find(".ksa-go").on("click", (e) => frm.scroll_to_field(e.currentTarget.dataset.field));

		const buttons = wrapper.find(".ksa-paper-buttons");
		const button = (label, action, kind = "default") =>
			$(`<button type="button" class="btn btn-${kind} btn-sm">${label}</button>`).appendTo(buttons).on("click", action);
		if (here.length) {
			button(__("Fill In"), () => ksa.paper.fill_in(here, names, fill).then(reload), state.missing.length ? "primary" : "default");
		}
		if (frm.is_new()) return;
		if (file && /^(\/|https?:)/i.test(file)) {
			button(__("Open the Signed Copy"), () => window.open(frappe.utils.get_file_link(file)), "primary");
		}
		const saved = (action) => () => (frm.is_dirty() ? frappe.msgprint(__("Save your changes first.")) : action());
		if (frappe.model.can_print(frm.doctype, frm)) button(__("Print"), saved(() => frm.print_doc()));
		if (email && frappe.model.can_email(frm.doctype, frm)) button(email.label, saved(() => ksa.paper.send(frm, email)));
	};

	// each value goes to its own place: the employee, or the company in KSA HR Settings
	ksa.paper.fill_in = (fields, names, save) =>
		new Promise((done) => {
			const shown = [];
			[...new Set(fields.map((x) => x.group))].forEach((group) => {
				const mine = fields.filter((x) => x.group === group);
				shown.push({ fieldtype: "Section Break", label: names[group] });
				mine.forEach((x, n) => {
					if (mine.length > 1 && n === Math.ceil(mine.length / 2)) shown.push({ fieldtype: "Column Break" });
					const { field, label, fieldtype, options, description } = x;
					shown.push({ fieldname: `${frappe.scrub(group)}__${field}`, label, fieldtype, options, description });
				});
			});
			const d = new frappe.ui.Dialog({
				title: __("Fill In"),
				size: "large",
				fields: shown,
				primary_action_label: __("Save"),
				primary_action(values) {
					const out = {};
					fields.forEach((x) => {
						const value = values[`${frappe.scrub(x.group)}__${x.field}`];
						if (value) (out[x.group] = out[x.group] || {})[x.field] = value;
					});
					if (!Object.keys(out).length) return d.hide();
					save(out).then(() => {
						d.hide();
						frappe.show_alert({ message: __("Saved"), indicator: "green" });
						done(out);
					});
				},
			});
			d.show();
		});

	ksa.paper.send = (frm, { recipient, subject, message }) =>
		new frappe.views.CommunicationComposer({
			doc: frm.doc,
			frm,
			subject,
			recipients: recipient || "",
			attach_document_print: true,
			message: `<p>${message}</p>`,
		});

	// ``rows`` are terms with their two titles and texts; the chosen ones go to ``add``
	ksa.paper.choose_terms = (rows, { help, add }) => {
		const arabic = frappe.utils.is_rtl();
		const named = (x) => (arabic ? x.title || x.title_en : x.title_en || x.title) || __("Term");
		const d = new frappe.ui.Dialog({
			title: __("Additional Terms"),
			size: "large",
			fields: [{ fieldname: "html", fieldtype: "HTML" }],
			primary_action_label: __("Add"),
			primary_action() {
				const chosen = rows.filter((x, n) => d.$wrapper.find(`input[data-n="${n}"]`).prop("checked"));
				d.hide();
				if (chosen.length) add(chosen);
			},
		});
		d.fields_dict.html.$wrapper.html(
			`${help ? `<p>${help}</p>` : ""}${rows
				.map(
					(x, n) => `<label style="display:flex;gap:10px;align-items:flex-start;padding:10px 0;border-top:1px solid var(--border-color);font-weight:400;cursor:pointer">
						<input type="checkbox" data-n="${n}" ${x.for_new ? "checked" : ""} style="margin-top:4px;flex:none">
						<span><b>${esc(named(x))}</b><br><span class="text-muted">${esc(arabic ? x.text || x.text_en : x.text_en || x.text).replace(/\n/g, "<br>")}</span></span></label>`
				)
				.join("")}`
		);
		d.show();
	};
})();
