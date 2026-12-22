import { t } from "./i18n"
import { displayValue, flatFields, isEmpty } from "./doctype"
import { fmtDate, fmtDateShort, range } from "./format"

/** Pairs shown as one "period" fact instead of two separate dates. */
const RANGES = [
	["from_date", "to_date"],
	["start_date", "end_date"],
]

/**
 * The few facts a request is about (dates, amounts ...), taken from the admin's choice or the
 * server's automatic pick. A from/to pair becomes one wide "period" tile.
 */
export function buildFacts(meta, doc, titles = {}) {
	const byName = Object.fromEntries(flatFields(meta).map((f) => [f.fieldname, f]))
	const names = meta.summary_fields || []
	const skip = new Set()
	const facts = []
	for (const name of names) {
		const f = byName[name]
		if (skip.has(name) || !f || f.fieldtype === "Table" || (isEmpty(doc[name]) && doc[name] !== 0)) continue
		const pair = RANGES.find(([a]) => a === name)
		if (pair && names.includes(pair[1]) && !isEmpty(doc[pair[1]])) {
			const [a, b] = [doc[pair[0]], doc[pair[1]]]
			skip.add(pair[1])
			facts.push({
				key: name,
				consumes: [pair[0], pair[1]],
				label: t("form.period"),
				value: a === b ? fmtDate(a) : range(fmtDateShort(a), fmtDate(b)),
				wide: true,
			})
			continue
		}
		facts.push({ key: name, consumes: [name], label: f.label, value: displayValue(f, doc[name], { titles, doc }), wide: false })
	}
	return facts.slice(0, 4)
}

/** Name + job line of the employee a request belongs to (when the document has one). */
export function personOf(doc, title) {
	const name = doc.employee_name
	if (!name) return null
	const job = [doc.designation, doc.department].filter(Boolean).join(" · ")
	return { name, job, isTitle: !title || title === name || title === doc.name }
}

export const TONE_VAR = {
	ok: "--ok",
	warn: "--warn",
	bad: "--bad",
	info: "--info",
	brand: "--brand-600",
	neutral: "--muted",
}
/** Soft gradient used behind a card header, tinted by the status tone. */
export const toneWash = (tone) => `linear-gradient(160deg, rgb(var(${TONE_VAR[tone] || "--muted"}) / 0.16), rgb(var(${TONE_VAR[tone] || "--muted"}) / 0.02) 70%)`
export const toneColor = (tone) => `rgb(var(${TONE_VAR[tone] || "--muted"}))`
export const toneTint = (tone, alpha = 0.16) => `rgb(var(${TONE_VAR[tone] || "--muted"}) / ${alpha})`

const PALETTE = ["#0F766E", "#0369A1", "#B45309", "#BE123C", "#0E7490", "#4D7C0F", "#C2410C", "#475569"]
/** A stable colour per name (leave types ...), so the same type looks the same everywhere. */
export function nameColor(name) {
	let h = 0
	for (const ch of String(name || "")) h = (h * 31 + ch.charCodeAt(0)) >>> 0
	return PALETTE[h % PALETTE.length]
}
