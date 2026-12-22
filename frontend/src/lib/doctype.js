import { get } from "./api"
import { lang, t } from "./i18n"
import { app } from "./store"
import { fmtDate, fmtDateTime, fmtTime, fmtMoney, fmtNumber } from "./format"

const cache = new Map()

/** Field/section metadata of a DocType (already permission- and language-aware), memoised per language. */
export function getMeta(doctype) {
	const key = `${doctype}:${lang.value}`
	if (!cache.has(key)) {
		cache.set(
			key,
			get("engine.meta", { doctype, lang: lang.value }).catch((e) => {
				cache.delete(key)
				throw e
			}),
		)
	}
	return cache.get(key)
}
export const clearMeta = () => cache.clear()

export const isEmpty = (v) => v === null || v === undefined || v === "" || (Array.isArray(v) && !v.length)

const frappeStub = () => ({
	boot: { user: { roles: [] } },
	user: { has_role: () => true },
	user_roles: [],
	datetime: { get_today: () => new Date().toISOString().slice(0, 10) },
})

/** Evaluates Frappe's depends_on / mandatory_depends_on / read_only_depends_on expressions. */
export function evalDepends(expr, doc) {
	if (!expr) return true
	try {
		if (expr.startsWith("eval:")) {
			// Function() bodies are sloppy-mode, so `with` is allowed here
			// eslint-disable-next-line no-new-func
			return !!new Function("doc", "frappe", "parent", "__", `with (doc) { return (${expr.slice(5)}) }`)(
				doc,
				frappeStub(),
				doc,
				(s) => s,
			)
		}
		return !!doc[expr]
	} catch (e) {
		return true
	}
}

export function flatFields(meta) {
	return meta.sections.flatMap((s) => s.fields)
}

const STRIP = /<[^>]*>/g
export const stripHtml = (s) => String(s ?? "").replace(STRIP, "").trim()

/** Text shown for a stored value (view mode, list cards, child-table summaries). */
export function displayValue(f, v, { titles = {}, doc = {} } = {}) {
	if (isEmpty(v) && v !== 0) return ""
	switch (f.fieldtype) {
		case "Check":
			return v ? t("yes") : t("no")
		case "Date":
			return fmtDate(v)
		case "Datetime":
			return fmtDateTime(v)
		case "Time":
			return fmtTime(`2000-01-01 ${v}`)
		case "Currency": {
			const code = f.options && doc[f.options] ? doc[f.options] : doc.currency || app.currency
			return fmtMoney(v, code)
		}
		case "Int":
		case "Float":
			return fmtNumber(v, f.precision ? +f.precision : 2)
		case "Percent":
			return `${fmtNumber(v, 1)}%`
		case "Select":
			return f.options?.find((o) => o.value === v)?.label || v
		case "Link":
			return titles[f.fieldname] || v
		case "Rating":
			return "★".repeat(Math.round(v * 5)) + "☆".repeat(5 - Math.round(v * 5))
		case "Text Editor":
		case "HTML Editor":
			return stripHtml(v)
		default:
			return String(v)
	}
}

/** Visible / read-only / required flags of one field, given the current document state. */
export function fieldState(f, doc, { docstatus = 0, isNew = false, locked = [] } = {}) {
	const visible = evalDepends(f.depends_on, doc)
	let readOnly = !!f.read_only || locked.includes(f.fieldname)
	if (docstatus === 1 && !f.allow_on_submit) readOnly = true
	if (docstatus === 2) readOnly = true
	if (f.set_only_once && !isNew && !isEmpty(doc[f.fieldname])) readOnly = true
	if (f.read_only_depends_on && evalDepends(f.read_only_depends_on, doc)) readOnly = true
	const required = !!f.reqd || (f.mandatory_depends_on ? evalDepends(f.mandatory_depends_on, doc) : false)
	return { visible, readOnly, required }
}
