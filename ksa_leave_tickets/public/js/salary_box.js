// The salary on the screens of the contract and of the job offer: the table of its amounts, which follows the
// salary structure, and the earnings and deductions of a full month, with what is typed and never paid.
frappe.provide("ksa.salary");

(() => {
	const esc = (text) => frappe.utils.escape_html(String(text == null ? "" : text));
	const comma = () => (frappe.utils.is_rtl() ? "، " : ", ");

	ksa.salary.box = (color, title, lines, list = "ul") => `
		<div style="border-inline-start:3px solid var(--${color}-500);padding:8px 12px;margin-bottom:10px;background:var(--subtle-fg)">
			<div style="font-weight:600;margin-bottom:4px">${title}</div>
			<${list} style="margin:0;padding-inline-start:18px">${lines.map((l) => `<li>${frappe.dom.remove_script_and_style(l)}</li>`).join("")}</${list}>
		</div>`;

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
	function missing_from(salary, structure) {
		const link = (doctype, x) => `<a href="${frappe.utils.get_form_link(doctype, x.name)}">${esc(x.label)}</a>`;
		const hrms = (text, ...rest) => __(text, ...rest); // named as on the HRMS screen, so not translated again here
		return (salary.not_paid || [])
			.map((x) => {
				const code = `<code>${esc(x.field)}</code>`;
				const [tick, formula] = [hrms("Amount based on formula"), hrms("Formula")].map((text) => `<b>${esc(text)}</b>`);
				const sync = `<b>${hrms("Update Salary Structures")} › ${hrms("Sync {0}", [hrms("Formula")])}</b>`;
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
				} else if (!steps.length) {
					const open = link("Salary Structure", { name: structure, label: structure });
					steps = [__("No component of {0} reads it. Write {1} in the formula of the one that should pay it.", [open, code])];
				}
				return ksa.salary.box("red", __("{0} {1} is not in this salary", [esc(x.label), esc(x.amount)]), steps, x.waiting.length ? "ol" : "ul");
			})
			.join("");
	}

	ksa.salary.show = (wrapper, salary, structure) => {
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
			missing_from(salary, structure) +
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
	};
})();
