import { reactive } from "vue"
import { t } from "./i18n"

let csrf = null
export const setCsrf = (token) => { csrf = token }

export const net = reactive({ online: navigator.onLine })
window.addEventListener("online", () => (net.online = true))
window.addEventListener("offline", () => (net.online = false))

export class ApiError extends Error {
	constructor(message, status, data) {
		super(message)
		this.status = status
		this.data = data
	}
}

const stripTags = (html = "") => {
	const el = document.createElement("div")
	el.innerHTML = html
	return (el.textContent || "").trim()
}

/** Frappe packs user-facing errors into `_server_messages` (JSON of JSON strings). */
function extractMessage(data, status) {
	try {
		if (data?._server_messages) {
			const msgs = JSON.parse(data._server_messages).map((m) => {
				try { return stripTags(JSON.parse(m).message) } catch (e) { return stripTags(m) }
			})
			if (msgs.length) return msgs.join("\n")
		}
	} catch (e) { /* fall through */ }
	if (data?.message && typeof data.message === "string") return stripTags(data.message)
	if (data?.exception) return String(data.exception).split(":").slice(1).join(":").trim() || data.exception
	return status ? `HTTP ${status}` : "Network error"
}

let onUnauthorized = () => {}
export const setUnauthorizedHandler = (fn) => { onUnauthorized = fn }

const TIMEOUT = 30000 // a stalled connection must end in an error the user can retry, not an endless skeleton

async function request(url, init) {
	let res
	const ctl = new AbortController()
	const timer = setTimeout(() => ctl.abort(), TIMEOUT)
	try {
		res = await fetch(url, { credentials: "same-origin", signal: ctl.signal, ...init })
	} catch (e) {
		throw new ApiError(ctl.signal.aborted ? "timeout" : "offline", 0, null)
	} finally {
		clearTimeout(timer)
	}
	let data = null
	try { data = await res.json() } catch (e) { /* non-JSON body */ }
	if (!res.ok) {
		if (res.status === 401 || (res.status === 403 && data?.exc_type === "AuthenticationError")) onUnauthorized()
		throw new ApiError(extractMessage(data, res.status), res.status, data)
	}
	return data
}

// "core.bootstrap" is a method of the mobile app's own API; a name that starts with "frappe." is Frappe's
const API = "ksa_leave_tickets.ksa_mobile_app.api."
const path = (method) => `/api/method/${method.startsWith("frappe.") ? "" : API}${method}`

/** GET a whitelisted method. Objects are sent as JSON strings, like Frappe's own client. */
export async function get(method, params = {}) {
	const qs = new URLSearchParams()
	for (const [k, v] of Object.entries(params)) {
		if (v === undefined || v === null || v === "") continue
		qs.set(k, typeof v === "object" ? JSON.stringify(v) : v)
	}
	const q = qs.toString()
	const data = await request(path(method) + (q ? `?${q}` : ""), { headers: { Accept: "application/json" } })
	return data?.message
}

/** POST a whitelisted method with a JSON body. */
export async function post(method, body = {}) {
	const data = await request(path(method), {
		method: "POST",
		headers: { "Content-Type": "application/json", Accept: "application/json", "X-Frappe-CSRF-Token": csrf || "" },
		body: JSON.stringify(body),
	})
	return data?.message
}

export async function login(usr, pwd) {
	const data = await request("/api/method/login", {
		method: "POST",
		headers: { "Content-Type": "application/json", Accept: "application/json" },
		body: JSON.stringify({ usr, pwd }),
	})
	return data
}

export async function logout() {
	try {
		await request("/api/method/logout", {
			method: "POST",
			headers: { "Content-Type": "application/json", "X-Frappe-CSRF-Token": csrf || "" },
			body: "{}",
		})
	} catch (e) { /* session already gone */ }
}

/** Upload through Frappe's own upload_file (native permission checks). */
export async function upload(file, { doctype, docname, isPrivate = true } = {}) {
	const fd = new FormData()
	fd.append("file", file, file.name)
	fd.append("is_private", isPrivate ? "1" : "0")
	if (doctype) fd.append("doctype", doctype)
	if (docname) fd.append("docname", docname)
	const data = await request("/api/method/upload_file", {
		method: "POST",
		headers: { "X-Frappe-CSRF-Token": csrf || "" },
		body: fd,
	})
	return data?.message
}

export const errorText = (e) => (e?.message === "offline" ? null : e?.message === "timeout" ? t("err.timeout") : e?.message || String(e))
