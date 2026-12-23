// One dialog for "these people get 21 days, those get 30": the days, and a list of employees to tick.
// Used by KSA HR Settings (a new category) and by the category itself (more employees).
frappe.provide("ksa_hr");

const METHOD = "ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_leave_category.ksa_leave_category";
const SINCE_JOINING = "Since Each Employee Joined";
const FROM_DATE = "From a Date";

ksa_hr.leave_category_text = (x) =>
	x.same_days_every_year || x.days_before_threshold === x.days_after_threshold
		? __("{0} days every year", [x.days_before_threshold])
		: __("{0} days, then {1} after {2} years", [x.days_before_threshold, x.days_after_threshold, x.threshold_years]);

ksa_hr.leave_category_dialog = ({ category, days, done } = {}) => {
	const picker = new EmployeePicker();
	let own_name = false; // HR typed a name: stop suggesting one
	const suggest = () => {
		if (own_name || category) return;
		const { days, same, days_after } = d.get_values(true);
		if (days) d.set_value("category_name", same ? __("{0} Days", [days]) : __("{0} then {1} Days", [days, days_after]));
	};
	const new_category = [
		{ fieldname: "days", fieldtype: "Float", label: __("Days per Year"), reqd: 1, default: days || 30, onchange: suggest },
		{
			fieldname: "same",
			fieldtype: "Check",
			label: __("Same Days Every Year"),
			default: 1,
			description: __("Untick if the days go up after some years."),
			onchange: suggest,
		},
		{ fieldtype: "Column Break" },
		{
			fieldname: "category_name",
			fieldtype: "Data",
			label: __("Category Name"),
			reqd: 1,
			default: __("{0} Days", [days || 30]),
		},
		{
			fieldname: "days_after",
			fieldtype: "Float",
			label: __("Days per Year After Them"),
			default: 30,
			depends_on: "eval:!doc.same",
			onchange: suggest,
		},
		{ fieldname: "years", fieldtype: "Int", label: __("First Years (Years of Service)"), default: 5, depends_on: "eval:!doc.same" },
		{ fieldtype: "Section Break", label: __("Who Gets These Days") },
	];
	const d = new frappe.ui.Dialog({
		title: category ? __("Add Employees to {0}", [category]) : __("Add a Leave Category"),
		size: "large",
		fields: [
			...(category ? [] : new_category),
			{
				fieldname: "starts",
				fieldtype: "Select",
				label: __("It Applies"),
				options: [
					{ value: SINCE_JOINING, label: __("Since Each Employee Joined") },
					{ value: FROM_DATE, label: __("From a Date") },
				],
				default: SINCE_JOINING,
				description: __("For an employee who changes from one category to another, choose the date of the change."),
			},
			{ fieldtype: "Column Break" },
			{
				fieldname: "from_date",
				fieldtype: "Date",
				label: __("From Date"),
				default: frappe.datetime.get_today(),
				depends_on: `eval:doc.starts=="${FROM_DATE}"`,
				mandatory_depends_on: `eval:doc.starts=="${FROM_DATE}"`,
			},
			{ fieldtype: "Section Break", hide_border: 1 },
			{ fieldname: "employees", fieldtype: "HTML" },
		],
		primary_action_label: category ? __("Add Employees") : __("Save"),
		primary_action(values) {
			const employees = picker.chosen();
			if (category && !employees.length) return frappe.msgprint(__("Tick the employees first."));
			const args = { employees, from_date: values.starts === FROM_DATE ? values.from_date : null };
			if (category) args.category = category;
			else
				Object.assign(args, {
					category_name: values.category_name,
					days: values.days,
					same_days_every_year: values.same ? 1 : 0,
					days_after: values.days_after,
					years: values.years,
				});
			frappe
				.call({ method: `${METHOD}.${category ? "assign" : "add_category"}`, args, freeze: true, freeze_message: __("Saving...") })
				.then((r) => {
					d.hide();
					report(r.message, category || r.message.category);
					done && done();
				});
		},
	});
	if (!category) d.get_field("category_name").$input.on("input", () => (own_name = true));
	picker.show(d.get_field("employees").$wrapper);
	d.show();
	return d;
};

function report({ added, failed }, category) {
	const text = added ? __("{0} employees are in {1} now.", [added, category]) : __("{0} is saved.", [category]);
	if (!failed.length) return frappe.show_alert({ message: text, indicator: "green" });
	frappe.msgprint({
		title: __("Not Everyone Was Added"),
		indicator: "orange",
		message: `${text}<br><br>${failed.map(frappe.utils.escape_html).join("<br>")}`,
	});
}

// a list to search, filter by department, and tick
class EmployeePicker {
	constructor() {
		this.ticked = new Set();
		this.rows = [];
	}

	chosen() {
		return [...this.ticked];
	}

	show($wrapper) {
		this.$w = $wrapper.html(`
			<style>
				.ksa-pick-tools{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:8px}
				.ksa-pick-tools .form-control{flex:1 1 160px;width:auto}
				.ksa-pick-list{max-height:300px;overflow:auto;border:1px solid var(--border-color);border-radius:8px}
				.ksa-pick-list label{display:grid;grid-template-columns:auto minmax(0,2fr) minmax(0,1.4fr) auto;gap:10px;align-items:center;margin:0;padding:8px 12px;border-bottom:1px solid var(--border-color);cursor:pointer;font-weight:normal}
				.ksa-pick-list label:last-child{border-bottom:0}
				.ksa-pick-list label:hover{background:var(--fg-hover-color, var(--subtle-fg))}
				.ksa-pick-list input{margin:0}
				.ksa-pick-list .text-muted{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
			</style>
			<div class="ksa-pick-tools">
				<input type="search" class="form-control input-sm" placeholder="${__("Search by Name or Number")}" aria-label="${__("Search by Name or Number")}">
				<select class="form-control input-sm" aria-label="${__("Department")}"><option value="">${__("All Departments")}</option></select>
				<label style="margin:0;font-weight:normal"><input type="checkbox" data-free> ${__("Without a category only")}</label>
			</div>
			<div class="ksa-pick-tools">
				<button type="button" class="btn btn-default btn-xs" data-all>${__("Tick All in the List")}</button>
				<button type="button" class="btn btn-default btn-xs" data-none>${__("Untick All")}</button>
				<span class="text-muted small" data-count></span>
			</div>
			<div class="ksa-pick-list"></div>`);
		this.$w.find("input[type=search]").on("input", () => this.draw());
		this.$w.find("select, [data-free]").on("change", () => this.draw());
		this.$w.find("[data-all]").on("click", () => this.tick(this.visible(), true));
		this.$w.find("[data-none]").on("click", () => this.tick(this.rows, false));
		this.$w.on("change", ".ksa-pick-list input", (e) => {
			this.ticked[e.target.checked ? "add" : "delete"](e.target.value);
			this.count();
		});
		frappe.call({ method: `${METHOD}.employees_to_choose` }).then((r) => {
			this.rows = r.message;
			const departments = [...new Set(this.rows.map((x) => x.department).filter(Boolean))].sort();
			this.$w.find("select").append(departments.map((x) => $("<option>").val(x).text(__(x))));
			this.draw();
		});
	}

	visible() {
		const text = this.$w.find("input[type=search]").val().trim().toLowerCase();
		const department = this.$w.find("select").val();
		const free = this.$w.find("[data-free]").prop("checked");
		return this.rows.filter(
			(x) =>
				(!text || `${x.employee_name} ${x.name} ${x.designation || ""}`.toLowerCase().includes(text)) &&
				(!department || x.department === department) &&
				(!free || !x.has_category)
		);
	}

	tick(rows, on) {
		rows.forEach((x) => this.ticked[on ? "add" : "delete"](x.name));
		this.draw();
	}

	count() {
		this.$w.find("[data-count]").text(__("{0} of {1} ticked", [this.ticked.size, this.rows.length]));
	}

	draw() {
		const esc = frappe.utils.escape_html;
		const rows = this.visible();
		this.$w.find(".ksa-pick-list").html(
			rows
				.map(
					(x) => `<label><input type="checkbox" value="${esc(x.name)}" ${this.ticked.has(x.name) ? "checked" : ""}>
						<span>${esc(x.employee_name || x.name)}</span>
						<span class="text-muted small">${esc(__(x.department || ""))}</span>
						<span class="small" title="${esc(x.category || __("KSA HR Settings"))}">${__("{0} days now", [x.days])}</span></label>`
				)
				.join("") || `<p class="text-muted small" style="margin:12px">${__("No employee matches.")}</p>`
		);
		this.count();
	}
}
