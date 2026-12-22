const rgb = (name) => `rgb(var(--${name}) / <alpha-value>)`
const scale = (prefix) =>
	Object.fromEntries([50, 100, 200, 300, 400, 500, 600, 700, 800, 900].map((n) => [n, rgb(`${prefix}-${n}`)]))

/** @type {import('tailwindcss').Config} */
export default {
	content: ["./index.html", "./src/**/*.{vue,js}"],
	darkMode: ["class", '[data-theme="dark"]'],
	theme: {
		extend: {
			fontFamily: {
				sans: ['"IBM Plex Sans Arabic"', "system-ui", "-apple-system", "Segoe UI", "Roboto", "sans-serif"],
			},
			colors: {
				brand: scale("brand"),
				accent: scale("accent"),
				bg: rgb("bg"),
				surface: rgb("surface"),
				"surface-2": rgb("surface-2"),
				line: rgb("line"),
				ink: rgb("ink"),
				muted: rgb("muted"),
				ok: rgb("ok"),
				warn: rgb("warn"),
				bad: rgb("bad"),
				info: rgb("info"),
			},
			borderRadius: { "4xl": "2rem" },
			opacity: { 8: "0.08", 12: "0.12", 14: "0.14" },
			boxShadow: {
				card: "0 1px 2px rgb(15 23 32 / 0.05), 0 2px 8px -4px rgb(15 23 32 / 0.08)",
				float: "0 12px 32px -12px rgb(15 23 32 / 0.30)",
			},
			keyframes: {
				pulseRing: {
					"0%": { transform: "scale(1)", opacity: "0.55" },
					"100%": { transform: "scale(1.65)", opacity: "0" },
				},
				shimmer: { "100%": { transform: "translateX(100%)" } },
				pop: { "0%": { transform: "scale(0.6)", opacity: "0" }, "60%": { transform: "scale(1.08)" }, "100%": { transform: "scale(1)", opacity: "1" } },
				draw: { to: { strokeDashoffset: "0" } },
			},
			animation: {
				"pulse-ring": "pulseRing 2.2s cubic-bezier(0.2, 0.6, 0.3, 1) infinite",
				pop: "pop 0.45s cubic-bezier(0.2, 0.9, 0.3, 1.2) both",
				draw: "draw 0.6s 0.15s ease-out forwards",
			},
		},
	},
	plugins: [],
}
