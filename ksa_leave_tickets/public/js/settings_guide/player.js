// The animations of the settings guide: a small screen that fills in by itself, with a caption for
// each step. What happens is data (guide/demos.py); this file draws a step and moves through time.
//
// A step is drawn from the start each time: the screen as the steps before it left it, then a list of
// [time, change]. So any step can be opened directly, and pausing only stops the clock.
import { icon } from "../my_page/icons.js";

const esc = (text) => frappe.utils.escape_html(String(text == null ? "" : text));
// Play and pause from Lucide (https://lucide.dev), ISC License
const draw_icon = (paths, size) =>
	`<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="currentColor" stroke="currentColor" stroke-width="2" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`;
const PLAY = '<path d="M5 5a2 2 0 0 1 3.008-1.728l11.997 6.998a2 2 0 0 1 .003 3.458l-12 7A2 2 0 0 1 5 19z"/>';
const PAUSE = '<rect x="14" y="4" width="4" height="16" rx="1"/><rect x="6" y="4" width="4" height="16" rx="1"/>';

const WORDS = {
	ar: { watch: "شوفها خطوة خطوة", steps: (n, s) => `${n} خطوات · ${s} ثانية`, play: "تشغيل", pause: "إيقاف", next: "الخطوة الجاية", back: "الخطوة اللي قبلها", again: "من الأول", close: "إغلاق", step: (n) => `الخطوة ${n}`, of: (n, all) => `${n} من ${all}`, note: "مثال توضيحي، مش بيانات من نظامك" },
	en: { watch: "Watch it step by step", steps: (n, s) => `${n} steps · ${s} seconds`, play: "Play", pause: "Pause", next: "Next step", back: "Previous step", again: "Start again", close: "Close", step: (n) => `Step ${n}`, of: (n, all) => `${n} of ${all}`, note: "An example, not data from your system" },
};
const MOVE = 650; // the pointer on its way
const LETTER = 55;
const still = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const plain = (html) => html.replace(/<[^>]*>/g, "");

export class Player {
	constructor(demo, lang) {
		this.demo = demo;
		this.words = WORDS[lang];
		this.rtl = lang === "ar";
		this.at = 0;
		this.box = document.createElement("div");
		this.box.className = "kd";
		this.times = demo.steps.map((step) => this.length(step));
		const seconds = Math.round(this.times.reduce((a, b) => a + b, 0) / 5000) * 5;
		this.box.innerHTML = `
			<button type="button" class="kd-open" aria-expanded="false">
				<span class="kd-big">${draw_icon(PLAY, 18)}</span>
				<span class="kd-name"><b>${esc(demo.title)}</b><small>${esc(this.words.watch)} · ${esc(this.words.steps(demo.steps.length, seconds))}</small></span>
			</button>`;
		this.box.querySelector(".kd-open").onclick = () => this.open();
	}

	// long enough to read the caption, and for what moves to end
	length(step) {
		const letters = Object.values(step.put || {}).reduce((n, v) => n + (typeof v === "string" ? v.length : 4), 0);
		const moves = (step.at ? MOVE + 300 : 300) + letters * LETTER + (step.show || []).length * 350;
		return Math.max(3200, 1300 + plain(step.say).length * 52, moves + 1500);
	}

	open() {
		const { words, demo } = this;
		this.box.classList.add("kd-on");
		this.box.innerHTML = `
			<div class="kd-head"><b>${esc(demo.title)}</b><button type="button" data-do="close" title="${esc(words.close)}" aria-label="${esc(words.close)}">${icon("x", 17)}</button></div>
			<div class="kd-stage" aria-hidden="true"><div class="kd-screen"></div><div class="kd-hand">
				<svg width="22" height="22" viewBox="0 0 24 24"><path d="M4 3l6.5 17 2.4-7.1L20 10.5z" fill="#1c2733" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg></div></div>
			<div class="kd-say" aria-live="polite"></div>
			<div class="kd-bar">
				<button type="button" data-do="back" title="${esc(words.back)}" aria-label="${esc(words.back)}">${icon("chevron-left", 19)}</button>
				<button type="button" data-do="play" class="kd-play"></button>
				<button type="button" data-do="next" title="${esc(words.next)}" aria-label="${esc(words.next)}">${icon("chevron-right", 19)}</button>
				<div class="kd-steps">${demo.steps.map((_, i) => `<button type="button" data-step="${i}" title="${esc(words.step(i + 1))}" aria-label="${esc(words.step(i + 1))}"><i></i></button>`).join("")}</div>
				<span class="kd-count"></span>
			</div>
			<p class="kd-note">${esc(words.note)}</p>`;
		const find = (selector) => this.box.querySelector(selector);
		Object.assign(this, { stage: find(".kd-stage"), screen: find(".kd-screen"), hand: find(".kd-hand"), say: find(".kd-say"), count: find(".kd-count") });
		this.box.onclick = (e) => this.click(e);
		this.keep_height();
		this.width = this.stage.clientWidth;
		this.watch = [new ResizeObserver(() => this.resized()), new IntersectionObserver(([x]) => !x.isIntersecting && this.pause())];
		for (const watcher of this.watch) watcher.observe(this.stage);
		this.go(0, !still());
		this.box.scrollIntoView({ block: "nearest" });
		find(".kd-play").focus({ preventScroll: true });
	}

	close() {
		this.pause();
		for (const watcher of this.watch) watcher.disconnect();
		const closed = new Player(this.demo, this.rtl ? "ar" : "en");
		this.box.replaceWith(closed.box);
		closed.box.querySelector(".kd-open").focus({ preventScroll: true });
	}

	click(e) {
		const button = e.target.closest("button");
		if (!button || !this.box.contains(button)) return; // the click that opened the player ends here too
		const last = this.demo.steps.length - 1;
		if (button.dataset.step) return this.go(Number(button.dataset.step), this.playing);
		const ended = this.at === last && this.now >= this.times[last];
		({
			close: () => this.close(),
			back: () => this.go(Math.max(0, this.at - 1), this.playing),
			next: () => this.go(Math.min(last, this.at + 1), this.playing),
			play: () => (this.playing ? this.pause() : ended ? this.go(0, true) : this.play()),
		})[button.dataset.do]();
	}

	// ---------------------------------------------------------------------------- the clock

	play() {
		this.playing = true;
		this.last = null;
		this.controls();
		cancelAnimationFrame(this.frame);
		this.frame = requestAnimationFrame((t) => this.tick(t));
	}

	pause() {
		this.playing = false;
		cancelAnimationFrame(this.frame);
		this.controls();
	}

	tick(time) {
		if (!this.playing) return;
		if (!this.box.isConnected) return this.pause(); // the guide was drawn again in the other language
		this.now += this.last === null ? 0 : Math.min(time - this.last, 100);
		this.last = time;
		this.run_due();
		const length = this.times[this.at];
		this.bar.style.width = `${Math.min(100, (this.now / length) * 100)}%`;
		if (this.now >= length) {
			if (this.at === this.demo.steps.length - 1) return this.pause();
			return this.go(this.at + 1, true);
		}
		this.frame = requestAnimationFrame((t) => this.tick(t));
	}

	run_due() {
		while (this.todo.length && this.todo[0][0] <= this.now) this.todo.shift()[1]();
	}

	controls() {
		const button = this.box.querySelector(".kd-play");
		if (!button) return;
		const last = this.demo.steps.length - 1;
		const ended = this.at === last && this.now >= this.times[last];
		const name = this.playing ? "pause" : ended ? "again" : "play";
		button.innerHTML = name === "again" ? icon("refresh-cw", 17) : draw_icon(name === "pause" ? PAUSE : PLAY, 16);
		button.title = this.words[name];
		button.setAttribute("aria-label", this.words[name]);
	}

	// ----------------------------------------------------------------------------- the steps

	// what the steps up to ``n`` (without it) leave behind
	before(n) {
		const state = { screen: this.demo.steps[0].screen, put: {}, on: {} };
		for (const step of this.demo.steps.slice(0, n)) this.apply(state, step);
		return state;
	}

	apply(state, step) {
		if (step.screen) state.screen = step.screen;
		for (const [id, value] of Object.entries(step.put || {})) state.put[`${state.screen}.${id}`] = value;
		for (const id of step.hide || []) state.on[`${state.screen}.${id}`] = false;
		for (const id of step.show || []) state.on[`${state.screen}.${id}`] = true;
	}

	go(n, play) {
		const step = this.demo.steps[n];
		const state = this.before(n);
		const shown = this.drawn;
		const screen = step.screen || state.screen;
		this.at = n;
		this.now = 0;
		this.screen.innerHTML = this.draw({ ...state, screen });
		this.screen.classList.toggle("kd-new", screen !== shown);
		this.drawn = screen;
		this.say.innerHTML = `<b>${n + 1}</b><span>${step.say}</span>`;
		this.count.textContent = this.words.of(n + 1, this.demo.steps.length);
		this.box.querySelectorAll("[data-step]").forEach((dot, i) => {
			dot.firstChild.style.width = i < n ? "100%" : "0";
			if (i === n) dot.setAttribute("aria-current", "step");
			else dot.removeAttribute("aria-current");
			if (i === n) this.bar = dot.firstChild;
		});
		this.plan(step);
		if (play && !still()) this.play();
		else this.finish();
	}

	// opened by hand while paused (or without motion): the step as it ends
	finish() {
		this.todo.forEach(([, change]) => change());
		this.todo = [];
		this.now = this.times[this.at];
		this.bar.style.width = "100%";
		this.pause();
	}

	find(id) {
		return this.screen.querySelector(`[data-id="${CSS.escape(id)}"]`);
	}

	plan(step) {
		const todo = [];
		let time = 250;
		for (const id of step.mark || []) todo.push([time, () => this.find(id).classList.add("kd-mark")]);
		if (step.at) {
			todo.push([time, () => this.point(step.at)]);
			time += MOVE;
			todo.push([time, () => this.press(step.at)]);
			time += 300;
		} else {
			this.hand.classList.remove("kd-seen");
		}
		for (const [id, value] of Object.entries(step.put || {})) {
			if (typeof value !== "string") {
				todo.push([time, () => this.find(id).classList.toggle("kd-ticked", Boolean(value))]);
				time += 4 * LETTER;
				continue;
			}
			const text = () => this.find(id).querySelector(".kd-value") || this.find(id);
			for (let n = 1; n <= value.length; n++) {
				todo.push([time, () => (text().textContent = value.slice(0, n))]);
				time += LETTER;
			}
			todo.push([time, () => this.find(id).classList.add("kd-mark")]);
		}
		for (const id of step.hide || []) todo.push([time, () => this.find(id).classList.add("kd-off")]);
		for (const id of step.show || []) {
			todo.push([time, () => this.find(id).classList.remove("kd-off")]);
			time += 350;
		}
		this.todo = todo;
	}

	point(id) {
		const to = this.find(id).getBoundingClientRect();
		const from = this.stage.getBoundingClientRect();
		// on the start side of a field, so the pointer does not cover what is written
		const wide = to.width > 160;
		const tick = this.find(id).matches(".kd-tick");
		const x = tick ? (this.rtl ? to.right - 9 : to.left + 9) : wide ? (this.rtl ? to.left + 46 : to.right - 46) : to.left + to.width / 2;
		this.hand.classList.add("kd-seen");
		this.hand.style.transform = `translate(${x - from.left}px, ${to.top + to.height * (wide ? 0.62 : 0.8) - from.top}px)`;
	}

	press(id) {
		const target = this.find(id);
		target.classList.add("kd-mark");
		this.hand.classList.remove("kd-press");
		void this.hand.offsetWidth; // so the same click can be seen twice
		this.hand.classList.add("kd-press");
	}

	// the tallest screen decides, so the text under it does not jump
	keep_height() {
		this.screen.classList.add("kd-measure");
		this.stage.style.minHeight = "";
		let most = 0;
		for (let n = 1; n <= this.demo.steps.length; n++) {
			this.screen.innerHTML = this.draw(this.before(n));
			most = Math.max(most, this.stage.offsetHeight);
		}
		this.screen.classList.remove("kd-measure");
		this.stage.style.minHeight = `${most}px`;
	}

	resized() {
		if (!this.stage.clientWidth || this.stage.clientWidth === this.width) return;
		this.width = this.stage.clientWidth;
		this.keep_height();
		this.go(this.at, this.playing);
	}

	// ---------------------------------------------------------------------------- the screen

	draw(state) {
		const screen = this.demo.screens[state.screen];
		const value = (x) => state.put[`${state.screen}.${x.id}`] ?? x.value;
		const off = (x, hidden) => ((state.on[`${state.screen}.${x.id}`] ?? !(hidden ?? x.hidden)) ? "" : " kd-off");
		const button = (x) => `<span class="kd-button${x.main ? " kd-main" : ""}${off(x)}" data-id="${x.id}">${esc(x.label)}</span>`;
		const cell = (x) => (typeof x === "object" ? `<td class="kd-cell" data-id="${x.id}">${esc(value(x))}</td>` : `<td>${esc(x)}</td>`);
		const kinds = {
			field: (x) => `<div class="kd-field${x.flat ? " kd-flat" : ""}${off(x)}" data-id="${x.id}"><small>${esc(x.label)}</small><div class="kd-value">${esc(value(x))}</div></div>`,
			tick: (x) => `<div class="kd-tick${value(x) ? " kd-ticked" : ""}${off(x)}" data-id="${x.id}"><i>${icon("check", 12)}</i>${esc(x.label)}</div>`,
			button: (x) => `<div class="kd-wide">${button(x)}</div>`,
			note: (x) => `<div class="kd-wide kd-tell kd-${x.color}${off(x)}" data-id="${x.id}">${esc(x.text)}</div>`,
			table: (x) => `<div class="kd-wide">${x.label ? `<small>${esc(x.label)}</small>` : ""}<div class="kd-scroll"><table><thead><tr>${x.head.map((h) => `<th>${esc(h)}</th>`).join("")}</tr></thead>
				<tbody>${x.rows.map((r) => `<tr class="${off(r)}" data-id="${r.id}">${r.cells.map(cell).join("")}</tr>`).join("")}</tbody></table></div></div>`,
			bars: (x) => `<div class="kd-wide kd-bars">${x.items.map((b) => `<div class="${off(b, true)}" data-id="${b.id}"><small>${esc(b.label)}</small><div><i style="--size:${Number(b.size)}%"></i><b dir="ltr">${esc(b.text)}</b></div></div>`).join("")}</div>`,
			line: (x) => `<div class="kd-wide kd-line">${x.points.map((p) => `<div class="${off(p, true)}" data-id="${p.id}" style="inset-inline-start:${Number(p.place)}%"><i></i><b dir="ltr">${esc(p.label)}</b><small>${esc(p.text)}</small></div>`).join("")}</div>`,
		};
		return `
			<div class="kd-title"><b>${esc(screen.title)}</b><span>${(screen.buttons || []).map(button).join("")}</span></div>
			<div class="kd-form">${screen.blocks.map((x) => kinds[x.kind](x)).join("")}</div>`;
	}
}

export const PLAYER_STYLE = `
.kd { scroll-margin-top: 118px; border: 1px solid var(--line); border-radius: 14px; background: var(--card-bg); margin-bottom: 10px; overflow: hidden; }
.kg .kd-open { display: flex; align-items: center; gap: 14px; width: 100%; padding: 12px 16px; text-align: start; border-radius: 14px; }
.kg .kd-open:hover { background: var(--soft); }
.kd-big { display: grid; place-items: center; flex: none; width: 42px; height: 42px; border-radius: 50%; background: var(--blue); color: #fff; }
.kd-name { display: grid; line-height: 1.55; }
.kd-name b { font-weight: 600; font-size: 15px; }
.kd small { color: var(--text-muted); font-size: 12.5px; }
.kd-head { display: flex; align-items: center; gap: 12px; padding: 11px 16px; }
.kd-head b { flex: 1; font-weight: 600; font-size: 15px; }
.kg .kd-head button, .kg .kd-bar > button { display: grid; place-items: center; flex: none; width: 34px; height: 34px; border-radius: 50%; color: var(--text-muted); }
.kg .kd-head button:hover, .kg .kd-bar > button:hover { background: var(--soft); color: var(--text-color); }
.kd-stage { position: relative; overflow: hidden; padding: 20px; background: color-mix(in srgb, var(--blue) 11%, var(--card-bg)); }
.kd-screen { max-width: 680px; margin: 0 auto; background: var(--card-bg); border-radius: 11px; box-shadow: 0 1px 2px rgb(20 40 70 / 12%), 0 10px 28px rgb(20 40 70 / 11%); font-size: 13px; line-height: 1.6; }
.kd-new { animation: kd-in .3s ease-out; }
@keyframes kd-in { from { opacity: 0; transform: translateY(7px); } }
.kd-title { display: flex; align-items: center; justify-content: space-between; gap: 10px; min-height: 49px; padding: 9px 16px; border-bottom: 1px solid var(--line); }
.kd-title b { font-weight: 600; font-size: 14px; }
.kd-title span { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 7px; }
.kd-button { display: inline-block; padding: 4px 12px; border-radius: 8px; background: var(--control-bg); font-weight: 500; font-size: 12.5px; white-space: nowrap; transition: box-shadow .2s; }
.kd-button.kd-main { background: var(--text-color); color: var(--card-bg); }
.kd-form { display: grid; grid-template-columns: 1fr 1fr; gap: 12px 18px; padding: 15px 16px 18px; align-items: end; }
.kd-form > * { min-width: 0; }
.kd-wide { grid-column: 1 / -1; }
.kd-field small, .kd-wide > small { display: block; margin-bottom: 3px; }
.kd-field .kd-value { min-height: 31px; padding: 5px 11px; border-radius: 8px; background: var(--control-bg); transition: box-shadow .2s; overflow-wrap: anywhere; }
.kd-field.kd-flat .kd-value { background: none; padding-inline: 0; font-weight: 600; }
.kd-tick { display: flex; align-items: center; gap: 8px; min-height: 31px; border-radius: 6px; }
.kd-tick i { display: grid; place-items: center; flex: none; width: 17px; height: 17px; border-radius: 5px; border: 1.5px solid var(--text-muted); color: transparent; transition: background .2s; }
.kd-tick.kd-ticked i { background: var(--blue); border-color: var(--blue); color: #fff; }
.kd-mark.kd-flat .kd-value { color: var(--blue); }
.kd-mark.kd-cell { box-shadow: inset 0 0 0 2px var(--blue); }
.kd-mark.kd-button, .kd-mark:not(.kd-flat) .kd-value { box-shadow: 0 0 0 2px var(--blue); }
.kd-scroll { overflow-x: auto; border: 1px solid var(--line); border-radius: 9px; }
.kd table { width: 100%; margin: 0; }
.kd th, .kd td { text-align: start; padding: 6px 11px; border: 0; border-top: 1px solid var(--line); }
.kd thead th { border-top: 0; font-weight: 500; font-size: 12px; color: var(--text-muted); background: var(--soft); }
.kd td.kd-cell { border-radius: 6px; }
.kd tr, .kd-tell, .kd-field, .kd-button, .kd-line > div { transition: opacity .35s, transform .35s; }
.kd-off { opacity: 0; }
.kd-button.kd-off { display: none; }
.kd-tell.kd-off { transform: translateY(6px); }
.kd-tell { padding: 8px 13px; border-radius: 9px; font-weight: 500; background: color-mix(in srgb, var(--tint) 14%, transparent); }
.kd-blue { --tint: var(--blue); } .kd-green { --tint: #2a9d63; } .kd-orange { --tint: #d9861f; }
.kd-bars { display: grid; gap: 11px; }
.kd-bars > div > div { display: flex; align-items: center; gap: 11px; }
.kd-bars i { height: 24px; width: calc(var(--size) * .58); border-radius: 6px; background: var(--blue); transition: width .7s cubic-bezier(.2, .8, .3, 1); }
.kd-bars b { font-weight: 600; font-variant-numeric: tabular-nums; transition: opacity .35s .3s; }
.kd-bars > .kd-off { opacity: 1; }
.kd-bars > .kd-off i { width: 0; }
.kd-bars > .kd-off b { opacity: 0; }
.kd-line { position: relative; height: 108px; margin-top: 6px; }
.kd-line::before { content: ""; position: absolute; inset-inline: 0; top: 11px; height: 4px; border-radius: 2px; background: color-mix(in srgb, var(--blue) 30%, transparent); }
.kd-line > div { position: absolute; top: 4px; width: 0; display: grid; justify-items: center; white-space: nowrap; }
.kd-line i { width: 18px; height: 18px; border-radius: 50%; background: var(--blue); border: 3px solid var(--card-bg); box-shadow: 0 0 0 2px var(--blue); margin-bottom: 9px; }
.kd-line b { font-weight: 600; }
.kd-line > .kd-off { transform: scale(.6); }
.kd-hand { position: absolute; top: 0; left: 0; opacity: 0; pointer-events: none; transition: transform .6s cubic-bezier(.3, .1, .2, 1), opacity .25s; }
.kd-hand svg { display: block; margin: -2px 0 0 -3px; filter: drop-shadow(0 1px 2px rgb(0 0 0 / 35%)); }
.kd-hand.kd-seen { opacity: 1; }
.kd-hand::before { content: ""; position: absolute; left: -16px; top: -16px; width: 32px; height: 32px; border-radius: 50%; background: var(--blue); opacity: 0; }
.kd-hand.kd-press::before { animation: kd-press .5s ease-out; }
@keyframes kd-press { from { opacity: .5; transform: scale(.3); } to { opacity: 0; transform: scale(1.25); } }
.kd-measure, .kd-measure * { transition: none !important; animation: none !important; }
.kd-say { display: flex; gap: 11px; min-height: 76px; padding: 14px 18px 4px; font-size: 15px; line-height: 1.7; }
.kd-say > b { display: grid; place-items: center; flex: none; width: 25px; height: 25px; border-radius: 50%; background: var(--blue); color: #fff; font-size: 13px; font-weight: 600; }
.kd-bar { display: flex; align-items: center; gap: 3px; padding: 4px 14px 6px; }
.kg .kd-bar > button.kd-play { background: var(--blue); color: #fff; }
.kg .kd-bar > button.kd-play:hover { background: color-mix(in srgb, var(--blue) 85%, #000); color: #fff; }
.kg[dir=rtl] .kd-bar > button:not(.kd-play) svg { transform: scaleX(-1); }
.kd-steps { flex: 1; display: flex; gap: 5px; margin-inline: 9px; }
.kg .kd-steps button { flex: 1; height: 24px; display: flex; align-items: center; position: relative; }
.kd-steps button::before { content: ""; position: absolute; inset-inline: 0; height: 5px; border-radius: 3px; background: color-mix(in srgb, var(--text-color) 13%, transparent); }
.kd-steps i { position: relative; width: 0; height: 5px; border-radius: 3px; background: var(--blue); }
.kd-count { color: var(--text-muted); font-size: 12.5px; white-space: nowrap; }
.kg .kd-note { margin: 0; padding: 0 18px 12px; font-size: 12px; color: var(--text-muted); }
.kg-searching section > .kd { display: none; }
@media (max-width: 600px) {
	.kd-stage { padding: 11px; }
	.kd-form { grid-template-columns: 1fr; gap: 9px; padding: 12px; }
	.kd-title { padding: 8px 12px; }
	.kd th, .kd td { padding: 6px 8px; }
	.kd-bars > div > div { flex-wrap: wrap; gap: 2px 9px; }
	.kd-bars i { height: 16px; width: var(--size); }
	.kd-line { font-size: 11.5px; }
	.kd-say { min-height: 104px; font-size: 14.5px; }
}
@media (prefers-reduced-motion: reduce) { .kd-new, .kd-hand::before { animation: none !important; } }
`;
