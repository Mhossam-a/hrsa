// Brand palette generator + light/dark mode.
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v))

function hexToRgb(hex) {
	let h = hex.replace("#", "")
	if (h.length === 3) h = h.split("").map((c) => c + c).join("")
	const n = parseInt(h, 16)
	return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}

function rgbToHsl([r, g, b]) {
	r /= 255; g /= 255; b /= 255
	const max = Math.max(r, g, b), min = Math.min(r, g, b)
	let h = 0, s = 0
	const l = (max + min) / 2
	if (max !== min) {
		const d = max - min
		s = l > 0.5 ? d / (2 - max - min) : d / (max + min)
		if (max === r) h = (g - b) / d + (g < b ? 6 : 0)
		else if (max === g) h = (b - r) / d + 2
		else h = (r - g) / d + 4
		h /= 6
	}
	return [h * 360, s * 100, l * 100]
}

function hslToRgb([h, s, l]) {
	h /= 360; s /= 100; l /= 100
	if (s === 0) { const v = Math.round(l * 255); return [v, v, v] }
	const q = l < 0.5 ? l * (1 + s) : l + s - l * s
	const p = 2 * l - q
	const f = (t) => {
		if (t < 0) t += 1
		if (t > 1) t -= 1
		if (t < 1 / 6) return p + (q - p) * 6 * t
		if (t < 1 / 2) return q
		if (t < 2 / 3) return p + (q - p) * (2 / 3 - t) * 6
		return p
	}
	return [f(h + 1 / 3), f(h), f(h - 1 / 3)].map((v) => Math.round(v * 255))
}

export function isHex(v) {
	return typeof v === "string" && /^#(?:[0-9a-fA-F]{3}){1,2}$/.test(v)
}

/** Build a 50..900 scale from one brand color (treated as the 600 shade, the button color). */
export function scale(hex) {
	const [h, s, lRaw] = rgbToHsl(hexToRgb(isHex(hex) ? hex : "#0F766E"))
	const l = clamp(lRaw, 24, 50)
	const tone = (L, sat = s) => hslToRgb([h, clamp(sat, 0, 100), clamp(L, 3, 98)]).join(" ")
	return {
		50: tone(96.5, s * 0.9),
		100: tone(93, s * 0.92),
		200: tone(86, s * 0.95),
		300: tone(76),
		400: tone(Math.min(l + 17, 70)),
		500: tone(l + 8),
		600: tone(l),
		700: tone(l - 7),
		800: tone(l - 14),
		900: tone(l - 21),
	}
}

export function applyBrand(primary, accent) {
	const root = document.documentElement
	const p = scale(primary)
	const a = scale(accent || "#D9480F")
	for (const k of Object.keys(p)) {
		root.style.setProperty(`--brand-${k}`, p[k])
		root.style.setProperty(`--accent-${k}`, a[k])
	}
	const meta = document.querySelector('meta[name="theme-color"]')
	if (meta) meta.setAttribute("content", isHex(primary) ? primary : "#0F766E")
}

let mediaQuery
let currentMode = "auto"

function resolve(mode) {
	if (mode === "dark" || mode === "light") return mode
	return matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"
}

export function setMode(mode, persist = true) {
	currentMode = mode
	if (persist) {
		try { localStorage.setItem("ess.theme", mode) } catch (e) { /* private mode */ }
	}
	document.documentElement.dataset.theme = resolve(mode)
}

export function getMode() {
	try { return localStorage.getItem("ess.theme") || null } catch (e) { return null }
}

export function watchSystemTheme() {
	mediaQuery = matchMedia("(prefers-color-scheme: dark)")
	mediaQuery.addEventListener?.("change", () => {
		if (currentMode === "auto") document.documentElement.dataset.theme = resolve("auto")
	})
}

// defaults so the very first paint already has a palette
applyBrand("#0F766E", "#D9480F")
