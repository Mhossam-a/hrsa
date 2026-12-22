import { reactive } from "vue"
import { get, setCsrf } from "./api"
import { applyBrand } from "./theme"
import { initLang } from "./i18n"
import { setServerTimeZone } from "./format"

export const app = reactive({
	booted: false,
	loggedIn: false,
	user: null,
	employee: null,
	branding: { title: "ESS Hub", primary: "#0F766E", accent: "#D9480F", tile_style: "Unified", theme: "auto", language: "auto" },
	home: { checkin: true, stats: true, quick_access: true, events: true, recent: true },
	modules: [],
	isAdmin: false,
	features: {},
	currency: null,
	firstDay: "Monday",
	unread: 0,
	approvals: 0,
	error: null,
	offlineBoot: false, // the first request failed because of the network (not because the session ended)
})

const raw = (() => {
	try { return JSON.parse(document.getElementById("ess-boot")?.textContent || "null") } catch (e) { return null }
})()

export const bootData = raw

/** Apply the public (guest-safe) branding that the server injected into the page. */
export function applyPublicBoot(boot) {
	if (!boot) return
	if (boot.csrf_token) setCsrf(boot.csrf_token)
	if (boot.branding) {
		app.branding = { ...app.branding, ...boot.branding }
		applyBrand(app.branding.primary, app.branding.accent)
		initLang(app.branding.language)
	}
}

export async function loadSession() {
	app.error = null
	const data = await get("core.bootstrap")
	setCsrf(data.csrf_token)
	app.user = data.user
	app.employee = data.employee
	app.branding = { ...app.branding, ...data.branding }
	app.modules = data.modules
	app.isAdmin = data.is_admin
	app.features = data.features
	app.home = data.home || app.home
	app.currency = data.currency
	app.firstDay = data.first_day_of_week
	if (data.time_zone) setServerTimeZone(data.time_zone)
	app.unread = data.unread
	app.loggedIn = true
	applyBrand(app.branding.primary, app.branding.accent)
	document.title = app.branding.title
	return data
}

export function resetSession() {
	app.loggedIn = false
	app.user = null
	app.employee = null
	app.modules = []
}

export const builtin = (key) => app.modules.find((m) => m.type === "builtin" && m.key === key)
export const hasBuiltin = (key) => !!builtin(key)
export const docModule = (doctype) => app.modules.find((m) => m.type === "doctype" && m.doctype === doctype)
