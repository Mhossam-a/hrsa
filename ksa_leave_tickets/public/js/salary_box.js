// The salary on the screens of the contract and of the job offer: the table of its amounts, which follows the
// salary structure, and the earnings and deductions of a full month, with what is typed and never paid, and
// the window that corrects it.
frappe.provide("ksa.salary");

(() => {
	const esc = (text) => frappe.utils.escape_html(String(text == null ? "" : text));
	const comma = () => (frappe.utils.is_rtl() ? "، " : ", ");
	const CORRECT = "ksa_leave_tickets.contracts.pay_through";

	// ``first``: what comes before the lines, which are then folded
	ksa.salary.box = (color, title, lines, list = "ul", first = "") => {
		const all = `<${list} style="margin:0;padding-inline-start:18px">${lines.map((l) => `<li>${frappe.dom.remove_script_and_style(l)}</li>`).join("")}</${list}>`;
		return `<div style="border-inline-start:3px solid var(--${color}-500);padding:8px 12px;margin-bottom:10px;background:var(--subtle-fg)">
			<div style="font-weight:600;margin-bottom:4px">${title}</div>
			${first ? `${first}<details style="margin-top:8px"><summary class="text-muted small" style="cursor:pointer">${__("Or by hand, step by step")}</summary><div style="margin-top:6px">${all}</div></details>` : all}
		</div>`;
	};

	// The names in a submitted document stay as they were saved: a changed one is refused with whatever is saved
	// after it, such as the signed copy. So what they are called today, on this desk, is only shown.
	const called = {};
	const name_of = (row, column) => ((row && called[row.name]) || {})[column] ?? ((row && row[column]) || "");

	// only the amounts are typed: the rows come from the structure
	ksa.salary.setup = (frm, field) => {
		frm.set_df_property(field, "cannot_add_rows", 1);
		frm.set_df_property(field, "cannot_delete_rows", 1);
		const columns = frappe.meta.docfield_map["KSA Contract Salary Amount"];
		columns.amount_name.formatter = (value, df, options, row) => esc(name_of(row, "amount_name") || value);
		columns.paid_as.formatter = (value, df, options, row) => {
			const names = row ? name_of(row, "paid_as") : value;
			return names === "Not Paid" ? `<b style="color:var(--red-600)">${__("Not Paid")}</b>` : esc(names);
		};
	};

	// the rows change with the structure; what is typed stays, and so does the cell somebody is in
	ksa.salary.show_amounts = (frm, field, rows) => {
		if (!rows) return;
		const fields = (list) => (list || []).map((row) => row.amount_field).join();
		if (frm.doc.docstatus === 0 && fields(rows) !== fields(frm.doc[field])) {
			frm.clear_table(field);
			rows.forEach((row) => frm.add_child(field, row));
			frm.refresh_field(field);
			return;
		}
		const { grid } = frm.get_field(field);
		(frm.doc[field] || []).forEach((mine) => {
			const row = rows.find((x) => x.amount_field === mine.amount_field);
			// the name too: it was saved in the language of whoever made the document
			for (const column of ["amount_name", "paid_as"]) {
				if (!row || name_of(mine, column) === row[column]) continue;
				if (frm.doc.docstatus === 0) mine[column] = row[column];
				else called[mine.name] = { ...called[mine.name], [column]: row[column] };
				const shown = grid.grid_rows_by_docname[mine.name];
				if (shown) shown.refresh_field(column);
			}
		});
	};

	// money that is typed and never reaches the salary slip, with what to correct
	function missing_from(salary, structure, can_correct) {
		const link = (doctype, x) => `<a href="${frappe.utils.get_form_link(doctype, x.name)}">${esc(x.label)}</a>`;
		const hrms = (text, ...rest) => __(text, ...rest); // named as on the HRMS screen, so not translated again here
		return (salary.not_paid || [])
			.map((x) => {
				const code = `<code>${esc(x.field)}</code>`;
				const [tick, formula] = [hrms("Amount based on formula"), hrms("Formula")].map((text) => `<b>${esc(text)}</b>`);
				const sync = `<b>${hrms("Update Salary Structures")} › ${hrms("Sync {0}", [hrms("Formula")])}</b>`;
				let before = "";
				let steps = x.conditions.map((c) =>
					__("{0} is paid only to whoever meets its condition: {1}", [link("Salary Component", c), `<code>${esc(c.condition)}</code>`])
				);
				if (x.waiting.length) {
					steps = [
						__("Open the component that should pay it ({0}): its amount is fixed, so what is typed here does not reach it.", [x.waiting.map((c) => link("Salary Component", c)).join(comma())]),
						__("Tick {0}, write {1} in {2}, and save.", [tick, code, formula]),
						__("Press {0}. It changes every salary structure it lists, so check the list first.", [sync]),
						__("Come back here: the amount shows in the earnings."),
					];
					if (can_correct) before = correct_buttons(x);
				} else if (!steps.length) {
					const open = link("Salary Structure", { name: structure, label: structure });
					steps = [__("No component of {0} reads it. Write {1} in the formula of the one that should pay it.", [open, code])];
				}
				const title = __("{0} {1} is not in this salary", [esc(x.label), esc(x.amount)]);
				return ksa.salary.box("red", title, steps, x.waiting.length ? "ol" : "ul", before);
			})
			.join("");
	}

	// one click instead of the steps
	const correct_buttons = (x) => `
		<div>${__("The component that should pay it is a fixed amount, so what is typed here does not reach it.")}</div>
		<div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:8px">${x.waiting
			.map(
				(c) => `<button type="button" class="btn btn-primary btn-sm ksa-pay-through" data-field="${esc(x.field)}" data-component="${esc(c.name)}">
					${__("Pay It Through {0}", [esc(c.label)])}</button>`
			)
			.join("")}</div>`;

	// ``frm`` and ``reload``: the form, and what draws this again after a correction
	ksa.salary.show = (wrapper, salary, structure, { frm, reload } = {}) => {
		if (!salary) return wrapper.empty();
		const how = (x) => {
			if (x.later) return __("Calculated in the salary slip");
			if (x.gosi) return x.problem || (x.how ? `${__("Added automatically")} · ${x.how}` : __("Added automatically"));
			const waits = salary.not_paid.some((y) => y.waiting.some((c) => c.label === x.name));
			const from = x.how
				? `<bdi dir="ltr">${esc(x.how)}</bdi>`
				: waits
					? `<span style="color:var(--red-600)">${__("Fixed amount: it reads nothing from the table")}</span>`
					: __("Fixed amount");
			return x.outside ? `${__("Shown only, not in the total")} · ${from}` : from;
		};
		const side = (title, rows, label, total) => `
			<div style="flex:1 1 300px;min-width:0;border:1px solid var(--border-color);border-radius:10px;overflow:hidden;display:flex;flex-direction:column">
				<div style="padding:8px 14px;font-weight:600;background:var(--subtle-fg)">${title}</div>
				<div style="flex:1">${
					rows
						.map(
							(x) => `<div style="display:flex;justify-content:space-between;gap:14px;padding:8px 14px;border-top:1px solid var(--border-color)">
								<div style="min-width:0;overflow-wrap:anywhere">${esc(x.name)}<div class="text-muted small">${x.gosi ? esc(how(x)) : how(x)}</div></div>
								<div class="${x.outside ? "text-muted" : ""}" style="white-space:nowrap">${esc(x.amount) || "—"}</div></div>`
						)
						.join("") || `<div class="text-muted" style="padding:8px 14px">${__("Nothing")}</div>`
				}</div>
				<div style="display:flex;justify-content:space-between;padding:8px 14px;border-top:1px solid var(--border-color);font-weight:600"><span>${label}</span><span>${esc(total)}</span></div>
			</div>`;
		const unused = salary.not_read.map((x) => `<bdi>${esc(x.label)} (<code>${esc(x.field)}</code>)</bdi>`).join(comma());
		wrapper.html(
			missing_from(salary, structure, salary.can_correct && frm && frm.doc.docstatus < 2) +
				(salary.error
				? ksa.salary.box("orange", __("The salary can't be calculated"), [esc(salary.error)])
				: `<div class="text-muted small" style="margin-bottom:8px">${__("A full month without absence or additional salaries. The salary slip calculates the same way.")}</div>
					<div style="display:flex;flex-wrap:wrap;gap:12px">
						${side(__("Earnings"), salary.earnings, __("Total Earnings"), salary.gross)}
						${side(__("Deductions"), salary.deductions, __("Total Deductions"), salary.deducted)}
					</div>
					<div style="display:flex;justify-content:space-between;margin-top:12px;padding:11px 14px;border-radius:10px;background:var(--subtle-fg);font-weight:600;font-size:15px">
						<span>${__("Net Salary")}</span><span>${esc(salary.net)}</span></div>`) +
				(unused
					? `<p class="text-muted small" style="margin-top:10px">${__("Not used by this structure: {0}. To pay one, write its field name in the formula of its component.", [unused])}</p>`
					: "")
		);
		wrapper.find(".ksa-pay-through").on("click", (e) => {
			const { field, component } = e.currentTarget.dataset;
			const about = salary.not_paid.find((x) => x.field === field);
			frappe
				.call({ method: `${CORRECT}.review`, args: { doc: frm.doc, field, component }, type: "POST", btn: $(e.currentTarget) })
				.then((r) => ask(frm, { field, component, label: about.label, ...r.message }, reload));
		});
	};

	// what the correction changes, before anything is changed: the structures, and everybody's net salary
	function ask(frm, x, reload) {
		const link = (name) => `<a href="${frappe.utils.get_form_link("Salary Structure", name)}" target="_blank">${esc(name)}</a>`;
		const own = x.structures[0].name;
		const line = (s) => {
			const count = x.people.filter((p) => p.structure === s.name && !p.this).length;
			const about = [
				s.name === own ? __("the one on this screen") : __("the same mistake"),
				s.company !== frm.doc.company && esc(s.company),
				count ? __("other salaries that change: {0}", [count]) : __("nobody else's salary changes"),
			];
			return `<label style="display:flex;gap:8px;align-items:baseline;margin:0 0 6px;font-weight:400">
				<input type="checkbox" data-structure="${esc(s.name)}" ${s.name === own || s.ticked ? "checked" : ""} ${s.name === own ? "disabled" : ""}>
				<span>${link(s.name)} <span class="text-muted small">${about.filter(Boolean).join(" · ")}</span></span></label>`;
		};
		const row = (p) => `<tr data-structure="${esc(p.structure)}">
			<td>${esc(p.name)}${p.this ? ` <span class="indicator-pill blue" style="white-space:nowrap">${__("On the screen")}</span>` : ""}</td>
			<td>${esc(p.typed)}</td><td>${esc(p.before)}</td>
			<td><b style="color:var(--${p.less ? "red" : "green"}-600)">${esc(p.after)}</b></td></tr>`;
		const kept = x.kept.map((s) => `${link(s.name)} (${esc(s.why)})`).join(comma());
		const formula = `<code>${esc(x.formula)}</code>`;
		const dialog = new frappe.ui.Dialog({
			title: __("Pay {0} Through {1}", [esc(x.label), esc(x.component)]),
			size: "large",
			fields: [{ fieldname: "body", fieldtype: "HTML" }],
			primary_action_label: __("Correct It"),
			primary_action() {
				const structures = ticked().filter((name) => name !== own);
				dialog.disable_primary_action();
				frappe
					.call({ method: `${CORRECT}.correct`, args: { doc: frm.doc, field: x.field, component: x.component_name, structures }, type: "POST", freeze: true })
					.then(
						() => {
							dialog.hide();
							frappe.show_alert({ message: __("Corrected. The net salary is calculated again."), indicator: "green" }, 7);
							reload();
						},
						() => dialog.enable_primary_action()
					);
			},
			secondary_action_label: __("Cancel"),
			secondary_action: () => dialog.hide(),
		});
		const small = (text) => `<p class="text-muted small" style="margin:8px 0 0">${text}</p>`;
		const head = (text) => `<div style="font-weight:600;margin:16px 0 8px">${text}</div>`;
		const wrapper = dialog.fields_dict.body.$wrapper.html(`
			<p style="margin:0">${__("Now {0} is a fixed amount of {1} for everybody. After this it pays what is typed as {2} for each employee ({3}).", [`<b>${esc(x.component)}</b>`, esc(x.now), `<b>${esc(x.label)}</b>`, formula])}</p>
			${head(__("Salary Structures That Change"))}
			${x.structures.map(line).join("")}
			${kept ? small(__("They stay as they are: {0}.", [kept])) : ""}
			${head(__("Net Salary of a Full Month"))}
			<div style="max-height:300px;overflow:auto;border:1px solid var(--border-color);border-radius:8px"><table class="table" style="margin:0">
				<thead><tr><th>${__("Employee")}</th><th>${esc(x.label)}</th><th>${__("Now")}</th><th>${__("After the Correction")}</th></tr></thead>
				<tbody>${x.people.map(row).join("")}</tbody></table></div>
			<div class="ksa-empty"></div>
			${x.hidden ? small(__("{0} more employees are paid by these structures, and you have no permission to see them.", [x.hidden])) : ""}
			${small(__("Submitted salary slips stay as they are. A draft slip is calculated again when you save it."))}`);
		const ticked = () => wrapper.find("input:checked").toArray().map((el) => el.dataset.structure);
		const follow = () => {
			const names = ticked();
			wrapper.find("tr[data-structure]").each((i, el) => $(el).toggle(names.includes(el.dataset.structure)));
			const empty = x.empty.filter((p) => names.includes(p.structure)).map((p) => esc(p.name));
			const shown = empty.slice(0, 5).join(comma()) + (empty.length > 5 ? ` +${empty.length - 5}` : "");
			wrapper.find(".ksa-empty").html(
				empty.length
					? small(__("Without {0} in their Salary Structure Assignment, so nothing changes for them: {1}.", [`<b>${esc(x.label)}</b>`, shown]))
					: ""
			);
		};
		wrapper.on("change", "input", follow);
		follow();
		dialog.show();
	}
})();
