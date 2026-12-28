// My Page: an employee's own page on the desk. The workspace "My Page" holds one block that calls
// frappe.ksa_my_page(root). Everything shown comes from ksa_my_page/api.py in one call.
import { icon } from "./my_page/icons.js";
import { STYLE } from "./my_page/style.js";

const GET = "ksa_leave_tickets.ksa_my_page.api.get";
const TICKET = "KSA Ticket Request";
const LEAVE = "Leave Application";
const FIRST_ROWS = 8;
const COLORS = { leave: "#059669", tickets: "#0284c7", contract: "#475569", documents: "#0f766e", salary: "#b45309", shift: "#0891b2", custody: "#ea580c" };
const STATE_COLORS = { waiting: "#c2700a", approved: "#15803d", rejected: "#dc2626", draft: "#2563eb", cancelled: "#64748b" };

const esc = (text) => frappe.utils.escape_html(String(text == null ? "" : text));
const day = (value) => (value ? esc(frappe.datetime.str_to_user(value)) : "");
const number = (value) => String(Math.round(Number(value || 0) * 100) / 100);
const days = (value) => __("{0} days", [number(value)]);
const line = (label, value) => (value ? `<div><span>${esc(label)}</span><span>${value}</span></div>` : "");

let page = null;
let employee = null; // null: my own. HR can look at somebody else's until they go back to theirs

frappe.ksa_my_page = (root) => {
	page = new MyPage(root);
	page.load();
};

// v16 keeps the workspace in the browser and does not draw it again, so coming back to it (after a
// new request, or an approval) asks for the data again
frappe.router.on("change", () => {
	setTimeout(() => {
		const [view, name] = frappe.get_route();
		if (view === "Workspaces" && name === "My Page" && page && page.box.isConnected && Date.now() - page.loaded > 1500) page.load(true);
	}, 200);
});

class MyPage {
	constructor(root) {
		this.loaded = Date.now();
		this.type = "";
		this.filter = "all";
		this.all = false;
		this.amounts = false;
		this.box = root.querySelector(".mp") || root.appendChild(document.createElement("div"));
		this.box.className = "mp";
		if (!root.querySelector("style.mp-style")) {
			const style = document.createElement("style");
			style.className = "mp-style";
			style.textContent = STYLE;
			root.appendChild(style);
		}
		this.box.style.setProperty("--mp-hover", "color-mix(in srgb, var(--text-color) 5%, transparent)");
		this.box.onclick = (e) => this.click(e);
		this.box.onchange = (e) => {
			if (!e.target.matches(".mp-select")) return;
			this.type = e.target.value;
			this.all = false;
			this.draw_requests();
		};
	}

	async load(quietly) {
		this.loaded = Date.now();
		const asked = (this.asked = frappe.ksa_my_page_of || employee);
		employee = asked;
		frappe.ksa_my_page_of = null;
		if (!quietly || (this.data && this.data.employee && asked && asked !== this.data.employee.name)) this.box.innerHTML = '<div class="mp-wait" style="height:56px"></div><div class="mp-wait"></div><div class="mp-wait" style="height:220px"></div>';
		try {
			const r = await frappe.call({ method: GET, args: { employee: asked } });
			if (asked !== this.asked) return; // another employee was chosen meanwhile
			this.data = r.message;
			this.draw();
		} catch (e) {
			this.box.innerHTML = `<div class="mp-list"><div class="mp-empty">${__("The page could not be loaded.")}
				<br><button class="mp-btn" data-do="refresh" style="margin-top:10px">${__("Try Again")}</button></div></div>`;
		}
	}

	draw() {
		const d = this.data;
		if (!d.employee) {
			let text = __("Your user is not linked to an employee yet. Ask HR to put your user in the User ID of your Employee record.");
			let choose = "";
			if (d.can_choose) {
				text = __("Your user is not linked to an employee. You can open the page of any employee.");
				choose = `<br><button class="mp-btn" data-do="choose" style="margin-top:12px">${icon("user-search", 16)}${__("Choose an Employee")}</button>`;
			}
			this.box.innerHTML = `<div class="mp-list"><div class="mp-empty">${text}${choose}</div></div>`;
			return;
		}
		const cards = [this.leave(), this.tickets(), this.contract(), this.documents(), this.salary(), this.shift(), this.custody()].filter(Boolean);
		this.box.innerHTML =
			this.head() + this.new_requests() + this.approvals() + `<div class="mp-cards">${cards.join("")}</div><section class="mp-section mp-requests"></section>`;
		this.draw_requests();
	}

	// ------------------------------------------------------------------------------------ parts

	head() {
		const { employee: e, own, can_choose, has_own } = this.data;
		const photo = e.image
			? `<img class="mp-photo" src="${esc(e.image)}" alt="">`
			: `<div class="mp-photo" aria-hidden="true">${esc((e.employee_name || "?").trim()[0])}</div>`;
		const service = [e.service_years && __("{0} years", [e.service_years]), e.service_months && __("{0} months", [e.service_months])].filter(Boolean);
		const about = [e.designation, e.department, service.length && `${__("Service")}: ${service.join(` ${__("and")} `)}`, e.manager && `${__("Manager")}: ${e.manager}`];
		return `<header class="mp-head">${photo}
			<div class="mp-who"><h2>${own ? __("Welcome, {0}", [esc(e.first_name)]) : esc(e.employee_name)}</h2>
				<p class="mp-muted">${about.filter(Boolean).map(esc).join(" · ")}</p></div>
			<div class="mp-tools">
				${own ? "" : `<button class="mp-btn" data-do="form" data-doctype="Employee" data-name="${esc(e.name)}">${icon("contact", 16)}${__("Employee Record")}</button>`}
				${!own && has_own ? `<button class="mp-btn" data-do="mine">${icon("arrow-right", 16)}${__("My Own Page")}</button>` : ""}
				${can_choose ? `<button class="mp-btn" data-do="choose">${icon("user-search", 16)}${__("Another Employee")}</button>` : ""}
			</div></header>`;
	}

	new_requests() {
		const { actions } = this.data;
		if (!actions.length) return "";
		const groups = {};
		actions.forEach((a, i) => {
			(groups[a.group] = groups[a.group] || []).push(`<button class="mp-tile" data-do="new" data-at="${i}" style="--mp-c:${esc(a.color)}">
				<span class="mp-ico">${icon(a.icon, 19)}</span>${esc(a.label)}</button>`);
		});
		const names = { Main: __("General"), Requests: __("Leave, Attendance and Travel"), Finance: __("Money"), Assets: __("Assets"), HR: __("HR"), Other: __("Other") };
		const several = Object.keys(groups).length > 1;
		const parts = Object.keys(names).filter((g) => groups[g]).map(
			(g) => `<div class="mp-group">${several ? `<h4>${names[g]}</h4>` : ""}<div class="mp-new">${groups[g].join("")}</div></div>`
		);
		return `<section class="mp-section"><h3>${__("New Request")}</h3>${parts.join("")}</section>`;
	}

	approvals() {
		const a = this.data.approvals;
		if (!a || !a.count) return "";
		const rows = a.items.map(
			(x) => `<button class="mp-row" data-do="form" data-doctype="${esc(x.doctype)}" data-name="${esc(x.name)}">
				<span class="mp-ico" style="--mp-c:${STATE_COLORS.waiting}">${icon("stamp", 18)}</span>
				<span class="mp-main"><b>${esc(x.employee_name || x.name)}</b><span class="mp-muted">${esc(x.label)}</span></span>
				<span class="mp-state mp-muted">${esc(frappe.datetime.comment_when(x.created).replace(/<[^>]*>/g, ""))}</span></button>`
		);
		const more = a.count > a.items.length ? `<div class="mp-empty" style="padding:10px">${__("and {0} more", [a.count - a.items.length])}</div>` : "";
		return `<section class="mp-section"><h3>${__("Waiting for Your Approval")} (${a.count})</h3><div class="mp-list">${rows.join("")}${more}</div></section>`;
	}

	card(key, name, title, body, tool = "") {
		return `<article class="mp-card" style="--mp-c:${COLORS[key]}"><header>${icon(name, 18)}${title}${tool}</header>${body}</article>`;
	}

	action(doctype, label) {
		const at = this.data.actions.findIndex((a) => a.doctype === doctype);
		return at < 0 ? "" : `<button class="mp-link" data-do="new" data-at="${at}">${icon("plus", 15)}${label}</button>`;
	}

	leave() {
		const l = this.data.leave;
		if (!l) return "";
		const [first, ...others] = l.balances;
		let body = `<p class="mp-muted">${__("No leave balance yet.")}</p>`;
		if (first) {
			const share = first.total > 0 ? Math.max(0, Math.min(100, (first.remaining / first.total) * 100)) : 0;
			body = `<div class="mp-big mp-num">${number(first.remaining)} <small>${__("days of {0}", [esc(first.label)])}</small></div>
				<div class="mp-bar"><i style="width:${share}%"></i></div>
				<div class="mp-lines mp-num">
					${line(__("Total"), days(first.total))}${line(__("Used"), first.used ? days(first.used) : "")}
					${line(__("Waiting for Approval"), first.pending ? days(first.pending) : "")}
					${line(__("Entitlement"), l.rate ? esc(l.rate) : "")}
					${others.map((b) => line(b.label, days(b.remaining))).join("")}
				</div>`;
		} else if (l.rate) {
			body += `<div class="mp-lines">${line(__("Entitlement"), esc(l.rate))}</div>`;
		}
		if (l.coming) {
			const when = l.coming.in_days > 0 ? __("In {0} days", [l.coming.in_days]) : __("On leave now");
			body += `<div class="mp-note"><b>${when}</b>: ${esc(l.coming.text)}</div>`;
		}
		return this.card("leave", "tree-palm", __("Leave Balance"), body + this.action(LEAVE, __("Apply for Leave")));
	}

	tickets() {
		const t = this.data.tickets;
		if (!t) return "";
		const [ready] = t.ready;
		let body = "";
		if (ready) {
			body = `<div class="mp-big mp-num">${t.ready.length} <small>${__("ready to request")}</small></div>
				<div class="mp-lines">${line(__("For"), esc(t.people || ready.travellers_summary))}${line(__("Destination"), esc(ready.destination || t.destination))}
				${line(__("Valid Until"), day(ready.expiry_date))}</div>`;
		} else {
			body = `<div class="mp-big mp-num" style="font-size:20px">${day(t.next_due)}</div>
				<p class="mp-muted">${__("Your next ticket")}</p>
				<div class="mp-lines">${line(__("For"), esc(t.people))}${line(__("Destination"), esc(t.destination))}</div>`;
		}
		const every = t.cycle_years > 1 ? __("A ticket every {0} years of service", [t.cycle_years]) : t.cycle_years ? __("A ticket every year of service") : "";
		return this.card("tickets", "plane", __("Travel Tickets"), body + (every ? `<p class="mp-muted" style="font-size:12.5px">${every}</p>` : "") + (ready ? this.action(TICKET, __("Request a Ticket")) : ""));
	}

	contract() {
		const c = this.data.contract;
		if (!c) return "";
		let body = "";
		if (c.end) {
			const over = c.days_left < 0;
			const share = c.days ? Math.max(0, Math.min(100, ((c.days - c.days_left) / c.days) * 100)) : null;
			body = `<div class="mp-big mp-num">${over ? day(c.end) : number(c.days_left)} <small>${over ? __("ended") : __("days left")}</small></div>
				${share === null ? "" : `<div class="mp-bar"><i style="width:${share}%"></i></div>`}`;
		} else {
			body = `<div class="mp-big" style="font-size:20px">${__("Open-Ended")}</div>`;
		}
		body += `<div class="mp-lines mp-num">${line(__("From"), day(c.start))}${line(__("To"), day(c.end))}
			${line(__("Probation Ends"), day(c.probation_end))}${line(__("Notice"), c.notice_days ? days(c.notice_days) : "")}
			${line(__("Renews by Itself"), c.renews && !c.renewed_until ? __("Yes") : "")}${line(__("Renewed Until"), c.renewed_until ? (/^\d{4}-/.test(c.renewed_until) ? day(c.renewed_until) : esc(c.renewed_until)) : "")}</div>`;
		return this.card("contract", "scroll-text", __("My Contract"), body);
	}

	documents() {
		const rows = this.data.documents || [];
		if (!rows.length) return "";
		const [first] = rows;
		const left = first.days_left < 0 ? __("ended") : __("days left");
		const name = (r) => `${r.label}${r.dependent ? ` (${r.dependent})` : ""}`; // line() escapes it
		const body = `<div class="mp-big mp-num">${first.days_left < 0 ? day(first.expiry) : number(first.days_left)} <small>${left}</small></div>
			<p class="mp-muted">${esc(name(first))}</p>
			<div class="mp-lines mp-num">${rows.map((r) => line(name(r), ["Expired", "Expires Soon"].includes(r.state) ? `<b style="color:var(--${r.urgent ? "red" : "orange"}-600)">${day(r.expiry)}</b>` : day(r.expiry))).join("")}</div>`;
		return this.card("documents", "id-card", __("My Documents"), body);
	}

	salary() {
		const s = this.data.salary;
		if (!s) return "";
		const shown = !s.mask || this.amounts;
		const money = (value, currency) => (shown ? esc(format_currency(value, currency || this.data.currency)) : "••••••");
		const eye = s.mask ? `<button data-do="amounts" title="${shown ? __("Hide the amounts") : __("Show the amounts")}" aria-label="${shown ? __("Hide the amounts") : __("Show the amounts")}">${icon(shown ? "eye-off" : "eye", 18)}</button>` : "";
		let body = "";
		if ("base" in s) {
			body += `<div class="mp-big mp-num">${money(s.base, s.currency)}</div><p class="mp-muted">${__("Basic salary")}</p>`;
		}
		if (s.slip) {
			body += `<div class="mp-lines mp-num">${line(__("Last Salary Slip"), day(s.slip.end_date))}${line(__("Net Pay"), money(s.slip.net_pay, s.slip.currency))}</div>
				<button class="mp-link" data-do="form" data-doctype="Salary Slip" data-name="${esc(s.slip.name)}">${__("Open the Salary Slip")}</button>`;
		}
		return this.card("salary", "wallet", __("Salary"), body, eye);
	}

	shift() {
		const { shift: s, holidays } = this.data;
		if (!s && !(holidays || []).length) return "";
		const body = s
			? `<div class="mp-big" style="font-size:20px">${esc(s.name)}</div><p class="mp-muted mp-num"><bdi dir="ltr">${esc(s.start)} – ${esc(s.end)}</bdi></p>`
			: "";
		const next = (holidays || []).map((h) => line(frappe.utils.strip_html ? strip_html(h.description || "") : h.description, day(h.date))).join("");
		return this.card("shift", "clock", s ? __("Shift and Holidays") : __("Next Holidays"), body + (next ? `<div class="mp-lines mp-num">${next}</div>` : ""));
	}

	custody() {
		const c = this.data.custody;
		if (!c || !(c.assets || c.open_advances)) return "";
		const body = `<div class="mp-lines mp-num">${line(__("Assets With You"), c.assets || "")}
			${line(__("Open Advances"), c.open_advances || "")}${line(__("Left to Settle"), c.advance_balance ? esc(format_currency(c.advance_balance, this.data.currency)) : "")}</div>`;
		return this.card("custody", "package", __("Custody and Advances"), body);
	}

	// --------------------------------------------------------------------------------- requests

	draw_requests() {
		const { requests: all, own } = this.data;
		const types = [...new Map(all.map((r) => [r.doctype, r.label])).entries()];
		const requests = all.filter((r) => !this.type || r.doctype === this.type);
		const box = this.box.querySelector(".mp-requests");
		const in_tab = { all: () => true, waiting: (r) => ["waiting", "draft"].includes(r.state), approved: (r) => r.state === "approved", rejected: (r) => ["rejected", "cancelled"].includes(r.state) };
		const names = { all: __("All"), waiting: __("In Progress"), approved: __("Approved"), rejected: __("Rejected or Cancelled") };
		const tabs = Object.keys(names).map((key) => {
			const count = requests.filter(in_tab[key]).length;
			return `<button data-do="filter" data-key="${key}" aria-pressed="${key === this.filter}">${names[key]} ${count ? `<span class="mp-num">${count}</span>` : ""}</button>`;
		});
		const kinds = types.length > 1
			? `<select class="mp-select" aria-label="${__("Type")}"><option value="">${__("All Types")}</option>${types
					.map(([value, label]) => `<option value="${esc(value)}" ${value === this.type ? "selected" : ""}>${esc(label)}</option>`)
					.join("")}</select>`
			: "";
		const rows = requests.filter(in_tab[this.filter]);
		const shown = this.all ? rows : rows.slice(0, FIRST_ROWS);
		const empty = all.length ? __("Nothing here.") : own ? __("No requests yet. Start with New Request above.") : __("No requests yet.");
		box.innerHTML = `<div class="mp-bartop"><h3>${own ? __("My Requests") : __("Requests")}</h3>${kinds}<div class="mp-tabs">${tabs.join("")}</div></div>
			<div class="mp-list">${shown.map((r) => this.request(r)).join("") || `<div class="mp-empty">${empty}</div>`}
			${rows.length > shown.length ? `<button class="mp-more" data-do="all">${__("Show All ({0})", [rows.length])}</button>` : ""}</div>`;
	}

	request(r) {
		const who = r.waiting_for ? `<div class="mp-muted">${__("With: {0}", [esc(r.waiting_for)])}</div>` : "";
		return `<button class="mp-row" data-do="form" data-doctype="${esc(r.doctype)}" data-name="${esc(r.name)}">
			<span class="mp-ico" style="--mp-c:${esc(r.color)}">${icon(r.icon, 18)}</span>
			<span class="mp-main"><b>${esc(r.label)}</b><span class="mp-muted">${esc(r.summary || r.name)}</span></span>
			<span class="mp-state"><span class="mp-pill" style="--mp-c:${STATE_COLORS[r.state]}">${esc(r.status)}</span>
				${who || `<div class="mp-muted mp-num">${day(r.created.slice(0, 10))}</div>`}</span></button>`;
	}

	// ----------------------------------------------------------------------------------- clicks

	click(event) {
		const el = event.target.closest("[data-do]");
		if (!el) return;
		const run = {
			refresh: () => this.load(),
			choose: () => this.choose(),
			mine: () => this.open(null),
			form: () => frappe.set_route("Form", el.dataset.doctype, el.dataset.name),
			new: () => this.create(this.data.actions[Number(el.dataset.at)]),
			amounts: () => {
				this.amounts = !this.amounts;
				this.draw();
			},
			filter: () => {
				this.filter = el.dataset.key;
				this.all = false;
				this.draw_requests();
			},
			all: () => {
				this.all = true;
				this.draw_requests();
			},
		};
		run[el.dataset.do]();
	}

	create({ doctype, employee_field }) {
		const values = employee_field ? { [employee_field]: this.data.employee.name } : {};
		if (doctype === TICKET && this.data.tickets && this.data.tickets.ready.length) values.entitlement = this.data.tickets.ready[0].name;
		frappe.new_doc(doctype, values);
	}

	open(name) {
		employee = name;
		this.filter = "all";
		this.type = "";
		this.all = this.amounts = false;
		this.load();
	}

	choose() {
		frappe.prompt(
			{ fieldname: "employee", fieldtype: "Link", options: "Employee", label: __("Employee"), reqd: 1, get_query: () => ({ filters: { status: "Active" } }) },
			(values) => this.open(values.employee),
			__("Open the Page of"),
			__("Open")
		);
	}
}
