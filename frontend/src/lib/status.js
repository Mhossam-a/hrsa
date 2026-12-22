import { t } from "./i18n"

const OK = ["approved", "paid", "completed", "complete", "active", "submitted", "resolved", "present", "delivered", "done", "received", "accepted", "published", "claimed", "fully paid", "work from home", "success"]
const WARN = ["open", "draft", "pending", "unpaid", "to deliver", "to bill", "in progress", "waiting", "on hold", "hold", "requested", "pending approval", "replied", "to receive", "partly paid", "unclaimed"]
const BAD = ["rejected", "cancelled", "canceled", "overdue", "expired", "failed", "absent", "declined", "lost", "stopped", "inactive", "no record"]
const INFO = ["returned", "transferred", "on leave", "half day", "partly claimed and returned", "closed", "holiday", "issued"]

const STYLE = { success: "ok", danger: "bad", warning: "warn", info: "info", primary: "brand" }
const COLOR = { green: "ok", red: "bad", orange: "warn", yellow: "warn", blue: "info", "light-blue": "info", purple: "brand", cyan: "info", gray: "neutral", grey: "neutral" }

/** ok | warn | bad | info | brand | neutral */
export function tone(label, style, color) {
	if (style && STYLE[String(style).toLowerCase()]) return STYLE[String(style).toLowerCase()]
	if (color && COLOR[String(color).toLowerCase()]) return COLOR[String(color).toLowerCase()]
	const l = String(label || "").toLowerCase()
	if (OK.includes(l)) return "ok"
	if (BAD.includes(l)) return "bad"
	if (WARN.includes(l)) return "warn"
	if (INFO.includes(l)) return "info"
	return "neutral"
}

export const TONE_CLASS = {
	ok: "bg-ok/[.13] text-ok",
	warn: "bg-warn/[.14] text-warn",
	bad: "bg-bad/[.12] text-bad",
	info: "bg-info/[.12] text-info",
	brand: "bg-brand-500/[.12] text-brand-700 dark:text-brand-200",
	neutral: "bg-surface-2 text-muted",
}

/** Localised label for the well-known statuses; unknown values are shown as they are. */
export function statusLabel(value) {
	const key = `st.${value}`
	const s = t(key)
	return s === key ? value : s
}
