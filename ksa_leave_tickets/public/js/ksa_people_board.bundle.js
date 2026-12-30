// People Board: who is at work and who is away by department, the documents to renew, the social
// insurance of the month and the travel tickets. The numbers come from people/board.py in one call.
import { icon } from "./my_page/icons.js";
import { has_margins } from "./my_page/page.js";
import { STYLE } from "./people_board/style.js";

const GET = "ksa_leave_tickets.people.board.get";
const EVERY = 5 * 60 * 1000; // a board left open on a screen keeps itself up to date
const still = window.matchMedia("(prefers-reduced-motion: reduce)");

const esc = (text) => frappe.utils.escape_html(String(text == null ? "" : text));
const day = (value) => (value ? `<bdi>${esc(frappe.datetime.str_to_user(value))}</bdi>` : "");
const sum = (list) => list.reduce((a, b) => a + b, 0);
const percent = (part, whole) => (whole ? (part / whole) * 100 : 0);
const short_date = (value) => `${Number(value.slice(8, 10))}/${Number(value.slice(5, 7))}`;
const days_text = (n) => (n === 1 ? __("tomorrow") : __("in {0} days", [n]));
const key = (color, label, value) => `<li><span class="pb-key" style="--c:var(--${color})"></span>${label}<b class="pb-num">${value}</b></li>`;
const letter = (name) => esc((name || "?").trim()[0] || "?");
const parts_bar = (parts, total, kind = "", at = 0) =>
	`<span class="pb-bar ${kind}">${parts
		.filter(([, n]) => n > 0)
		.map(([color, n, label]) => `<i style="--c:var(--${color});--w:${percent(n, total)}%;--i:${at}">${label || ""}</i>`)
		.join("")}</span>`;

frappe.ksa_people_board = class PeopleBoard {
	constructor(page) {
		this.page = page;
		this.topic = "presence";
		this.list = "away";
		this.department = null;
		const style = document.createElement("style");
		style.textContent = STYLE;
		this.box = document.createElement("div");
		this.box.className = has_margins(page) ? "pb" : "pb pb-flush";
		page.main[0].append(style, this.box);
		this.tip = document.createElement("div");
		this.tip.className = "pb-tip";
		this.tip.setAttribute("role", "status");
		this.box.innerHTML = `<div class="pb-topics">${'<div class="pb-wait" style="height:112px"></div>'.repeat(4)}</div><div class="pb-wait" style="height:300px"></div>`;
		this.box.onclick = (e) => this.click(e);
		this.box.onchange = (e) => this.change(e);
		this.box.onpointermove = this.box.onfocusin = (e) => this.point(e);
		this.box.onpointerleave = this.box.onfocusout = () => (this.tip.style.opacity = 0);
		page.add_menu_item(__("Presence Report"), () => this.report("KSA Presence by Department"));
		page.add_menu_item(__("KSA Residency and Documents"), () => this.report("KSA Residency and Documents"));
		page.add_menu_item(__("KSA Social Insurance"), () => this.report("KSA Social Insurance"));
		page.add_menu_item(__("KSA Ticket Entitlements"), () => this.report("KSA Ticket Entitlements"));
		page.add_menu_item(__("KSA Ticket Ledger"), () => this.report("KSA Ticket Ledger"));
		this.load();
		setInterval(() => {
			if (document.visibilityState === "visible" && this.box.offsetParent) this.load({ quietly: true });
		}, EVERY);
	}

	shown() {
		if (this.data && Date.now() - this.loaded > 60000) this.load({ quietly: true });
	}

	async load({ fresh = 0, quietly = false } = {}) {
		this.loaded = Date.now();
		const asked = (this.asked = {});
		this.box.classList.toggle("pb-busy", !quietly && Boolean(this.data));
		const button = this.box.querySelector("[data-do=refresh]");
		if (button) button.classList.add("pb-spin");
		try {
			const r = await frappe.call({ method: GET, args: { date: this.date, company: this.company, fresh } });
			if (asked !== this.asked) return; // another day or company was chosen meanwhile
			const first = !this.data;
			this.data = r.message;
			this.company = r.message.company;
			this.draw(first || !quietly);
		} catch (e) {
			if (!this.data) {
				this.box.innerHTML = `<div class="pb-card pb-empty">${__("The page could not be loaded.")}<br><button class="pb-btn" data-do="refresh" style="margin-top:10px">${__("Try Again")}</button></div>`;
			}
		} finally {
			this.box.classList.remove("pb-busy");
			const now = this.box.querySelector("[data-do=refresh]");
			if (now) now.classList.remove("pb-spin");
		}
	}

	money(value, whole = true) {
		const digits = whole && (Math.abs(value) >= 1000 || Number.isInteger(value)) ? 0 : 2;
		return esc(format_currency(value, this.data.currency, digits));
	}

	// ------------------------------------------------------------------------------------ frame

	draw(animate) {
		this.box.innerHTML = `${this.filters()}<div class="pb-topics" role="tablist" aria-label="${__("Topics")}">${this.topics()}</div><div class="pb-panel" role="tabpanel"></div>`;
		this.box.append(this.tip);
		this.count_up(this.box.querySelector(".pb-topics"), animate);
		this.arrive(this.box.querySelector(".pb-topics"), animate);
		this.draw_panel(animate);
	}

	// two frames: the browser has to paint the start before it can move from it
	arrive(el, animate) {
		if (!animate || still.matches) return el.classList.add("pb-on");
		requestAnimationFrame(() => requestAnimationFrame(() => el.classList.add("pb-on")));
	}

	count_up(root, animate) {
		root.querySelectorAll("[data-count]").forEach((el) => {
			const end = Number(el.dataset.count);
			const show = (n) => (el.innerHTML = el.dataset.money ? this.money(n) : String(Math.round(n)));
			if (!animate || still.matches || !end) return show(end);
			const start = performance.now();
			const step = (now) => {
				const t = Math.min((now - start) / 900, 1);
				show(end * (1 - Math.pow(1 - t, 3)));
				if (t < 1) requestAnimationFrame(step);
			};
			show(0);
			requestAnimationFrame(step);
		});
	}

	filters() {
		const d = this.data;
		const companies = d.companies.length > 1
			? `<select data-filter="company" aria-label="${__("Company")}">${d.companies.map((c) => `<option ${c === d.company ? "selected" : ""}>${esc(c)}</option>`).join("")}</select>`
			: "";
		const updated = __("Updated at {0}", ["<bdi>" + esc(d.at) + "</bdi>"]);
		return `<div class="pb-filters"><input type="date" data-filter="date" value="${esc(d.date)}" aria-label="${__("Date")}">
			${d.is_today ? "" : `<button class="pb-btn" data-do="today">${__("Today")}</button>`}${companies}
			<span class="pb-at pb-muted">${updated}</span>
			<button class="pb-btn" data-do="refresh" title="${__("Refresh")}" aria-label="${__("Refresh")}">${icon("refresh-cw", 15)}</button></div>`;
	}

	topics() {
		const { presence: p, residency: r, insurance: i, tickets: t } = this.data;
		const none = `<b>–</b><em>${__("Could not be read. See the Error Log.")}</em>`;
		const items = [
			["presence", "tree-palm", "away", __("On Leave"), p && `<b data-count="${p.on_leave}"></b><em>${__("{0} at work of {1}", [p.at_work, p.total])}</em>`],
			["residency", "id-card", !r ? "rest" : r.counts.Expired ? "bad" : r.counts["Expires Soon"] ? "warn" : "good", __("Documents to Renew"), r && `<b data-count="${r.counts.Expired + r.counts["Expires Soon"]}"></b><em>${r.counts.Expired ? __("{0} expired already", [r.counts.Expired]) : __("Nothing expired")}</em>`],
			["insurance", "shield", "at-work", i ? __("Insurance of {0}", [`<bdi>${esc(i.month.slice(5, 7))}/${esc(i.month.slice(0, 4))}</bdi>`]) : __("Insurance"), i && `<b data-count="${i.employee + i.employer}" data-money="1"></b><em>${__("to pay by {0}", [day(i.due)])}</em>`],
			["tickets", "plane", "family", __("Tickets Ready"), t && `<b data-count="${t.ready}"></b><em>${__("{0} alone, {1} with family", [t.alone, t.family])}</em>`],
		];
		return items
			.map(
				([name, ico, color, label, body], n) => `<button class="pb-topic pb-in" role="tab" data-do="topic" data-topic="${name}" aria-selected="${name === this.topic}" style="--c:var(--${color});--n:${n}">
					<span>${icon(ico, 18)}${label}</span>${body || none}</button>`
			)
			.join("");
	}

	draw_panel(animate) {
		const panel = this.box.querySelector(".pb-panel");
		panel.classList.remove("pb-on");
		panel.innerHTML = this.data[this.topic] ? this[`panel_${this.topic}`]() : `<div class="pb-card pb-empty">${__("Could not be read. See the Error Log.")}</div>`;
		this.count_up(panel, animate);
		this.arrive(panel, animate);
	}

	// --------------------------------------------------------------------- who is at work, who is away

	panel_presence() {
		const p = this.data.presence;
		if (!p.total) return `<div class="pb-card pb-empty">${__("No active employees in this company on this day.")}</div>`;
		const holiday = p.holiday === null ? "" : `<div class="pb-note" style="--warn:var(--at-work)">${icon("coffee", 18)}<span>${__("Most people have the day off")}${p.holiday ? `: ${esc(p.holiday)}` : ""}</span></div>`;
		return `${holiday}<div class="pb-grid">${this.ring(p)}${this.departments(p)}${this.people(p)}${this.next_days(p)}</div>`;
	}

	ring(p) {
		const around = 2 * Math.PI * 80;
		const parts = [["at-work", p.at_work], ["away", p.on_leave], ["rest", p.day_off], ["bad", p.absent]].filter(([, n]) => n);
		const gap = parts.length > 1 ? 3 : 0;
		let from = 0;
		const arcs = parts.map(([color, n]) => {
			const length = (n / p.total) * around;
			const arc = `<circle cx="100" cy="100" r="80" stroke="var(--${color})" stroke-dasharray="0 ${around}" stroke-dashoffset="0" data-dash="${Math.max(length - gap, 1)} ${around}" data-offset="${-from}"/>`;
			from += length;
			return arc;
		});
		setTimeout(() => this.box.querySelectorAll("circle[data-dash]").forEach((c) => {
			c.style.strokeDasharray = c.dataset.dash;
			c.style.strokeDashoffset = c.dataset.offset;
		}), still.matches ? 0 : 60);
		const share = Math.round(percent(p.at_work, p.total));
		return `<section class="pb-card pb-in" style="--n:0"><header><h3>${this.data.is_today ? __("Today") : day(this.data.date)}</h3></header>
			<div class="pb-ring"><figure><svg viewBox="0 0 200 200" role="img" aria-label="${__("{0}% at work", [share])}"><circle cx="100" cy="100" r="80" stroke="var(--track)"/>${arcs.join("")}</svg>
				<figcaption><b><span data-count="${share}"></span>%</b><span class="pb-muted">${__("At Work")}</span></figcaption></figure>
			<ul class="pb-legend">${key("at-work", __("At Work"), p.at_work)}${key("away", __("On Leave"), p.on_leave)}
				${p.day_off ? key("rest", __("Day Off"), p.day_off) : ""}${p.absent ? key("bad", __("Absent"), p.absent) : ""}
				${p.attendance ? `<li class="pb-muted">${icon("user-check", 15)}${__("Checked In")}<b class="pb-num">${p.checked_in}</b></li>` : ""}</ul></div></section>`;
	}

	departments(p) {
		const biggest = Math.max(...p.departments.map((d) => d.total));
		const rows = p.departments.map((d, i) => {
			const parts = [["at-work", d.at_work], ["away", d.on_leave], ["rest", d.day_off], ["bad", d.absent]];
			const about = [`${d.label}: ${__("{0} at work of {1}", [d.at_work, d.total])}`, d.on_leave && `${__("On Leave")}: ${d.on_leave}`, d.day_off && `${__("Day Off")}: ${d.day_off}`, d.absent && `${__("Absent")}: ${d.absent}`].filter(Boolean).join(" · ");
			return `<button class="pb-dept" data-do="department" data-department="${esc(d.department)}" aria-pressed="${this.department === d.department}" data-tip="${esc(about)}" aria-label="${esc(about)}">
				<span>${esc(d.label)}</span><span style="width:${Math.max(percent(d.total, biggest), 6)}%">${parts_bar(parts, d.total, "", i)}</span>
				<span class="pb-num"><b>${d.at_work}</b> / ${d.total}</span></button>`;
		});
		return `<section class="pb-card pb-in" style="--n:1"><header><h3>${__("By Department")}</h3><button class="pb-link" data-do="report" data-report="KSA Presence by Department">${__("Open the Report")}</button></header>
			<div class="pb-rows">${rows.join("")}</div></section>`;
	}

	people(p) {
		const lists = { away: p.away, leaving: p.leaving };
		const names = { away: __("On Leave Now"), leaving: __("Leaving Within 14 Days") };
		const mine = (x) => this.department === null || x.department === this.department;
		const tabs = Object.keys(names).map((k) => `<button data-do="list" data-list="${k}" aria-pressed="${k === this.list}">${names[k]} <span class="pb-num">${lists[k].filter(mine).length}</span></button>`);
		const rows = lists[this.list].filter(mine);
		const chosen = this.department === null ? "" : `<button class="pb-btn" data-do="department" data-department="${esc(this.department)}">${icon("x", 14)}${esc((p.departments.find((d) => d.department === this.department) || {}).label)}</button>`;
		const cards = rows.map((x) => this.person(x));
		return `<section class="pb-card wide pb-in pb-people-card" style="--n:2"><header><h3>${__("Who and Until When")}</h3>${chosen}<div class="pb-seg">${tabs.join("")}</div></header>
			${cards.length ? `<div class="pb-people">${cards.join("")}</div>` : `<div class="pb-empty">${this.list === "away" ? __("Nobody is on leave.") : __("Nobody leaves in the next 14 days.")}</div>`}</section>`;
	}

	person(x) {
		const face = x.image ? `<img class="pb-face" src="${esc(x.image)}" alt="">` : `<span class="pb-face" aria-hidden="true">${letter(x.employee_name)}</span>`;
		const about = [x.leave_type, x.department_label].filter(Boolean).map(esc).join(" · ");
		let when = "";
		if (this.list === "leaving") when = `${days_text(x.in_days)}<small>${day(x.from_date)}</small>`;
		else if (x.back_on) when = `${x.in_days === 1 ? __("Back tomorrow") : __("Back in {0} days", [x.in_days])}<small>${day(x.back_on)}</small>`;
		const bar = this.list === "away" && x.days ? `<span class="pb-bar"><i style="--c:var(--away);--w:${percent(x.done, x.days)}%"></i></span>` : "";
		const tip = x.days ? `${x.employee_name}: ${frappe.datetime.str_to_user(x.from_date)} – ${frappe.datetime.str_to_user(x.to_date)} (${__("{0} days", [x.days])})` : "";
		return `<button class="pb-person" data-do="form" data-doctype="${x.leave ? "Leave Application" : "Employee"}" data-name="${esc(x.leave || x.employee)}" data-tip="${esc(tip)}">
			${face}<div><b>${esc(x.employee_name)}</b><span>${about}</span></div><strong>${when}</strong>${bar}</button>`;
	}

	next_days(p) {
		const { days, approved, waiting } = p.coming;
		const totals = days.map((_d, i) => approved[i] + waiting[i]);
		const top = Math.max(...totals, 1);
		const peak = totals.indexOf(Math.max(...totals));
		const bars = days.map((d, i) => {
			const tip = `${frappe.datetime.str_to_user(d)} · ${__("On Leave")}: ${approved[i]}${waiting[i] ? ` · ${__("Waiting for Approval")}: ${waiting[i]}` : ""}`;
			const column = (color, n) => (n ? `<i style="--c:var(--${color});--h:${(n / top) * 118}px;--i:${i}"></i>` : "");
			return `<button data-do="day" data-day="${d}" data-tip="${esc(tip)}" aria-label="${esc(tip)}">${i === peak && totals[i] ? `<span class="pb-num">${totals[i]}</span>` : ""}${column("rest", waiting[i])}${column("away", approved[i])}</button>`;
		});
		const legend = sum(waiting) ? `<ul class="pb-legend" style="display:flex;gap:16px;font-size:13px"><li><span class="pb-key" style="--c:var(--away)"></span>${__("Approved")}</li><li><span class="pb-key" style="--c:var(--rest)"></span>${__("Waiting for Approval")}</li></ul>` : "";
		return `<section class="pb-card wide pb-in" style="--n:3"><header><h3>${__("People on Leave in the Next 30 Days")}</h3>${legend}</header>
			${sum(totals) ? `<div class="pb-days">${bars.join("")}</div><div class="pb-axis pb-num"><bdi>${short_date(days[0])}</bdi><bdi>${short_date(days[10])}</bdi><bdi>${short_date(days[20])}</bdi><bdi>${short_date(days[29])}</bdi></div>` : `<div class="pb-empty">${__("No leave in the next 30 days.")}</div>`}</section>`;
	}

	// ----------------------------------------------------------------------------------- documents

	panel_residency() {
		const r = this.data.residency;
		const icons = { Iqama: "id-card", "Work Permit": "briefcase", "Medical Insurance": "heart-pulse", Passport: "book-open" };
		const cards = r.documents.map((d, n) => {
			const c = d.counts;
			const parts = [["bad", c.Expired], ["warn", c["Expires Soon"]], ["good", c.Valid], ["rest", c["No Date"]]];
			const total = sum(parts.map((x) => x[1]));
			return `<div class="pb-doc pb-in" style="--n:${n}"><p><span class="pb-ico" style="--c:var(--at-work)">${icon(icons[d.document], 19)}</span>${esc(d.label)}</p>
				${total ? parts_bar(parts, total, "thin", n) : '<span class="pb-bar thin" style="background:var(--track);border-radius:4px"></span>'}
				<ul>${key("bad", __("Expired"), c.Expired)}${key("warn", __("Within {0} Days", [d.days]), c["Expires Soon"])}${key("good", __("Valid"), c.Valid)}${c["No Date"] ? key("rest", __("No Date"), c["No Date"]) : ""}</ul></div>`;
		});
		const rows = r.rows.map((x, i) => {
			const over = x.days_left < 0;
			const left = over ? __("Expired {0} days ago", [-x.days_left]) : x.days_left === 0 ? __("Ends today") : __("{0} days left", [x.days_left]);
			const renew = r.can_renew ? `<button class="pb-btn" data-do="renew" data-at="${i}">${icon("refresh-cw", 14)}${__("Renew")}</button>` : "";
			const tone = x.urgent ? "bad" : "warn";
			return `<div class="pb-item"><span class="pb-ico" style="--c:var(--${tone})">${icon(icons[x.document], 18)}</span>
				<div><button data-do="form" data-doctype="Employee" data-name="${esc(x.employee)}"><b>${esc(x.employee_name)}</b></button><span>${esc(x.label)}${x.dependent ? ` · ${__("Family")}: ${esc(x.dependent)}` : ""} · ${day(x.expiry)}</span></div>
				<span class="pb-pill" style="--c:var(--${tone})">${left}</span>${renew}</div>`;
		});
		const missing = r.counts["No Date"];
		const note = missing ? `<div class="pb-note">${icon("file-pen-line", 18)}<span>${__("{0} documents have no expiry date yet, so nobody is warned about them.", [missing])}</span><button class="pb-btn" data-do="report" data-report="KSA Residency and Documents" data-show="No Date">${__("Show Them")}</button></div>` : "";
		return `${note}<div class="pb-docs">${cards.join("")}</div>
			<section class="pb-card pb-in" style="--n:4"><header><h3>${__("Renew These First")}</h3><button class="pb-link" data-do="report" data-report="KSA Residency and Documents" data-show="All">${__("Open the Report")}</button></header>
			${rows.length ? `<div class="pb-list">${rows.join("")}</div>` : `<div class="pb-empty">${__("Nothing to renew now.")}</div>`}</section>`;
	}

	// ----------------------------------------------------------------------------------- insurance

	panel_insurance() {
		const i = this.data.insurance;
		const total = i.employee + i.employer;
		const notes = [];
		if (!i.ready) notes.push([__("Choose which salary components are the basic salary and housing, and the contributions are calculated."), "settings", __("Open the Settings")]);
		else if (i.no_group) notes.push([__("{0} employees have no nationality group yet, so they are not counted.", [i.no_group]), "attention", __("Show Them")]);
		else if (i.not_ready) notes.push([__("{0} employees are not counted: a rate or a salary is missing.", [i.not_ready]), "attention", __("Show Them")]);
		if (i.differences) notes.push([__("{0} salary slips deduct another amount.", [i.differences]), "attention", __("Show Them")]);
		const note = notes.map(([text, to, label]) => `<div class="pb-note">${icon("shield", 18)}<span>${text}</span><button class="pb-btn" data-do="${to}">${label}</button></div>`).join("");
		const share = (n) => `${Math.round(percent(n, total))}%`;
		const biggest = Math.max(...i.departments.map((d) => d.employee + d.employer), 1);
		const rows = i.departments.filter((d) => d.employee + d.employer).map((d, at) => {
			const tip = `${d.label} · ${__("Employees")}: ${this.plain(d.employee)} · ${__("Company")}: ${this.plain(d.employer)}`;
			return `<div class="pb-dept" data-tip="${esc(tip)}" style="--end:104px"><span>${esc(d.label)}</span><span style="width:${percent(d.employee + d.employer, biggest)}%">${parts_bar([["at-work", d.employee], ["away", d.employer]], d.employee + d.employer, "", at)}</span><span class="pb-num"><b>${this.money(d.employee + d.employer)}</b></span></div>`;
		});
		const groups = i.groups.map((g) => `<div class="pb-item"><div><b>${esc(g.label)}</b><span>${__("{0} employees", [g.count])}</span></div><b class="pb-num">${this.money(g.amount)}</b></div>`);
		const entry = i.entry
			? `<button class="pb-btn" data-do="form" data-doctype="Journal Entry" data-name="${esc(i.entry)}">${icon("check", 15)}${__("Entry {0}", [esc(i.entry)])}</button>`
			: "";
		return `${note}<div class="pb-grid"><section class="pb-card pb-in" style="--n:0"><header><h3>${__("Month")} <bdi>${esc(i.month.slice(5, 7))}/${esc(i.month.slice(0, 4))}</bdi></h3>${entry}</header>
			<p class="pb-big" data-count="${total}" data-money="1"></p><p class="pb-muted" style="margin-bottom:14px">${__("to pay by {0}", [day(i.due)])} · ${__("{0} insured employees", [i.insured])}</p>
			${total ? parts_bar([["at-work", i.employee, percent(i.employee, total) > 14 ? share(i.employee) : ""], ["away", i.employer, percent(i.employer, total) > 14 ? share(i.employer) : ""]], total, "tall") : ""}
			<ul class="pb-legend" style="margin-top:14px">${key("at-work", __("From the employees"), this.money(i.employee, false))}${key("away", __("From the company"), this.money(i.employer, false))}</ul></section>
			<section class="pb-card pb-in" style="--n:1"><header><h3>${__("By Department")}</h3><button class="pb-link" data-do="insurance">${__("Open the Report")}</button></header>${rows.length ? `<div class="pb-rows">${rows.join("")}</div>` : `<div class="pb-empty">${__("Nothing calculated yet.")}</div>`}</section>
			<section class="pb-card wide pb-in" style="--n:2"><header><h3>${__("By Nationality Group")}</h3></header><div class="pb-list">${groups.join("")}</div></section></div>`;
	}

	plain(value) {
		return strip_html(this.money(value));
	}

	// ------------------------------------------------------------------------------------- tickets

	who(types) {
		return `<span class="pb-who" aria-hidden="true">${types.map((t) => icon("user", 17).replace("<svg", `<svg class="${{ Employee: "e", Spouse: "f", Child: "c" }[t]}"`)).join("")}</span>`;
	}

	panel_tickets() {
		const t = this.data.tickets;
		const with_him = (n) => (n > 1 ? __("With {0} of the family", [n - 1]) : __("Alone"));
		const ready = t.rows.map((x) => `<div class="pb-item"><span class="pb-ico" style="--c:var(--${x.people > 1 ? "family" : "at-work"})">${icon(x.people > 1 ? "users" : "user", 18)}</span>
			<div><button data-do="form" data-doctype="KSA Ticket Entitlement" data-name="${esc(x.name)}"><b>${esc(x.employee_name)}</b></button><span>${x.partly_used ? __("{0} tickets still waiting", [x.people]) : with_him(x.people)}${x.destination ? ` · ${esc(x.destination)}` : ""}${x.amount ? ` · ${this.money(x.amount)}` : ""}</span></div>
			<span class="${x.days_left <= 60 ? "pb-pill" : "pb-muted"}" style="--c:var(--warn);font-size:12.5px">${__("until {0}", [day(x.expiry)])}</span></div>`);
		const trips = t.trips.map((x) => `<div class="pb-item"><span class="pb-ico" style="--c:var(--family)">${icon("plane", 18)}</span>
			<div><button data-do="form" data-doctype="KSA Ticket Request" data-name="${esc(x.name)}"><b>${esc(x.employee_name)}</b> ${this.who(x.who)}</button><span>${esc(x.destination || "")} · ${day(x.from_date)}${x.to_date ? ` ← ${day(x.to_date)}` : ""}</span></div>
			<span class="pb-pill" style="--c:var(--${x.issued ? "good" : "warn"})">${esc(x.status)}</span><span class="pb-muted" style="font-size:12.5px">${x.in_days ? days_text(x.in_days) : __("today")}</span></div>`);
		const more = (all, shown) => (all > shown ? `<div class="pb-empty" style="padding:10px"><button class="pb-link" data-do="report" data-report="KSA Ticket Entitlements">${__("and {0} more", [all - shown])}</button></div>` : "");
		return `<div class="pb-grid"><section class="pb-card pb-in" style="--n:0"><header><h3>${__("Tickets Ready to Request")}</h3></header>
			<p class="pb-big"><span data-count="${t.people}"></span> <small class="pb-muted" style="font-size:15px;font-weight:500">${__("tickets for {0} employees", [t.ready])}</small></p>
			<p class="pb-muted" style="margin-bottom:14px">${__("Estimated cost")}: ${this.money(t.value)}${t.expiring ? ` · ${__("{0} expire within 60 days", [t.expiring])}` : ""}</p>
			${t.ready ? parts_bar([["at-work", t.alone, t.alone], ["family", t.family, t.family]], t.ready, "tall") : ""}
			<ul class="pb-legend" style="margin-top:14px">${key("at-work", __("The employee alone"), t.alone)}${key("family", __("The employee with family"), t.family)}</ul></section>
			<section class="pb-card pb-in" style="--n:1"><header><h3>${__("Next Trips")}</h3>
				${t.waiting ? `<button class="pb-pill" style="--c:var(--warn)" data-do="requests" data-status="Pending Approval">${__("{0} waiting for approval", [t.waiting])}</button>` : ""}
				${t.to_issue ? `<button class="pb-pill" style="--c:var(--at-work)" data-do="requests" data-status="Approved">${__("{0} to book", [t.to_issue])}</button>` : ""}</header>
				${trips.length ? `<div class="pb-list">${trips.join("")}</div>` : `<div class="pb-empty">${__("No trips planned.")}</div>`}</section>
			<section class="pb-card wide pb-in" style="--n:2"><header><h3>${__("Who Has a Ticket and Has Not Asked for It")}</h3><button class="pb-link" data-do="report" data-report="KSA Ticket Entitlements">${__("Open the Report")}</button></header>
				${ready.length ? `<div class="pb-list">${ready.join("")}</div>${more(t.ready, ready.length)}` : `<div class="pb-empty">${__("Nobody has a ticket waiting.")}</div>`}</section></div>`;
	}

	// -------------------------------------------------------------------------------------- events

	report(name, options = {}) {
		frappe.route_options = { company: this.company, ...options };
		frappe.set_route("query-report", name);
	}

	insurance_report(options = {}) {
		const { month } = this.data.insurance;
		this.report("KSA Social Insurance", { month: String(Number(month.slice(5, 7))), year: Number(month.slice(0, 4)), ...options });
	}

	change(event) {
		const { filter } = event.target.dataset;
		if (!filter || (filter === "date" && !event.target.value)) return;
		this[filter] = event.target.value;
		if (filter === "company") this.department = null;
		this.load();
	}

	point(event) {
		const el = event.target.closest("[data-tip]");
		if (!el || !el.dataset.tip) return (this.tip.style.opacity = 0);
		const at = el.getBoundingClientRect();
		this.tip.textContent = el.dataset.tip;
		this.tip.style.opacity = 1;
		const { width, height } = this.tip.getBoundingClientRect();
		const x = Math.min(Math.max(at.left + at.width / 2 - width / 2, 8), window.innerWidth - width - 8);
		this.tip.style.left = `${x}px`;
		this.tip.style.top = `${at.top - height - 8 < 8 ? at.bottom + 8 : at.top - height - 8}px`;
	}

	click(event) {
		const el = event.target.closest("[data-do]");
		if (!el) return;
		const { dataset: at } = el;
		const run = {
			refresh: () => this.load({ fresh: 1 }),
			today: () => {
				this.date = null;
				this.load();
			},
			topic: () => {
				if (this.topic === at.topic) return;
				this.topic = at.topic;
				this.box.querySelectorAll("[data-topic]").forEach((x) => x.setAttribute("aria-selected", x === el));
				this.draw_panel(true);
			},
			day: () => {
				this.date = at.day;
				this.load();
			},
			department: () => {
				this.department = this.department === at.department ? null : at.department;
				this.box.querySelectorAll(".pb-dept[data-department]").forEach((x) => x.setAttribute("aria-pressed", x.dataset.department === this.department));
				this.redraw_people();
			},
			list: () => {
				this.list = at.list;
				this.redraw_people();
			},
			form: () => frappe.set_route("Form", at.doctype, at.name),
			renew: () => {
				const { employee, document, dependent } = this.data.residency.rows[Number(at.at)];
				frappe.new_doc("KSA Document Renewal", { employee, document, dependent: dependent || "" });
			},
			report: () => this.report(at.report, at.show ? { show: at.show } : at.report === "KSA Presence by Department" ? { date: this.data.date, ...(this.department ? { department: this.department } : {}) } : {}),
			insurance: () => this.insurance_report(),
			attention: () => this.insurance_report({ only_attention: 1 }),
			settings: () => frappe.set_route("Form", "KSA HR Settings"),
			requests: () => frappe.set_route("List", "KSA Ticket Request", { status: at.status }),
		};
		run[at.do]();
	}

	redraw_people() {
		const old = this.box.querySelector(".pb-people-card");
		const holder = document.createElement("div");
		holder.innerHTML = this.people(this.data.presence);
		const card = holder.firstElementChild;
		card.classList.remove("pb-in");
		old.replaceWith(card);
		this.arrive(card, true);
	}
};
