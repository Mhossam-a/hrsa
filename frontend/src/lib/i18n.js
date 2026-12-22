import { ref, computed } from "vue"
import en from "../locales/en"
import ar from "../locales/ar"

const dictionaries = { en, ar }

export const lang = ref("en")
export const isRtl = computed(() => lang.value === "ar")
export const dir = computed(() => (isRtl.value ? "rtl" : "ltr"))

/** Translate a UI key. Falls back to English, then to the key itself. `{name}` placeholders are replaced. */
export function t(key, vars) {
	let s = dictionaries[lang.value]?.[key] ?? dictionaries.en[key] ?? key
	if (vars) s = s.replace(/\{(\w+)\}/g, (_, k) => (vars[k] ?? ""))
	return s
}

/** Pick the Arabic or English variant of an admin-provided label. */
export function pick(en_, ar_) {
	return lang.value === "ar" && ar_ ? ar_ : en_ || ar_ || ""
}

export function setLang(l, persist = true) {
	lang.value = l === "ar" ? "ar" : "en"
	const root = document.documentElement
	root.lang = lang.value
	root.dir = dir.value
	if (persist) {
		try { localStorage.setItem("ess.lang", lang.value) } catch (e) { /* private mode */ }
	}
}

export function storedLang() {
	try { return localStorage.getItem("ess.lang") } catch (e) { return null }
}

/** stored choice > admin default > phone language */
export function initLang(adminDefault) {
	const stored = storedLang()
	if (stored) return setLang(stored, false)
	if (adminDefault === "ar" || adminDefault === "en") return setLang(adminDefault, false)
	setLang((navigator.language || "en").slice(0, 2) === "ar" ? "ar" : "en", false)
}
