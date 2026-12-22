import { t, pick } from "./i18n"

const ROUTES = {
	attendance: "/attendance",
	leave: "/leave",
	payslips: "/payslips",
	custody: "/custody",
	approvals: "/inbox",
	holidays: "/holidays",
}

export const docRoute = (doctype, name) =>
	`/m/${encodeURIComponent(doctype)}` + (name ? `/${encodeURIComponent(name)}` : "")

export function moduleRoute(m) {
	return m.type === "builtin" ? ROUTES[m.key] || "/" : docRoute(m.doctype)
}

export function moduleLabel(m) {
	const own = pick(m.label, m.label_ar)
	if (m.type === "builtin") return own || t(`mod.${m.key}`)
	return own || m.doctype
}

export const GROUP_ORDER = ["Main", "Requests", "Finance", "HR", "Assets", "Other"]
