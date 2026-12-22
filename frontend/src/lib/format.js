import { lang } from "./i18n"

const loc = () => (lang.value === "ar" ? "ar-EG-u-nu-latn-ca-gregory" : "en-GB")

/** Parse "YYYY-MM-DD" or "YYYY-MM-DD HH:mm:ss(.ffffff)" as *local* time. */
export function parse(v) {
	if (!v) return null
	if (v instanceof Date) return v
	const s = String(v)
	const m = s.match(/^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2})(?::(\d{2}))?)?/)
	if (!m) {
		const d = new Date(s)
		return isNaN(d) ? null : d
	}
	return new Date(+m[1], +m[2] - 1, +m[3], +(m[4] || 0), +(m[5] || 0), +(m[6] || 0))
}

export const iso = (d) =>
	`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`

/** "YYYY-MM-DD" + n days (calendar math in local time, safe across DST changes). */
export function addDays(v, n) {
	const d = parse(v)
	if (!d) return ""
	d.setDate(d.getDate() + n)
	return iso(d)
}

export function fmtDate(v, opts = { day: "numeric", month: "short", year: "numeric" }) {
	const d = parse(v)
	return d ? new Intl.DateTimeFormat(loc(), opts).format(d) : ""
}
export const fmtDateShort = (v) => fmtDate(v, { day: "numeric", month: "short" })
export const fmtWeekday = (v) => fmtDate(v, { weekday: "long" })
export const fmtMonth = (v) => fmtDate(v, { month: "long", year: "numeric" })

export function fmtTime(v, seconds = false) {
	const d = parse(v)
	if (!d) return ""
	return new Intl.DateTimeFormat(loc(), {
		hour: "2-digit",
		minute: "2-digit",
		second: seconds ? "2-digit" : undefined,
		hour12: true,
	}).format(d)
}
export function fmtDateTime(v) {
	const d = parse(v)
	return d ? `${fmtDate(d, { day: "numeric", month: "short" })} · ${fmtTime(d)}` : ""
}
/** "HH:mm" string -> localized 12h time */
export function fmtHM(hm) {
	if (!hm) return ""
	const [h, m] = hm.split(":").map(Number)
	return fmtTime(new Date(2000, 0, 1, h, m))
}

export function fmtNumber(v, digits = 2) {
	if (v === null || v === undefined || v === "") return ""
	return new Intl.NumberFormat(loc(), { maximumFractionDigits: digits }).format(+v)
}

export function fmtMoney(v, currency) {
	if (v === null || v === undefined || v === "") return ""
	try {
		return new Intl.NumberFormat(loc(), {
			style: "currency",
			currency: currency || "USD",
			maximumFractionDigits: 2,
		}).format(+v)
	} catch (e) {
		return fmtNumber(v)
	}
}

export function fmtDuration(seconds) {
	const s = Math.max(0, Math.floor(seconds || 0))
	return { h: Math.floor(s / 3600), m: Math.floor((s % 3600) / 60), s: s % 60 }
}

/* Server datetimes ("2026-12-20 23:55:48") are wall-clock times in the site's time zone, not
 * the phone's. Comparing them with Date.now() needs the real instant, or a phone in another
 * zone sees "in 3 hours" for something saved a minute ago. */
let serverTimeZone = null
export function setServerTimeZone(tz) {
	try {
		new Intl.DateTimeFormat("en-US", { timeZone: tz })
		serverTimeZone = tz
	} catch (e) {
		serverTimeZone = null
	}
}

/** Offset (ms) of a time zone from UTC at a given instant. */
function zoneOffset(tz, ts) {
	const parts = new Intl.DateTimeFormat("en-US", {
		timeZone: tz, hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit",
		hour: "2-digit", minute: "2-digit", second: "2-digit",
	}).formatToParts(new Date(ts))
	const get = (t) => +parts.find((p) => p.type === t).value
	return Date.UTC(get("year"), get("month") - 1, get("day"), get("hour"), get("minute"), get("second")) - ts
}

/** The instant of a server datetime string (falls back to local time when the zone is unknown). */
export function serverInstant(v) {
	const d = parse(v)
	if (!d || !serverTimeZone || v instanceof Date) return d
	const wall = Date.UTC(d.getFullYear(), d.getMonth(), d.getDate(), d.getHours(), d.getMinutes(), d.getSeconds())
	let ts = wall - zoneOffset(serverTimeZone, wall)
	ts = wall - zoneOffset(serverTimeZone, ts) // second pass settles DST edges
	return new Date(ts)
}

export function relative(v) {
	const d = serverInstant(v)
	if (!d) return ""
	const diff = (d.getTime() - Date.now()) / 1000
	const rtf = new Intl.RelativeTimeFormat(loc(), { numeric: "auto" })
	const abs = Math.abs(diff)
	if (abs < 60) return rtf.format(Math.round(diff), "second")
	if (abs < 3600) return rtf.format(Math.round(diff / 60), "minute")
	if (abs < 86400) return rtf.format(Math.round(diff / 3600), "hour")
	if (abs < 86400 * 30) return rtf.format(Math.round(diff / 86400), "day")
	return fmtDate(d)
}

export function daysUntil(v) {
	const d = parse(v)
	if (!d) return 0
	const a = new Date(); a.setHours(0, 0, 0, 0)
	d.setHours(0, 0, 0, 0)
	return Math.round((d - a) / 86400000)
}

export const initials = (name = "") =>
	name.trim().split(/\s+/).slice(0, 2).map((p) => p[0]).join("").toUpperCase()

export function vibrate(ms = 12) {
	try { navigator.vibrate?.(ms) } catch (e) { /* unsupported */ }
}

/** {main: "05:28", period: "PM"} so the AM/PM marker can be rendered small. */
export function timeParts(v, seconds = false) {
	const d = parse(v)
	if (!d) return { main: "", period: "" }
	const parts = new Intl.DateTimeFormat(loc(), { hour: "2-digit", minute: "2-digit", second: seconds ? "2-digit" : undefined, hour12: true }).formatToParts(d)
	const period = parts.find((p) => p.type === "dayPeriod")?.value || ""
	const main = parts.filter((p) => ["hour", "minute", "second", "literal"].includes(p.type)).map((p) => p.value).join("").trim()
	return { main, period }
}

/** "1 day" / "3 days" / "يوم" / "يومان" / "٣ أيام" / "12 يومًا" - the number of days with the right grammar. */
export function daysLabel(n) {
	const v = Number(n)
	if (!Number.isFinite(v)) return ""
	const num = fmtNumber(v, 1)
	if (lang.value === "ar") {
		if (v === 0.5) return "نصف يوم"
		if (v === 1) return "يوم"
		if (v === 2) return "يومان"
		if (Number.isInteger(v) && v >= 3 && v <= 10) return `${num} أيام`
		return Number.isInteger(v) ? `${num} يومًا` : `${num} يوم`
	}
	return v <= 1 && v > 0 ? `${num} day` : `${num} days`
}

/** Range arrow that points the way the text reads (RTL: leftwards). Wrapped in isolates so mixed numbers keep their order. */
export const rangeArrow = () => (lang.value === "ar" ? "\u2190" : "\u2192")
/** "6 Dec -> 8 Dec" with the arrow and both dates kept in reading order in either direction. */
export const range = (a, b) => `\u2068${a}\u2069 ${rangeArrow()} \u2068${b}\u2069`
