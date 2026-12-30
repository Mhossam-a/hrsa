// The animations of the settings guide: a small screen that fills in by itself. Each step says what
// to do, shows it, and then says why. What happens is data (guide/demos.py); this file draws a step
// and moves through time.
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

const VOICE = '<path fill="none" d="M11 4.7a.7.7 0 0 0-1.2-.5L6.4 7.6A1.4 1.4 0 0 1 5.4 8H3a1 1 0 0 0-1 1v6a1 1 0 0 0 1 1h2.4a1.4 1.4 0 0 1 1 .4l3.4 3.4a.7.7 0 0 0 1.2-.5z"/><path fill="none" d="M16 9a5 5 0 0 1 0 6"/><path fill="none" d="M19.4 18.4a9 9 0 0 0 0-12.7"/>';
const MUTE = '<path fill="none" d="M11 4.7a.7.7 0 0 0-1.2-.5L6.4 7.6A1.4 1.4 0 0 1 5.4 8H3a1 1 0 0 0-1 1v6a1 1 0 0 0 1 1h2.4a1.4 1.4 0 0 1 1 .4l3.4 3.4a.7.7 0 0 0 1.2-.5z"/><path d="m22 9-6 6"/><path d="m16 9 6 6"/>';

const WORDS = {
	ar: { watch: "شوفها خطوة خطوة", steps: (n, time) => `${n} خطوات · ${time}`, play: "تشغيل", pause: "إيقاف", next: "الخطوة الجاية", back: "الخطوة اللي قبلها", again: "من الأول", yes: "نعم", no: "لا", close: "إغلاق", step: (n) => `الخطوة ${n}`, of: (n, all) => `${n} من ${all}`, speed: "السرعة", voice: "اقرا الشرح بصوت", mute: "وقّف الصوت", note: "مثال توضيحي، مش بيانات من نظامك" },
	en: { watch: "Watch it step by step", steps: (n, time) => `${n} steps · ${time}`, play: "Play", pause: "Pause", next: "Next step", back: "Previous step", again: "Start again", yes: "Yes", no: "No", close: "Close", step: (n) => `Step ${n}`, of: (n, all) => `${n} of ${all}`, speed: "Speed", voice: "Read it aloud", mute: "Stop reading aloud", note: "An example, not data from your system" },
};
const MOVE = 650; // the pointer on its way
const LETTER = 55;
const REVEAL = 550; // between two lines that appear
const READ = 56; // to read a letter of the caption
const SPEEDS = [1, 1.5, 2, 0.75];
const mine = { speed: 1, voice: false }; // kept from one animation to the next
const still = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const plain = (html) => {
	const box = document.createElement("div");
	box.innerHTML = html;
	return box.textContent;
};
const minutes = (ms) => `${Math.floor(ms / 60000)}:${String(Math.round((ms % 60000) / 5000) * 5 % 60).padStart(2, "0")}`;
// the device's own voice, when it has one for this language
const voice_of = (lang) => (window.speechSynthesis ? speechSynthesis.getVoices().find((v) => v.lang.toLowerCase().startsWith(lang)) : null);

const flow_row = ({ shape, cells }, words) => {
	const [one, two] = cells.map(esc);
	if (shape === "answers") return [["yes", one], ["no", two]].map(([word, text]) => `<span><em>${words[word]}</em>${text}</span>`).join("");
	const drawn = shape === "ask" ? '<svg viewBox="0 0 100 100" preserveAspectRatio="none"><path d="M50 1 99 50 50 99 1 50Z"/></svg>' : "";
	return `${drawn}<b>${one}</b>${two ? `<small>${two}</small>` : ""}`;
};

export class Player {
	constructor(demo, lang) {
		this.demo = demo;
		this.words = WORDS[lang];
		this.lang = lang;
		this.rtl = lang === "ar";
		this.at = 0;
		this.box = document.createElement("div");
		this.box.className = "kd";
		this.times = demo.steps.map((step) => this.length(step));
		const time = minutes(this.times.reduce((a, b) => a + b, 0));
		this.box.innerHTML = `
			<button type="button" class="kd-open" aria-expanded="false">
				<span class="kd-big">${draw_icon(PLAY, 18)}</span>
				<span class="kd-name"><b>${esc(demo.title)}</b><small>${esc(this.words.watch)} · ${esc(this.words.steps(demo.steps.length, time))}</small></span>
			</button>`;
		this.box.querySelector(".kd-open").onclick = () => this.open();
	}

	// long enough to read what it says, and for what moves to end
	length(step) {
		const text = plain(step.say).length + plain(step.why || "").length;
		return Math.max(3500, 1500 + text * READ, this.moves(step) + 1500);
	}

	moves(step) {
		const letters = Object.values(step.put || {}).reduce((n, v) => n + (typeof v === "string" ? v.length : 4), 0);
		return (step.at ? MOVE + 550 : 250) + letters * LETTER + (step.show || []).length * REVEAL;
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
				<div class="kd-steps">${demo.steps.map((_, i) => `<button type="button" data-step="${i}" title="${esc(plain(demo.steps[i].say))}" aria-label="${esc(words.step(i + 1))}"><i></i></button>`).join("")}</div>
				<span class="kd-count"></span>
				<button type="button" data-do="speed" class="kd-speed" dir="ltr" title="${esc(words.speed)}"></button>
				<button type="button" data-do="voice" class="kd-voice" hidden></button>
			</div>
			<p class="kd-note">${esc(words.note)}</p>`;
		const find = (selector) => this.box.querySelector(selector);
		Object.assign(this, { stage: find(".kd-stage"), screen: find(".kd-screen"), hand: find(".kd-hand"), say: find(".kd-say"), count: find(".kd-count") });
		this.box.onclick = (e) => this.click(e);
		this.keep_height();
		this.width = this.stage.clientWidth;
		this.settings();
		if (window.speechSynthesis) speechSynthesis.onvoiceschanged = () => this.settings(); // some browsers list them late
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
			speed: () => {
				mine.speed = SPEEDS[(SPEEDS.indexOf(mine.speed) + 1) % SPEEDS.length];
				this.settings();
			},
			voice: () => {
				mine.voice = !mine.voice;
				this.settings();
				if (mine.voice && this.playing) this.speak();
				else this.hush();
			},
			play: () => (this.playing ? this.pause() : ended ? this.go(0, true) : this.play()),
		})[button.dataset.do]();
	}

	settings() {
		const speed = this.box.querySelector(".kd-speed");
		const voice = this.box.querySelector(".kd-voice");
		if (!speed) return;
		speed.textContent = `${mine.speed}×`;
		speed.setAttribute("aria-label", `${this.words.speed} ${mine.speed}`);
		const name = this.words[mine.voice ? "mute" : "voice"];
		voice.hidden = !voice_of(this.lang);
		voice.innerHTML = draw_icon(mine.voice ? VOICE : MUTE, 18);
		voice.title = name;
		voice.setAttribute("aria-label", name);
		voice.setAttribute("aria-pressed", mine.voice);
	}

	// ---------------------------------------------------------------------------- the voice

	speak() {
		this.hush();
		const voice = voice_of(this.lang);
		if (!mine.voice || !voice) return;
		const step = this.demo.steps[this.at];
		const words = new SpeechSynthesisUtterance([step.say, step.why].filter(Boolean).map(plain).join(" "));
		Object.assign(words, { voice, lang: voice.lang, rate: Math.min(mine.speed, 1.5) });
		words.onend = words.onerror = () => {
			if (this.speaking === words) this.speaking = null;
		};
		this.speaking = words;
		speechSynthesis.speak(words);
	}

	hush() {
		if (!this.speaking) return;
		this.speaking = null;
		speechSynthesis.cancel();
	}

	// ---------------------------------------------------------------------------- the clock

	play() {
		this.playing = true;
		this.speak();
		this.last = null;
		this.controls();
		cancelAnimationFrame(this.frame);
		this.frame = requestAnimationFrame((t) => this.tick(t));
	}

	pause() {
		this.playing = false;
		this.hush();
		cancelAnimationFrame(this.frame);
		this.controls();
	}

	tick(time) {
		if (!this.playing) return;
		if (!this.box.isConnected) return this.pause(); // the guide was drawn again in the other language
		this.now += this.last === null ? 0 : Math.min(time - this.last, 100) * mine.speed;
		this.last = time;
		this.run_due();
		const length = this.times[this.at];
		this.bar.style.width = `${Math.min(100, (this.now / length) * 100)}%`;
		// the voice may need longer than the eyes, but a voice that never ends does not stop the rest
		if (this.now >= length && (!this.speaking || this.now > length * 3)) {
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
		for (const id of [...(step.gone || []), ...(step.hide || [])]) state.on[`${state.screen}.${id}`] = false;
		for (const id of step.show || []) state.on[`${state.screen}.${id}`] = true;
	}

	go(n, play) {
		const step = this.demo.steps[n];
		const state = this.before(n);
		const shown = this.drawn;
		const screen = step.screen || state.screen;
		for (const id of step.gone || []) state.on[`${screen}.${id}`] = false; // went while another screen was open
		this.at = n;
		this.now = 0;
		this.screen.innerHTML = this.draw({ ...state, screen });
		this.screen.classList.toggle("kd-new", screen !== shown);
		this.screen.classList.toggle("kd-phone", Boolean(this.demo.screens[screen].phone));
		this.screen.classList.remove("kd-focus");
		if (screen !== shown) this.stage.scrollTop = 0;
		this.drawn = screen;
		this.say.innerHTML = this.caption(step, n);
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

	caption(step, n) {
		const last = this.demo.steps.length - 1;
		const mark = n === 0 ? (this.rtl ? "؟" : "?") : n === last ? icon("check", 15) : n + 1;
		return `<b>${mark}</b><div><p>${step.say}</p>${step.why ? `<p class="kd-why">${icon("lightbulb", 16)}<span>${step.why}</span></p>` : ""}</div>`;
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
		// what the step is about stays clear, and the rest of the screen steps back
		for (const id of [step.at, ...(step.mark || []), ...(step.show || []), ...Object.keys(step.put || {})]) {
			const block = id && this.find(id).closest(".kd-form > *");
			if (block) block.classList.add("kd-now");
		}
		if (this.screen.querySelector(".kd-now")) todo.push([time, () => this.screen.classList.add("kd-focus")]);
		if (!step.at && step.mark) todo.push([time, () => this.follow(step.mark[0])]);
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
			todo.push([time, () => this.follow(id)]);
			if (typeof value !== "string") {
				todo.push([time, () => this.find(id).classList.toggle("kd-ticked", Boolean(value))]);
				time += 4 * LETTER;
				continue;
			}
			const text = () => this.find(id).querySelector(".kd-value bdi") || this.find(id);
			for (let n = 1; n <= value.length; n++) {
				todo.push([time, () => (text().textContent = value.slice(0, n))]);
				time += LETTER;
			}
			todo.push([time, () => this.find(id).classList.add("kd-mark")]);
		}
		for (const id of step.hide || []) {
			todo.push([time, () => this.find(id).classList.add("kd-off")]);
			if (id === step.at) todo.push([time, () => this.hand.classList.remove("kd-seen")]); // nothing left to point at
		}
		for (const id of step.show || []) {
			todo.push([time, () => (this.find(id).classList.remove("kd-off"), this.follow(id))]);
			time += REVEAL;
		}
		const why = this.say.querySelector(".kd-why");
		if (why) {
			why.classList.add("kd-off");
			todo.push([Math.max(time, 1100), () => why.classList.remove("kd-off")]);
		}
		this.todo = todo;
	}

	// brings a block into view when the screen is taller than its frame
	follow(id) {
		const block = this.find(id).getBoundingClientRect();
		const frame = this.stage.getBoundingClientRect();
		const over = block.top - 40 - frame.top;
		const under = block.bottom + 22 - frame.bottom;
		if (over < 0 || under > 0) this.stage.scrollBy({ top: over < 0 ? over : Math.min(over, under), behavior: this.playing ? "smooth" : "auto" });
	}

	point(id) {
		this.follow(id);
		const to = this.find(id).getBoundingClientRect();
		const from = this.stage.getBoundingClientRect();
		// on the start side of a field, so the pointer does not cover what is written
		const wide = to.width > 160;
		const tick = this.find(id).matches(".kd-tick");
		const x = tick ? (this.rtl ? to.right - 9 : to.left + 9) : wide ? (this.rtl ? to.left + 46 : to.right - 46) : to.left + to.width / 2;
		this.hand.classList.add("kd-seen");
		this.hand.style.transform = `translate(${x - from.left}px, ${to.top + to.height * (wide ? 0.62 : 0.8) - from.top + this.stage.scrollTop}px)`;
	}

	press(id) {
		const target = this.find(id);
		target.classList.add("kd-mark");
		this.hand.classList.remove("kd-press");
		void this.hand.offsetWidth; // so the same click can be seen twice
		this.hand.classList.add("kd-press");
	}

	// the tallest screen and the longest text decide, so nothing jumps between two steps. A screen
	// that leaves no room for its text on a phone gets less, and the view follows what happens on it
	keep_height() {
		this.screen.classList.add("kd-measure");
		for (const box of [this.stage, this.say]) box.style.minHeight = box.style.maxHeight = "";
		let screen = 0;
		let text = 0;
		this.demo.steps.forEach((step, n) => {
			const state = this.before(n + 1);
			this.screen.classList.toggle("kd-phone", Boolean(this.demo.screens[state.screen].phone));
			this.screen.innerHTML = this.draw(state);
			this.say.innerHTML = this.caption(step, n);
			screen = Math.max(screen, this.stage.offsetHeight);
			text = Math.max(text, this.say.offsetHeight);
		});
		this.screen.classList.remove("kd-measure");
		const room = Math.max(270, window.innerHeight - text - 265); // the bars above it, its head and its buttons
		this.stage.style.minHeight = this.stage.style.maxHeight = `${Math.min(screen, room)}px`;
		this.say.style.minHeight = `${text}px`;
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
			field: (x) => `<div class="kd-field${x.flat ? " kd-flat" : ""}${off(x)}" data-id="${x.id}"><small>${esc(x.label)}</small><div class="kd-value"><bdi>${esc(value(x))}</bdi></div></div>`,
			tick: (x) => `<div class="kd-tick${value(x) ? " kd-ticked" : ""}${off(x)}" data-id="${x.id}"><i>${icon("check", 12)}</i>${esc(x.label)}</div>`,
			button: (x) => `<div class="kd-wide">${button(x)}</div>`,
			note: (x) => `<div class="kd-wide kd-tell kd-${x.color}${off(x)}" data-id="${x.id}">${esc(x.text)}</div>`,
			// the message on top of a form, with a button in its rows
			box: (x) => `<div class="kd-wide kd-box kd-${x.color}${off(x)}" data-id="${x.id}"><b>${esc(x.label)}</b>${x.rows.map((r) => `<div class="${off(r)}" data-id="${r.id}">${r.cells.map((c) => (typeof c === "object" ? `<span class="kd-button" data-id="${c.id}">${esc(c.value)}</span>` : `<span>${esc(c)}</span>`)).join("")}</div>`).join("")}</div>`,
			maths: (x) => `<div class="kd-wide kd-maths${off(x)}" data-id="${x.id}" dir="ltr">${x.parts.map((p) => `${p.sign ? `<i>${esc(p.sign)}</i>` : ""}<span><b>${esc(p.figure)}</b><small dir="auto">${esc(p.text)}</small></span>`).join("")}</div>`,
			points: (x) => `<div class="kd-wide kd-points">${x.items.map((p, i) => `<div class="${off(p, true)}" data-id="${p.id}"><i>${x.mark === "number" ? i + 1 : icon("check", 13)}</i><span>${p.say}</span></div>`).join("")}</div>`,
			table: (x) => `<div class="kd-wide">${x.label ? `<small>${esc(x.label)}</small>` : ""}<div class="kd-scroll"><table><thead><tr>${x.head.map((h) => `<th>${esc(h)}</th>`).join("")}</tr></thead>
				<tbody>${x.rows.map((r) => `<tr class="${off(r)}" data-id="${r.id}">${r.cells.map(cell).join("")}</tr>`).join("")}</tbody></table></div></div>`,
			// a printed page is in both languages, whatever the language of the guide
			paper: (x) => `<div class="kd-wide kd-paper${off(x)}" data-id="${x.id}" dir="rtl"><header><b>${esc(x.title[0])}</b><b dir="ltr">${esc(x.title[1])}</b></header>
				<table><tbody>${x.rows.map((r) => `<tr class="${off(r)}" data-id="${r.id}">${r.cells.map(cell).join("")}</tr>`).join("")}</tbody></table></div>`,
			// a flow chart, from top to bottom
			flow: (x) => `<div class="kd-wide kd-flow">${x.rows.map((r) => `<div class="kd-f-${r.shape}${off(r)}" data-id="${r.id}">${flow_row(r, this.words)}</div>`).join("")}</div>`,
			bars: (x) => `<div class="kd-wide kd-bars">${x.items.map((b) => `<div class="${off(b, true)}" data-id="${b.id}"><small>${esc(b.label)}</small><div><i style="--size:${Number(b.size)}%"></i><b dir="auto">${esc(b.text)}</b></div></div>`).join("")}</div>`,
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
.kd-stage { position: relative; display: grid; overflow: hidden auto; scrollbar-width: thin; padding: 20px; background: color-mix(in srgb, var(--blue) 11%, var(--card-bg)); }
.kd-screen { width: 100%; max-width: 680px; margin: auto; background: var(--card-bg); border-radius: 11px; box-shadow: 0 1px 2px rgb(20 40 70 / 12%), 0 10px 28px rgb(20 40 70 / 11%); font-size: 13px; line-height: 1.6; }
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
.kd-tell, .kd-box { padding: 8px 13px; border-radius: 9px; font-weight: 500; background: color-mix(in srgb, var(--tint) 14%, transparent); }
.kd-box.kd-off, .kd-box .kd-off { display: none; }
.kd-box > div { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 10px; margin-top: 6px; }
.kd-blue { --tint: var(--blue); } .kd-green { --tint: #2a9d63; } .kd-orange { --tint: #d9861f; } .kd-red { --tint: #d64545; }
.kd-bars { display: grid; gap: 11px; }
.kd-bars > div > div { display: flex; align-items: center; gap: 11px; }
.kd-bars i { height: 24px; width: calc(var(--size) * .58); border-radius: 6px; background: var(--blue); transition: width .7s cubic-bezier(.2, .8, .3, 1); }
.kd-bars b { font-weight: 600; font-variant-numeric: tabular-nums; transition: opacity .35s .3s; }
.kd-bars > .kd-off { opacity: 1; }
.kd-bars > .kd-off i { width: 0; }
.kd-bars > .kd-off b { opacity: 0; }
.kd-paper { padding: 13px 18px 16px; border-radius: 3px; background: #fff; color: #1d2b33; border: 1px solid #cfd9dd; box-shadow: 0 1px 2px rgb(20 40 70 / 14%), 0 7px 20px rgb(20 40 70 / 11%); transition: opacity .35s, transform .35s; }
.kd-paper.kd-off { transform: translateY(10px); }
.kd-paper header { display: flex; justify-content: space-between; gap: 12px; padding-bottom: 7px; border-bottom: 2px solid #0f4c5c; color: #0f4c5c; font-size: 14px; }
.kd-paper header b { font-weight: 600; }
.kd-paper table { table-layout: fixed; }
.kd .kd-paper td { padding: 5px 4px; border-top: 1px solid #e3eaec; color: #41545d; }
.kd .kd-paper tr:first-child td { border-top: 0; }
.kd .kd-paper td.kd-cell { width: 42%; text-align: center; font-weight: 600; color: #1d2b33; overflow-wrap: anywhere; }
.kd .kd-paper td:last-child { text-align: left; direction: ltr; }
.kd-paper td.kd-cell:empty::before { content: "....................."; font-weight: 400; color: #b45309; letter-spacing: 1px; }
.kd-line { position: relative; height: 108px; margin-top: 6px; }
.kd-line::before { content: ""; position: absolute; inset-inline: 0; top: 11px; height: 4px; border-radius: 2px; background: color-mix(in srgb, var(--blue) 30%, transparent); }
.kd-line > div { position: absolute; top: 4px; width: 0; display: grid; justify-content: center; justify-items: center; white-space: nowrap; }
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
.kd-focus .kd-form > :not(.kd-now):not(.kd-off) { opacity: .38; }
.kd-form > * { transition: opacity .35s, transform .35s; }
.kd-flow { display: grid; justify-items: center; gap: 24px; --arrow: color-mix(in srgb, var(--blue) 75%, var(--card-bg)); }
.kd-flow > div { position: relative; transition: opacity .35s, transform .35s; }
.kd-flow > .kd-off { transform: translateY(6px); }
.kd-f-step, .kd-f-end { display: grid; justify-items: center; width: 100%; max-width: 290px; padding: 6px 14px; border: 1px solid color-mix(in srgb, var(--text-color) 24%, transparent); border-radius: 9px; text-align: center; background: var(--card-bg); }
.kd-f-end { border-radius: 99px; border-color: var(--blue); background: color-mix(in srgb, var(--blue) 12%, var(--card-bg)); }
.kd-flow b { font-weight: 600; }
.kd-f-ask { display: grid; place-items: center; width: 230px; min-height: 66px; padding: 14px 44px; text-align: center; line-height: 1.4; }
.kd-f-ask svg { position: absolute; inset: 0; width: 100%; height: 100%; }
.kd-f-ask path { fill: color-mix(in srgb, var(--blue) 10%, var(--card-bg)); stroke: var(--blue); stroke-width: 1.5; vector-effect: non-scaling-stroke; }
.kd-f-ask b { position: relative; }
.kd-f-answers { display: grid; grid-template-columns: 1fr 1fr; gap: 26px; width: 100%; max-width: 480px; text-align: center; }
.kd-f-answers span { position: relative; padding: 13px 10px 7px; border: 1px solid color-mix(in srgb, var(--text-color) 24%, transparent); border-radius: 9px; background: var(--card-bg); }
.kd-f-answers em { position: absolute; top: -10px; inset-inline: 0; margin: auto; width: max-content; padding: 1px 10px; border-radius: 99px; background: var(--blue); color: #fff; font-style: normal; font-size: 11.5px; font-weight: 600; }
.kd-f-missing { max-width: 290px; margin-top: -16px; padding: 4px 12px; border-radius: 8px; border: 1px solid #d9861f; background: color-mix(in srgb, #d9861f 13%, var(--card-bg)); }
.kd-f-missing b { font-weight: 500; }
.kd-f-missing.kd-off { display: none; }
/* the arrows: down from the row above, and for the answers out of the question and together again */
.kd-flow > div:not(.kd-f-answers, .kd-f-missing) + :not(.kd-f-answers, .kd-f-missing)::before, .kd-f-missing + div::before, .kd-f-answers + div::before { content: ""; position: absolute; bottom: calc(100% + 5px); left: calc(50% - 1px); width: 2px; height: 18px; background: var(--arrow); }
.kd-flow > :not(.kd-f-answers, .kd-f-missing, :first-child)::after { content: ""; position: absolute; bottom: 100%; left: calc(50% - 5px); border: 5px solid transparent; border-top: 7px solid var(--blue); border-bottom: 0; }
.kd-f-answers + div::before { height: 8px; }
.kd-f-answers::before, .kd-f-answers::after { content: ""; position: absolute; inset-inline: calc(25% - 7px); height: 10px; border: 2px solid var(--arrow); }
.kd-f-answers::before { bottom: calc(100% + 1px); height: 13px; border-bottom: 0; border-radius: 8px 8px 0 0; }
.kd-f-answers::after { top: 100%; border-top: 0; border-radius: 0 0 8px 8px; }
.kd-mark.kd-f-step, .kd-mark.kd-f-end, .kd-mark.kd-f-missing, .kd-mark.kd-f-answers span { box-shadow: 0 0 0 2px var(--blue); }
.kd-mark.kd-f-ask path { fill: color-mix(in srgb, var(--blue) 26%, var(--card-bg)); }
.kd-maths { display: flex; flex-wrap: wrap; align-items: flex-start; justify-content: center; gap: 4px 13px; padding: 9px 12px; border-radius: 9px; background: var(--soft); }
.kd-maths.kd-off { transform: translateY(6px); }
.kd-maths span { display: grid; justify-items: center; }
.kd-maths b { font-weight: 600; font-size: 17px; font-variant-numeric: tabular-nums; }
.kd-maths i { font-style: normal; font-size: 17px; color: var(--text-muted); }
.kd-maths span:last-child b { color: var(--blue); }
.kd-points { display: grid; gap: 11px; padding: 5px 0; font-size: 14.5px; }
.kd-points > div { display: flex; gap: 11px; transition: opacity .35s, transform .35s; }
.kd-points > .kd-off { transform: translateY(6px); }
.kd-points i { display: grid; place-items: center; flex: none; width: 24px; height: 24px; border-radius: 50%; font-style: normal; font-size: 12.5px; font-weight: 600; color: var(--blue); background: color-mix(in srgb, var(--blue) 14%, transparent); }
.kd-phone { max-width: 320px; border-radius: 26px; border: 6px solid color-mix(in srgb, var(--text-color) 82%, transparent); }
.kd-phone .kd-form { grid-template-columns: 1fr; }
.kd-phone .kd-wide .kd-button { display: block; padding: 8px 12px; text-align: center; }
.kg-demos { display: grid; gap: 10px; margin-bottom: 16px; }
.kg-demos .kd { margin: 0; }
.kd-say { display: flex; gap: 11px; padding: 15px 18px 6px; font-size: 15.5px; line-height: 1.7; }
.kd-say p { margin: 0; }
.kd-say > div > p:first-child { font-weight: 500; }
.kg .kd-why { display: flex; gap: 8px; margin-top: 5px; font-size: 14.5px; color: var(--text-muted); transition: opacity .35s; }
.kd-why svg { flex: none; margin-top: 4px; color: #d9861f; }
.kd-why strong { color: var(--text-color); font-weight: 500; }
.kd-say > b { display: grid; place-items: center; flex: none; width: 25px; height: 25px; border-radius: 50%; background: var(--blue); color: #fff; font-size: 13px; font-weight: 600; }
.kd-bar { display: flex; align-items: center; gap: 3px; padding: 4px 14px 6px; }
.kg .kd-bar > button.kd-play { background: var(--blue); color: #fff; }
.kg .kd-bar > button.kd-play:hover { background: color-mix(in srgb, var(--blue) 85%, #000); color: #fff; }
.kg[dir=rtl] .kd-bar > button:not(.kd-play) svg { transform: scaleX(-1); }
.kd-steps { flex: 1; display: flex; gap: 5px; margin-inline: 9px; }
.kg .kd-steps button { flex: 1; height: 24px; display: flex; align-items: center; position: relative; }
.kd-steps button::before { content: ""; position: absolute; inset-inline: 0; height: 5px; border-radius: 3px; background: color-mix(in srgb, var(--text-color) 13%, transparent); }
.kd-steps i { position: relative; width: 0; height: 5px; border-radius: 3px; background: var(--blue); }
.kg .kd-bar > button[hidden] { display: none; }
.kg .kd-bar > button.kd-speed { width: auto; min-width: 40px; padding: 0 7px; border-radius: 17px; font-size: 12.5px; font-variant-numeric: tabular-nums; }
.kg .kd-bar > button.kd-voice[aria-pressed=true] { color: var(--blue); }
.kd-count { color: var(--text-muted); font-size: 12.5px; white-space: nowrap; }
.kg .kd-note { margin: 0; padding: 0 18px 12px; font-size: 12px; color: var(--text-muted); }
.kg-searching .kg-demos { display: none; }
@media (max-width: 600px) {
	.kd-stage { padding: 11px; }
	.kd-form { grid-template-columns: 1fr; gap: 9px; padding: 12px; }
	.kd-title { padding: 8px 12px; }
	.kd th, .kd td { padding: 6px 8px; }
	.kd-bars > div > div { flex-wrap: wrap; gap: 2px 9px; }
	.kd-bars i { height: 16px; width: calc(var(--size) * .8); }
	.kd-line { font-size: 11.5px; }
	.kd-say { padding: 12px 13px 4px; font-size: 14.5px; }
	.kg .kd-why { font-size: 13.5px; }
	.kd-maths { gap: 4px 9px; padding: 8px; }
	.kd-maths b, .kd-maths i { font-size: 15px; }
	.kd-points { font-size: 13.5px; }
	.kd-paper { padding: 9px 11px 11px; font-size: 11.5px; }
	.kd-paper header { font-size: 12.5px; }
	.kd-steps { gap: 3px; margin-inline: 5px; }
	.kd-bar { padding-inline: 8px; }
}
@media (prefers-reduced-motion: reduce) { .kd-new, .kd-hand::before { animation: none !important; } }
`;
