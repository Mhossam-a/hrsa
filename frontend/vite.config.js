import { defineConfig } from "vite"
import vue from "@vitejs/plugin-vue"
import { VitePWA } from "vite-plugin-pwa"
import path from "path"

// The build lands in the Frappe app's public folder and is committed, so installing the
// app on a bench never needs Node. Assets are served by Frappe from /assets/ksa_leave_tickets/mobile/.
export default defineConfig(({ command }) => ({
	base: command === "build" ? "/assets/ksa_leave_tickets/mobile/" : "/",
	plugins: [
		vue(),
		VitePWA({
			strategies: "injectManifest",
			srcDir: "src",
			filename: "sw.js",
			manifest: false, // served dynamically from /ess/manifest.webmanifest
			injectRegister: false,
			injectManifest: {
				globPatterns: ["**/*.{js,css,woff2,png,svg}"],
				// precache entries must point at the real asset URLs, not at /ess/<file>
				modifyURLPrefix: { "": "/assets/ksa_leave_tickets/mobile/" },
				maximumFileSizeToCacheInBytes: 3 * 1024 * 1024,
			},
		}),
	],
	resolve: { alias: { "@": path.resolve(__dirname, "src") } },
	build: {
		outDir: "../ksa_leave_tickets/public/mobile",
		emptyOutDir: true,
		target: "es2019",
		chunkSizeWarningLimit: 700,
	},
	server: {
		port: 8081,
		proxy: {
			"^/(api|assets|files|private|login)": { target: "http://127.0.0.1:8000", changeOrigin: false },
		},
	},
}))
