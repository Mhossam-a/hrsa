// Settings Guide: a tab for each topic. A topic opens with its short version, then a card for each
// section that opens on a click. Links and the page's address open the right tab and section.
import { icon } from "./my_page/icons.js";
import { has_margins } from "./my_page/page.js";
import { Player, PLAYER_STYLE } from "./settings_guide/player.js";

const esc = (text) => frappe.utils.escape_html(String(text == null ? "" : text));
const WORDS = {
	ar: { find: "دوّر في الدليل", none: "مفيش حاجة بالكلمة دي. جرّب كلمة تانية.", other: "English", all: "افتح الكل", fold: "اقفل الكل" },
	en: { find: "Search the guide", none: "Nothing found. Try another word.", other: "العربية", all: "Open all", fold: "Close all" },
};
// Arabic is typed with and without its marks and hamzas
const plain = (text) =>
	text
		.toLowerCase()
		.replace(/[\u064b-\u0652\u0640]/g, "")
		.replace(/[أإآ]/g, "ا")
		.replace(/ة/g, "ه")
		.replace(/ى/g, "ي");

frappe.ksa_settings_guide = class SettingsGuide {
	constructor(page) {
		this.page = page;
		const style = document.createElement("style");
		style.textContent = STYLE + PLAYER_STYLE;
		this.box = document.createElement("div");
		this.box.className = has_margins(page) ? "kg" : "kg kg-flush";
		page.main[0].append(style, this.box);
		this.box.onclick = (e) => this.click(e);
		this.box.oninput = (e) => e.target.matches(".kg-find input") && this.search(e.target.value);
		this.box.onkeydown = (e) => this.keys(e);
		this.other = page.set_secondary_action("", () => this.load(this.lang === "ar" ? "en" : "ar"));
		page.add_inner_button(__("KSA HR Settings"), () => frappe.set_route("Form", "KSA HR Settings"));
		this.load((frappe.boot.lang || "").startsWith("ar") ? "ar" : "en");
	}

	async load(lang) {
		const { message } = await frappe.call({ method: "ksa_leave_tickets.guide.get_guide", args: { lang }, freeze: true });
		const open = this.topic;
		this.lang = message.lang;
		this.words = WORDS[this.lang];
		this.other.text(this.words.other);
		this.box.dir = this.lang === "ar" ? "rtl" : "ltr";
		this.box.lang = this.lang;
		this.box.innerHTML = `
			<div class="kg-top">
				<label class="kg-find">${icon("search", 16)}<input type="search" placeholder="${esc(this.words.find)}" aria-label="${esc(this.words.find)}"></label>
				<div class="kg-tabs" role="tablist">${message.topics
					.map((t) => `<button role="tab" id="kg-tab-${t.name}" aria-controls="kg-${t.name}" data-topic="${t.name}">${icon(t.icon, 17)}<span>${t.title}</span></button>`)
					.join("")}</div>
			</div>
			<p class="kg-none" hidden>${esc(this.words.none)}</p>
			${message.topics.map((t) => `<section role="tabpanel" id="kg-${t.name}" aria-labelledby="kg-tab-${t.name}" data-topic="${t.name}"></section>`).join("")}`;
		for (const topic of message.topics) this.build(this.panel(topic.name), topic);
		this.show(open || message.topics[0].name);
		this.follow_route();
	}

	panel(name) {
		return this.box.querySelector(`section[data-topic="${CSS.escape(name)}"]`);
	}

	// the text of a topic comes flat: what is before the first heading is the summary, and each
	// heading with what follows is a card
	build(panel, topic) {
		const from = document.createElement("div");
		from.innerHTML = topic.html;
		const lead = document.createElement("div");
		lead.className = "kg-lead";
		panel.innerHTML = `<h2>${icon(topic.icon, 22)}<span>${topic.title}</span></h2>`;
		panel.append(lead);
		let into = lead;
		let anchors = [];
		for (const node of [...from.childNodes]) {
			const anchor = node.nodeType === 1 && node.matches("p, a") && !node.textContent.trim() && (node.id ? node : node.querySelector("a[id]"));
			if (anchor) {
				anchors.push(anchor.id);
				continue;
			}
			if (node.nodeName === "H2") {
				const card = document.createElement("details");
				card.innerHTML = `<summary><span>${node.innerHTML}</span>${icon("chevron-right", 18)}</summary><div class="kg-text"></div>`;
				panel.append(card);
				into = card.lastElementChild;
				card.dataset.anchors = anchors.join(" ");
				anchors = [];
				continue;
			}
			if (anchors.length && node.nodeType === 1) {
				node.dataset.anchors = anchors.join(" ");
				anchors = [];
			}
			into.append(node);
		}
		for (const table of panel.querySelectorAll("table")) {
			const wrap = document.createElement("div");
			wrap.className = "kg-table";
			table.replaceWith(wrap);
			wrap.append(table);
		}
		for (const link of panel.querySelectorAll('a[href^="http"]')) Object.assign(link, { target: "_blank", rel: "noopener" });
		for (const demo of topic.demos) {
			const { box } = new Player(demo, this.lang);
			const card = demo.section && panel.querySelector(`details[data-anchors~="${demo.section}"] > .kg-text`);
			if (card) card.prepend(box);
			else lead.after(box);
		}
		const cards = [...panel.querySelectorAll("details")];
		if (cards.length > 2) {
			const all = document.createElement("button");
			all.className = "kg-all";
			all.textContent = this.words.all;
			cards[0].before(all);
		}
		if (cards.length) cards[0].open = true;
	}

	show(name) {
		this.topic = name;
		for (const tab of this.box.querySelectorAll("[role=tab]")) {
			const on = tab.dataset.topic === name;
			tab.setAttribute("aria-selected", on);
			tab.tabIndex = on ? 0 : -1;
			if (on) this.bring(tab);
		}
		for (const panel of this.box.querySelectorAll("section")) panel.hidden = panel.dataset.topic !== name;
	}

	// only the row of tabs moves, never the page
	bring(tab) {
		const row = tab.parentElement;
		const a = tab.getBoundingClientRect();
		const b = row.getBoundingClientRect();
		if (a.left < b.left || a.right > b.right) row.scrollBy({ left: a.left + a.width / 2 - b.left - b.width / 2 });
	}

	clear_search() {
		const input = this.box.querySelector(".kg-find input");
		if (input.value) {
			input.value = "";
			this.search("");
		}
	}

	click(e) {
		const tab = e.target.closest("[role=tab]");
		if (tab) {
			this.clear_search();
			return this.show(tab.dataset.topic);
		}
		if (e.target.closest(".kg-all")) {
			const cards = [...this.panel(this.topic).querySelectorAll("details")];
			const open = cards.some((card) => !card.open);
			for (const card of cards) card.open = open;
			e.target.textContent = open ? this.words.fold : this.words.all;
			return;
		}
		// a link inside the guide opens its section. The desk would take it for an address of its own
		const link = e.target.closest("a[href^='#']");
		if (link) {
			e.preventDefault();
			e.stopPropagation();
			this.clear_search();
			this.go(link.getAttribute("href").slice(1));
		}
	}

	keys(e) {
		if (!e.target.matches("[role=tab]") || !["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
		const tabs = [...this.box.querySelectorAll("[role=tab]")];
		const step = (e.key === "ArrowRight") === (this.box.dir === "ltr") ? 1 : -1;
		const at = e.key === "Home" ? 0 : e.key === "End" ? tabs.length - 1 : (tabs.indexOf(e.target) + step + tabs.length) % tabs.length;
		e.preventDefault();
		this.show(tabs[at].dataset.topic);
		tabs[at].focus();
	}

	follow_route() {
		const to = frappe.get_route()[1];
		if (to && to !== this.followed && this.box.querySelector("section")) {
			this.followed = to;
			this.go(to);
		}
	}

	go(id) {
		const place = this.box.querySelector(`[data-anchors~="${CSS.escape(id)}"]`);
		const panel = place ? place.closest("section") : this.panel(id);
		if (!panel) return;
		this.show(panel.dataset.topic);
		const card = place && place.closest("details");
		if (card) card.open = true;
		// v15 scrolls the window and v16 a panel inside it; the browser finds the right one
		setTimeout(() => (place || this.box).scrollIntoView({ behavior: "smooth", block: "start" }), 60);
	}

	search(text) {
		// "الاقامة" finds "إقامات الموظفين" too
		const words = plain(text)
			.split(/\s+/)
			.map((word) => word.replace(/^ال(?=.{3})/, ""))
			.filter(Boolean);
		const none = this.box.querySelector(".kg-none");
		this.box.classList.toggle("kg-searching", Boolean(words.length));
		if (!words.length) {
			none.hidden = true;
			for (const card of this.box.querySelectorAll("details")) card.hidden = false;
			return this.show(this.topic);
		}
		let found = 0;
		for (const panel of this.box.querySelectorAll("section")) {
			let here = 0;
			for (const card of panel.querySelectorAll("details")) {
				card.words = card.words || plain(card.textContent);
				card.hidden = !words.every((word) => card.words.includes(word));
				if (!card.hidden) {
					here++;
					card.open = false;
				}
			}
			panel.hidden = !here;
			found += here;
		}
		none.hidden = Boolean(found);
	}
};

const STYLE = `
.kg { --blue: #257de0; --line: var(--border-color); --soft: color-mix(in srgb, var(--text-color) 6%, transparent);
	max-width: 940px; margin: 0 auto; padding: 2px 2px 60px; color: var(--text-color); font-size: 14.5px; line-height: 1.75; text-align: start; }
[data-theme=dark] .kg { --blue: #5aa5f5; }
.kg.kg-flush { padding-inline: 15px; } /* v16 leaves the margins to the page */
.kg * { box-sizing: border-box; }
.kg button { font: inherit; color: inherit; background: none; border: 0; padding: 0; cursor: pointer; }
.kg [hidden] { display: none !important; }
.kg button:focus-visible, .kg summary:focus-visible, .kg a:focus-visible { outline: 2px solid var(--blue); outline-offset: 2px; border-radius: 8px; }
.kg-top { display: grid; gap: 12px; margin-bottom: 22px; }
.kg-find { display: flex; align-items: center; gap: 9px; margin: 0; padding: 0 13px; height: 40px; border-radius: 11px; background: var(--control-bg); color: var(--text-muted); font-weight: 400; }
.kg-find:focus-within { outline: 2px solid var(--blue); }
.kg-find input { flex: 1; min-width: 0; border: 0; outline: 0; background: none; font: inherit; color: var(--text-color); }
.kg-tabs { display: flex; flex-wrap: wrap; gap: 6px; }
.kg .kg-tabs button { display: inline-flex; align-items: center; gap: 7px; height: 36px; padding: 0 13px; border-radius: 18px; border: 1px solid var(--line); background: var(--card-bg); font-size: 13.5px; font-weight: 500; white-space: nowrap; transition: background .15s, border-color .15s; }
.kg .kg-tabs svg { color: var(--text-muted); flex: none; }
.kg .kg-tabs button:hover { background: var(--soft); }
.kg .kg-tabs button[aria-selected=true] { background: color-mix(in srgb, var(--blue) 13%, transparent); border-color: color-mix(in srgb, var(--blue) 45%, transparent); }
.kg .kg-tabs button[aria-selected=true] svg { color: var(--blue); }
.kg section > h2 { display: flex; align-items: center; gap: 11px; font-size: 22px; font-weight: 600; margin: 0 0 12px; line-height: 1.4; }
.kg section > h2 svg { color: var(--blue); flex: none; }
.kg-lead { border-radius: 14px; background: color-mix(in srgb, var(--blue) 8%, transparent); padding: 16px 20px; margin-bottom: 10px; }
.kg-lead > :last-child { margin-bottom: 0; }
.kg-lead > p:first-child { margin-bottom: 6px; }
.kg .kg-all { display: block; margin-inline-start: auto; margin-bottom: 8px; padding: 3px 4px; font-size: 13px; font-weight: 500; color: var(--blue); }
.kg details { border: 1px solid var(--line); border-radius: 14px; background: var(--card-bg); margin-bottom: 9px; scroll-margin-top: 110px; }
.kg [data-anchors] { scroll-margin-top: 110px; }
.kg summary { display: flex; align-items: center; gap: 12px; padding: 13px 18px; font-size: 15.5px; font-weight: 600; cursor: pointer; list-style: none; border-radius: 14px; }
.kg summary::-webkit-details-marker { display: none; }
.kg summary:hover { background: var(--soft); }
.kg summary span { flex: 1; }
.kg summary svg { color: var(--text-muted); flex: none; transition: transform .2s; }
.kg[dir=rtl] summary svg { transform: scaleX(-1); }
.kg details[open] > summary svg { transform: rotate(90deg); }
.kg-text { padding: 2px 18px 16px; }
.kg-text > :last-child { margin-bottom: 0; }
.kg h3 { font-size: 15px; font-weight: 600; margin: 22px 0 8px; }
.kg ul, .kg ol { padding-inline-start: 1.5em; padding-inline-end: 0; margin-bottom: 12px; }
.kg li { margin-bottom: 4px; }
.kg p { margin-bottom: 11px; }
.kg a[href] { color: var(--blue); }
.kg-table { overflow-x: auto; margin: 4px 0 14px; border: 1px solid var(--line); border-radius: 11px; }
.kg-table table { width: 100%; margin: 0; border: 0; font-size: 13.5px; }
.kg-table th, .kg-table td { text-align: start; vertical-align: top; padding: 9px 13px; border: 0; border-top: 1px solid var(--line); min-width: 92px; }
.kg-table thead th { border-top: 0; background: var(--soft); font-weight: 500; color: var(--text-muted); }
.kg code { direction: ltr; unicode-bidi: isolate; background: var(--soft); color: inherit; padding: 2px 6px; border-radius: 5px; font-size: .9em; overflow-wrap: anywhere; }
.kg blockquote { border-inline-start: 3px solid #d59a1d; border-inline-end: 0; border-radius: 8px; background: color-mix(in srgb, #d59a1d 11%, transparent); padding: 11px 15px; margin: 14px 0; color: inherit; font-size: inherit; }
.kg blockquote > :last-child { margin: 0; }
.kg-none { text-align: center; padding: 40px 0; color: var(--text-muted); }
.kg-searching .kg-lead, .kg-searching .kg-all { display: none; }
.kg-searching section { margin-bottom: 26px; }
.kg-searching [role=tab][aria-selected=true] { background: var(--card-bg) !important; border-color: var(--line) !important; }
@media (max-width: 767px) {
	.kg-tabs { flex-wrap: nowrap; overflow-x: auto; margin: 0 -15px; padding: 2px 15px 6px; scrollbar-width: none; }
	.kg summary { padding: 12px 14px; }
	.kg-text { padding: 2px 14px 14px; }
}
@media (prefers-reduced-motion: reduce) { .kg * { transition: none !important; } }
`;
