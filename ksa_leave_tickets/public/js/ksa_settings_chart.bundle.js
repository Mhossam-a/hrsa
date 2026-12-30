// The flow chart of KSA HR Settings: the contract, the six paths it starts, and the chosen path as boxes,
// questions and arrows. The boxes come from settings_chart.py with the values that are set now. They are
// ordinary HTML, so the text wraps by itself, and the lines are drawn after them from where they stand.
import { icon } from "./my_page/icons.js";

frappe.provide("ksa_hr");

const esc = (text) => frappe.utils.escape_html(String(text == null ? "" : text));
const ICONS = { leave: "tree-palm", other: "stethoscope", salary: "banknote", tickets: "plane", leaving: "hand-coins", alerts: "bell" };

// open(place): what a press on a box opens. A redraw keeps the path that was open.
ksa_hr.settings_chart = (wrapper, data, open) => {
	const chart = wrapper.ksa_chart || (wrapper.ksa_chart = new Chart(wrapper));
	chart.show(data, open);
};

class Chart {
	constructor(wrapper) {
		const style = document.createElement("style");
		style.textContent = STYLE;
		this.box = document.createElement("div");
		this.box.className = "kc";
		wrapper.replaceChildren(style, this.box);
		this.box.onclick = (e) => this.press(e);
		// also when the tab is opened: until then nothing has a size
		new ResizeObserver(() => this.wire()).observe(this.box);
	}

	show(data, open) {
		this.data = data;
		this.open = open;
		if (!data.paths.some((p) => p.name === this.name)) this.name = data.paths[0].name;
		this.draw();
	}

	draw() {
		const { start, paths } = this.data;
		const path = paths.find((p) => p.name === this.name);
		this.places = [];
		this.box.innerHTML = `
			<div class="kc-how">
				<span>${__("Press any box to open its setting.")}</span>
				<span><i class="kc-key"></i>${__("Step")}</span>
				<span><i class="kc-key ask"></i>${__("Question")}</span>
				<span><i class="kc-key bad"></i>${__("Missing")}</span>
			</div>
			<div class="kc-map">
				<svg class="kc-lines" aria-hidden="true"></svg>
				<div class="kc-start">${this.button("kc-box", start, `${icon("file-signature", 20)}<b>${esc(start.title)}</b><span>${esc(start.text)}</span>`)}</div>
				<div class="kc-paths">${paths.map((p) => this.tile(p)).join("")}</div>
				<div class="kc-flow ${path.missing ? "has-notes" : ""}">${path.boxes.map((b) => this.row(b)).join("")}</div>
			</div>
			<button type="button" class="kc-guide" data-guide="${path.topic}">${icon("book-open", 16)}${__("Explain {0} step by step", [esc(path.title)])}</button>`;
		this.fresh = true;
		this.wire();
	}

	tile(p) {
		const state = p.missing ? __("{0} missing", [p.missing]) : __("Nothing missing");
		return `<button type="button" class="kc-path" data-path="${p.name}" aria-pressed="${p.name === this.name}">
			${icon(ICONS[p.name], 20)}<b>${esc(p.title)}</b><em class="${p.missing ? "bad" : "good"}">${state}</em></button>`;
	}

	button(kind, place, html) {
		if (!place.field && !place.route) return `<div class="${kind}">${html}</div>`;
		return `<button type="button" class="${kind}" data-place="${this.places.push(place) - 1}">${html}</button>`;
	}

	row(b) {
		const note = b.missing.length
			? `<div class="kc-note"><strong>${__("Missing")}</strong>${b.missing.map((m) => this.button("kc-fix", m, esc(m.text))).join("")}</div>`
			: "";
		const title = `<b>${esc(b.title)}</b>`;
		if (b.kind !== "ask")
			return `<div class="kc-row" data-kind="${b.kind}">${this.button("kc-box", b, `${title}${b.text ? `<span>${esc(b.text)}</span>` : ""}`)}${note}</div>`;
		const answer = (word, text, kind) => this.button(`kc-box kc-answer ${kind}`, b, `<em>${word}</em><span>${esc(text)}</span>`);
		return `<div class="kc-row" data-kind="ask">${this.button("kc-ask", b, `<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="M50 1 99 50 50 99 1 50Z"/></svg>${title}`)}${note}</div>
			<div class="kc-answers">${answer(__("Yes"), b.yes, "yes")}${answer(__("No"), b.no, "no")}</div>`;
	}

	press(e) {
		const on = e.target.closest("[data-path], [data-place], [data-guide]");
		if (!on) return;
		const { path, place, guide } = on.dataset;
		if (guide) return frappe.set_route("ksa-settings-guide", guide);
		if (place) return this.open(this.places[place]);
		this.name = path;
		this.draw();
		this.box.querySelector(`[data-path="${path}"]`).focus({ preventScroll: true });
	}

	// ---- the lines
	wire() {
		const map = this.box.querySelector(".kc-map");
		if (!map || !map.offsetWidth) return;
		const from = map.getBoundingClientRect();
		const at = (el) => {
			const r = el.getBoundingClientRect();
			return { x: r.left + r.width / 2 - from.left, top: r.top - from.top, end: r.bottom - from.top, y: r.top + r.height / 2 - from.top, w: r.width, left: r.left - from.left, right: r.right - from.left };
		};
		const lines = [];
		const add = (points, kind = "") => lines.push({ points, kind });
		// down from one place and into the top of another, through the middle of the gap
		const down = (x, y, to, kind) => {
			const middle = y + Math.min((to.top - y) / 2, 16);
			add(Math.abs(x - to.x) < 2 ? [[x, y], [x, to.top]] : [[x, y], [x, middle], [to.x, middle], [to.x, to.top]], kind);
		};

		const start = at(map.querySelector(".kc-start > *"));
		const tiles = [...map.querySelectorAll(".kc-path")].map((el) => ({ ...at(el), chosen: el.getAttribute("aria-pressed") === "true" }));
		const one_row = tiles.every((t) => Math.abs(t.top - tiles[0].top) < 4);
		const flow = [...map.querySelectorAll(".kc-flow > *")];
		if (one_row) tiles.sort((a, b) => a.chosen - b.chosen).forEach((t) => down(start.x, start.end, t, t.chosen ? "" : "quiet"));
		else down(start.x, start.end, { x: start.x, top: Math.min(...tiles.map((t) => t.top)) });

		let last = null; // where the next arrow starts: one place, or the two answers
		for (const row of flow) {
			if (row.matches(".kc-answers")) {
				const answers = [...row.children].map(at);
				for (const a of answers) {
					const side = a.x < last.x ? last.left : last.right;
					const reaches = last.corner && Math.abs(a.x - last.x) > last.w / 2 + 10;
					if (reaches) add([[side, last.y], [a.x, last.y], [a.x, a.top]]);
					else down(last.x, last.end, a);
				}
				last = { answers };
				continue;
			}
			const main = at(row.firstElementChild);
			const note = row.querySelector(".kc-note");
			if (last && last.answers) last.answers.forEach((a) => down(a.x, a.end, main));
			else if (last) down(last.x, last.end, main);
			else {
				const chosen = one_row ? tiles.find((t) => t.chosen) : { x: main.x, end: Math.max(...tiles.map((t) => t.end)) };
				down(chosen.x, chosen.end, main);
			}
			last = { ...main, corner: row.dataset.kind === "ask" };
			if (!note) continue;
			const n = at(note);
			if (n.top > main.end - 2) Object.assign(last, { end: n.end, corner: false }); // under its box on a narrow screen
			else {
				const after = n.x > main.x;
				const edge = after ? (last.corner ? main.x + main.w / 4 : main.right) : last.corner ? main.x - main.w / 4 : main.left;
				const y = last.corner ? (main.top + main.y) / 2 : main.y;
				add([[edge, y], [after ? n.left : n.right, y]], "warn");
			}
		}
		this.draw_lines(map, lines);
	}

	draw_lines(map, lines) {
		const svg = map.querySelector(".kc-lines");
		svg.setAttribute("viewBox", `0 0 ${map.offsetWidth} ${map.offsetHeight}`);
		svg.innerHTML = lines
			.map(({ points, kind }, i) => {
				const [x, y] = points[points.length - 1];
				const head = kind === "warn" ? "" : `<path class="kc-head" d="M${x - 5} ${y - 7}h10L${x} ${y}Z"/>`;
				return `<g class="${kind}" style="--i:${Math.max(i - 5, 0)}"><path pathLength="1" d="${rounded(points, kind === "warn" ? 0 : 6)}"/>${head}</g>`;
			})
			.join("");
		svg.classList.toggle("kc-play", this.fresh);
		this.fresh = false;
	}
}

// a line through the points, with round corners, that stops short of the arrow head
function rounded(points, head) {
	const step = ([x, y], [to_x, to_y], by) => {
		const far = Math.hypot(to_x - x, to_y - y) || 1;
		const part = Math.min(by, far / 2) / far;
		return [x + (to_x - x) * part, y + (to_y - y) * part];
	};
	const last = points.length - 1;
	let d = `M${points[0]}`;
	for (let i = 1; i < last; i++) d += `L${step(points[i], points[i - 1], 9)}Q${points[i]} ${step(points[i], points[i + 1], 9)}`;
	return `${d}L${points[last][0]} ${points[last][1] - head}`;
}

const STYLE = `
.kc { --accent: #257de0; --bad: #b45309; --good: #15803d; --line: color-mix(in srgb, var(--text-color) 36%, var(--card-bg)); --edge: color-mix(in srgb, var(--text-color) 20%, transparent);
	container-type: inline-size; color: var(--text-color); font-size: 14px; line-height: 1.55; padding: 4px 0 28px; }
[data-theme=dark] .kc { --accent: #5aa5f5; --bad: #eba94a; --good: #4cc276; }
.kc * { box-sizing: border-box; }
.kc h3, .kc p { margin: 0; }
.kc button { font: inherit; color: inherit; text-align: center; cursor: pointer; }
.kc :focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.kc-how { display: flex; flex-wrap: wrap; gap: 6px 20px; justify-content: center; color: var(--text-muted); font-size: 13px; margin-bottom: 18px; }
.kc-how span { display: inline-flex; align-items: center; gap: 7px; }
.kc-key { width: 18px; height: 12px; border: 1.5px solid var(--accent); border-radius: 3px; }
.kc-key.ask { width: 12px; transform: rotate(45deg) scale(.9); border-radius: 1px; }
.kc-key.bad { border-color: var(--bad); background: color-mix(in srgb, var(--bad) 18%, transparent); }

.kc-map { position: relative; }
.kc-lines { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
.kc-lines path { fill: none; stroke: var(--line); stroke-width: 1.75; }
.kc-lines .kc-head { fill: var(--accent); stroke: none; }
.kc-lines g path:first-child { stroke: var(--accent); }
.kc-lines .quiet path:first-child { stroke: var(--line); stroke-width: 1.25; }
.kc-lines .quiet .kc-head { fill: var(--line); }
.kc-lines .warn path:first-child { stroke: var(--bad); stroke-dasharray: none; }

.kc-start { display: grid; justify-items: center; margin-bottom: 38px; }
.kc-box { position: relative; display: grid; gap: 1px; justify-items: center; width: 100%; max-width: 400px; padding: 11px 16px 12px; border: 1px solid var(--edge);
	border-radius: 10px; background: var(--card-bg); text-align: center; }
.kc-box b, .kc-ask b, .kc-path b { font-weight: 600; }
.kc-box > span { color: var(--text-muted); font-size: 13.5px; text-wrap: pretty; white-space: pre-line; }
.kc-start svg, .kc-path svg { color: var(--accent); }
.kc button.kc-box, .kc button.kc-path, .kc button.kc-fix { transition: border-color .15s, background-color .15s; }
.kc button.kc-box:hover { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 6%, var(--card-bg)); }

.kc-paths { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 10px; }
.kc-path { position: relative; display: grid; gap: 3px; justify-items: center; align-content: start; padding: 12px 6px; border: 1px solid var(--edge); border-radius: 10px; background: var(--card-bg); line-height: 1.4; }
.kc-path em { font-style: normal; font-size: 12.5px; font-weight: 500; }
.kc em.bad { color: var(--bad); }
.kc em.good { color: var(--good); }
.kc-path:hover { border-color: var(--accent); }
.kc-path[aria-pressed=true] { border-color: var(--accent); box-shadow: inset 0 0 0 1px var(--accent); background: color-mix(in srgb, var(--accent) 9%, var(--card-bg)); }

.kc-flow { display: grid; gap: 36px; padding-top: 46px; }
.kc-row { display: grid; justify-items: center; align-items: center; gap: 12px; }
.kc-row[data-kind=end] .kc-box { border-radius: 99px; border-color: var(--accent); background: color-mix(in srgb, var(--accent) 12%, var(--card-bg)); padding-inline: 28px; }
.kc-ask { position: relative; display: grid; place-items: center; width: 264px; max-width: 78%; min-height: 104px; padding: 26px 50px; border: 0; background: none; line-height: 1.4; }
.kc-ask svg { position: absolute; inset: 0; width: 100%; height: 100%; }
.kc-ask path { fill: color-mix(in srgb, var(--accent) 9%, var(--card-bg)); stroke: var(--accent); stroke-width: 1.5; vector-effect: non-scaling-stroke; transition: fill .15s; }
.kc button.kc-ask:hover path { fill: color-mix(in srgb, var(--accent) 18%, var(--card-bg)); }
.kc-ask b { position: relative; text-wrap: balance; }
.kc-answers { display: grid; justify-self: center; width: 100%; max-width: 720px; }
.kc .kc-flow .kc-answers { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 44px; margin-top: -8px; }
.kc-answer { align-content: center; max-width: none; padding-top: 18px; }
.kc-answer em { position: absolute; top: 0; inset-inline-start: 50%; transform: translate(-50%, -50%); font-style: normal; font-size: 12.5px; font-weight: 600; line-height: 1; padding: 5px 12px; border-radius: 99px; background: var(--accent); color: #fff; }
[dir=rtl] .kc-answer em { transform: translate(50%, -50%); }
[data-theme=dark] .kc-answer em { color: #0d1722; }

.kc-note { display: grid; gap: 5px; width: 100%; max-width: 400px; padding: 10px 12px; border: 1px solid color-mix(in srgb, var(--bad) 55%, transparent); border-radius: 10px; background: color-mix(in srgb, var(--bad) 9%, var(--card-bg)); font-size: 13px; }
.kc-note strong { color: var(--bad); font-weight: 600; }
.kc .kc-fix { display: block; border: 0; background: none; padding: 0; text-align: start; text-decoration: underline; text-decoration-color: color-mix(in srgb, var(--bad) 60%, transparent); text-underline-offset: 3px; overflow-wrap: anywhere; }
.kc .kc-fix:hover { color: var(--bad); }

.kc .kc-guide { display: flex; align-items: center; gap: 7px; margin: 26px auto 0; border: 0; background: none; padding: 6px 10px; border-radius: 8px; color: var(--accent); font-size: 13.5px; }
.kc .kc-guide:hover { background: color-mix(in srgb, var(--accent) 9%, transparent); }

/* room beside the path: what is missing hangs next to its box */
@container (min-width: 700px) {
	.kc-flow.has-notes { padding-inline-end: 236px; }
	.kc-row:has(.kc-note) { grid-template-columns: minmax(0, 1fr) 216px; gap: 20px; margin-inline-end: -236px; }
}
@container (max-width: 699px) {
	.kc-paths { grid-template-columns: repeat(3, minmax(0, 1fr)); }
	.kc-flow { padding-top: 36px; }
}
@container (max-width: 520px) {
	.kc-paths { grid-template-columns: repeat(2, minmax(0, 1fr)); }
	.kc .kc-flow .kc-answers { gap: 12px; }
	.kc-answer { padding-inline: 9px; }
	.kc-ask { max-width: 100%; }
}

@media (prefers-reduced-motion: no-preference) {
	.kc-play g path:first-child { stroke-dasharray: 1; animation: kc-line .35s calc(var(--i) * 70ms) ease-out backwards; }
	.kc-play .kc-head { animation: kc-head .15s calc(var(--i) * 70ms + .3s) backwards; }
}
@keyframes kc-line { from { stroke-dashoffset: 1; } }
@keyframes kc-head { from { opacity: 0; } }
`;
