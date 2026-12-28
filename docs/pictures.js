// Takes the pictures of docs/wiki again, for example after the look of a screen changes.
//   WIKI_SITE=http://site:8000 WIKI_USER=hr@example.com WIKI_PASSWORD=… node docs/pictures.js [name …]
// The site needs example data (never real employees) and a user whose language is Arabic.
// docs/pictures.json lists the pictures. "marks" are the fields that get a number on the picture,
// in the order of the table under it on the page.
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const { WIKI_SITE: SITE, WIKI_USER, WIKI_PASSWORD, WIKI_EMPLOYEE, WIKI_EMPLOYEE_PASSWORD, WIKI_OUT } = process.env;
const OUT = WIKI_OUT || path.join(__dirname, "wiki", "images");
const only = process.argv.slice(2);
const pictures = JSON.parse(fs.readFileSync(path.join(__dirname, "pictures.json"), "utf8"))
	.filter((x) => !only.length || only.includes(x.name));

const CSS = `
	.wiki-mark { display: inline-flex; align-items: center; justify-content: center; min-width: 20px; height: 20px;
		padding: 0 5px; margin-inline-end: 6px; border-radius: 10px; background: #1d3557; color: #fff;
		font: 700 12px/1 Tajawal, "IBM Plex Sans Arabic", Arial, sans-serif; vertical-align: middle; flex: none; }
	.wiki-mark.over { position: absolute; z-index: 2000; margin: 0; box-shadow: 0 0 0 2px #fff; }
	.page-head, .form-tabs-list, .navbar, .sticky-top { position: static !important; }
	.form-footer, #alert-container, .offcanvas-overlay { display: none !important; }
	* { caret-color: transparent !important; animation-duration: 0s !important; transition-duration: 0s !important; }`;
const ALONE = `.form-section, .form-page, .form-layout, .layout-main-section { border: 0 !important; box-shadow: none !important; }
	.body-sidebar-container, .layout-side-section, .page-head, .form-dashboard, .form-message { display: none !important; }
	.layout-main-section-wrapper { max-width: 100% !important; flex: 1 !important; }`;

async function login(context, user, password) {
	const page = await context.newPage();
	await page.goto(`${SITE}/login`, { waitUntil: "domcontentloaded" });
	const status = await page.evaluate(async ([usr, pwd]) => (await fetch("/api/method/login", {
		method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ usr, pwd }),
	})).status, [user, password]);
	if (status !== 200) throw new Error(`login as ${user}: ${status}`);
	await page.evaluate(() => localStorage.setItem("ksa_hr_settings_show_all", "1"));
	// one page first: pages opened at the same moment after a login each make their own request token
	await page.goto(`${SITE}/desk`, { waitUntil: "domcontentloaded" });
	await page.waitForTimeout(2500);
	await page.close();
}

// numbers beside the labels; a mark is a field of the form, "column:x" of a table, "css:selector" (over the
// corner of an element) or "in:selector" (before its text)
function put_marks(marks) {
	const missing = [];
	const seen = (el) => el && el.getClientRects().length && getComputedStyle(el).visibility !== "hidden";
	const tag = (n, over) => Object.assign(document.createElement("span"), { className: `wiki-mark${over ? " over" : ""}`, textContent: n });
	marks.forEach((mark, i) => {
		if (!mark) return;
		const n = i + 1;
		if (/^(css|in|text):/.test(mark)) {
			const el = !mark.startsWith("text:")
				? [...document.querySelectorAll(mark.slice(mark.indexOf(":") + 1))].find(seen)
				: [...document.querySelectorAll("button, a, h1, h2, h3, h4, label, span, div")].filter((x) => seen(x) && x.textContent.trim() === mark.slice(5)).pop();
			if (!el) return missing.push(mark);
			if (!mark.startsWith("css:")) {
				el.style.overflow = "visible";
				return el.prepend(tag(n));
			}
			const box = el.getBoundingClientRect();
			const badge = tag(n, true);
			badge.style.top = `${box.top + scrollY - 12}px`;
			badge.style.left = `${box.right + scrollX - 7}px`;
			return document.body.append(badge);
		}
		const dialog = [...document.querySelectorAll(".modal.show")].pop();
		const root = dialog || document.querySelector(".page-container:not([style*='display: none']) .form-page, .page-container:not([style*='display: none'])") || document;
		if (mark.startsWith("column:")) {
			const cell = [...root.querySelectorAll(`.grid-heading-row [data-fieldname="${mark.slice(7)}"]`)].find(seen);
			if (!cell) return missing.push(mark);
			return (cell.querySelector(".static-area") || cell).prepend(tag(n));
		}
		if (mark.startsWith("row:")) {
			const cell = [...document.querySelectorAll(`.grid-row-open [data-fieldname="${mark.slice(4)}"]`)].find(seen);
			const text = cell && [...cell.querySelectorAll(".label-area, .control-label")].find(seen);
			if (!text) return missing.push(mark);
			return text.prepend(tag(n));
		}
		const field = [...root.querySelectorAll(`[data-fieldname="${mark}"]`)].find((x) => seen(x) && !x.closest(".grid-row, .grid-heading-row"));
		const label = field && [...field.querySelectorAll(".label-area, .control-label")].find(seen);
		if (label) label.prepend(tag(n));
		else if (field) {
			const badge = tag(n, true);
			if (getComputedStyle(field).position === "static") field.style.position = "relative";
			field.style.marginTop = "18px";
			badge.style.top = "-20px";
			badge.style.insetInlineStart = "0";
			field.append(badge);
		} else missing.push(mark);
	});
	return missing;
}

function find_box(shot) {
	const boxes = [];
	const add = (el) => { const r = el && el.getBoundingClientRect(); if (r && r.width && r.height) boxes.push(r); };
	const frm = window.cur_frm;
	if (shot.crop === "tab") add(document.querySelector(".form-page .tab-pane.active"));
	if (!shot.crop) (shot.sections || []).forEach((name) => add(frm.fields_dict[name].wrapper instanceof HTMLElement ? frm.fields_dict[name].wrapper : frm.fields_dict[name].wrapper[0]));
	if (shot.crop !== "tab") (shot.fields || []).forEach((name) => add(frm.fields_dict[name].$wrapper[0]));
	(shot.boxes || []).forEach((css) => [...document.querySelectorAll(css)].filter((el) => el.getClientRects().length).forEach(add));
	if (!boxes.length) return null;
	const pad = shot.pad ?? (shot.crop === "fields" ? 14 : 0);
	const left = Math.min(...boxes.map((b) => b.left)) + scrollX - pad, top = Math.min(...boxes.map((b) => b.top)) + scrollY - pad;
	const right = Math.max(...boxes.map((b) => b.right)) + scrollX + pad, bottom = Math.max(...boxes.map((b) => b.bottom)) + scrollY + pad;
	const x = Math.max(0, left), y = Math.max(0, top);
	return { x, y, width: Math.min(right, document.documentElement.scrollWidth) - x, height: Math.min(bottom - y, shot.max || 1e5) };
}

async function take(contexts, shot) {
	const phone = !!shot.phone;
	const page = await contexts[phone ? "phone" : shot.employee ? "employee" : "desk"].newPage();
	const errors = [];
	page.on("pageerror", (e) => errors.push(String(e).slice(0, 160)));
	await page.setViewportSize(phone ? { width: 390, height: shot.height || 844 } : { width: shot.width || 1000, height: shot.height || 5000 });
	// "url" is a page outside the desk, for example a printed contract
	await page.goto(SITE + (shot.url || (phone ? "/ess" : "/desk") + shot.path), { waitUntil: "domcontentloaded" });
	if (shot.path_form !== false && !phone && (shot.sections || shot.tab || shot.fields)) await page.waitForFunction(() => window.cur_frm && cur_frm.layout && cur_frm.doc, null, { timeout: 40000 });
	await page.waitForTimeout(shot.wait || 3500);
	await page.addStyleTag({ content: CSS + (shot.alone === false || phone ? "" : ALONE) + (shot.css || "") });
	if (shot.tab) await page.evaluate((tab) => { const t = cur_frm.layout.tabs.find((x) => x.df.fieldname === tab); t.set_active(); }, shot.tab);
	if (shot.open) await page.evaluate((names) => names.forEach((n) => cur_frm.fields_dict[n].collapse(false)), shot.open);
	for (const step of shot.steps || []) {
		if (step.click) await page.locator(step.click).first().click({ timeout: 8000 });
		if (step.fill) await page.locator(step.fill[0]).first().fill(step.fill[1]);
		if (step.run) await page.evaluate(step.run);
		await page.waitForTimeout(step.wait || 900);
	}
	await page.evaluate(() => {
		document.activeElement?.blur();
		scrollTo(0, 0);
		// the address of the test site is no use to the reader
		const texts = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
		while (texts.nextNode()) if (texts.currentNode.data.includes(location.origin)) texts.currentNode.data = texts.currentNode.data.replaceAll(location.origin, "https://your-site.com");
	});
	await page.waitForTimeout(500);
	const missing = await page.evaluate(put_marks, shot.marks || []);
	await page.waitForTimeout(150);
	const clip = await page.evaluate(find_box, shot);
	await page.screenshot({ path: path.join(OUT, `${shot.name}.png`), ...(clip ? { clip, fullPage: true } : {}) });
	if (shot.after) await page.evaluate(shot.after);
	const ok = !missing.length && !errors.length;
	console.log(`${ok ? "ok  " : "LOOK"} ${shot.name} ${clip ? `${Math.round(clip.width)}x${Math.round(clip.height)}` : ""} ${missing.length ? `not found: ${missing.join(", ")}` : ""} ${errors.join(" | ")}`);
	await page.close();
	return ok;
}

(async () => {
	fs.mkdirSync(OUT, { recursive: true });
	const browser = await chromium.launch();
	const contexts = { desk: await browser.newContext({ deviceScaleFactor: 2, locale: "ar" }) };
	await login(contexts.desk, WIKI_USER, WIKI_PASSWORD);
	if (pictures.some((x) => x.phone)) {
		contexts.phone = await browser.newContext({ deviceScaleFactor: 2, isMobile: true, hasTouch: true, locale: "ar" });
		await login(contexts.phone, WIKI_EMPLOYEE, WIKI_EMPLOYEE_PASSWORD);
	}
	if (pictures.some((x) => x.employee)) {
		contexts.employee = await browser.newContext({ deviceScaleFactor: 2, locale: "ar" });
		await login(contexts.employee, WIKI_EMPLOYEE, WIKI_EMPLOYEE_PASSWORD);
	}
	const queue = [...pictures];
	let bad = 0;
	await Promise.all([1, 2, 3].map(async () => {
		while (queue.length) {
			const shot = queue.shift();
			try { bad += (await take(contexts, shot)) ? 0 : 1; } catch (e) { bad += 1; console.log(`FAIL ${shot.name} ${String(e).slice(0, 300)}`); }
		}
	}));
	await browser.close();
	process.exitCode = bad ? 1 : 0;
})();
