import "@fontsource/ibm-plex-sans-arabic/400.css"
import "@fontsource/ibm-plex-sans-arabic/500.css"
import "@fontsource/ibm-plex-sans-arabic/600.css"
import "@fontsource/ibm-plex-sans-arabic/700.css"
import "./styles/main.css"

import { createApp } from "vue"
import App from "./App.vue"
import router, { updateState } from "./router"
import { app, applyPublicBoot, bootData, loadSession, resetSession } from "./lib/store"
import { get, setUnauthorizedHandler } from "./lib/api"
import { setMode, getMode, watchSystemTheme, applyBrand } from "./lib/theme"
import { storedLang, setLang, initLang } from "./lib/i18n"

async function start() {
	if (bootData) applyPublicBoot(bootData)
	else {
		// dev server: no server-rendered shell, ask the API instead
		try {
			applyPublicBoot(await get("core.public_boot"))
		} catch (e) { /* offline */ }
	}

	setMode(getMode() || app.branding.theme || "auto", false)
	watchSystemTheme()

	if (bootData ? bootData.logged_in : true) {
		try {
			await loadSession()
			// Frappe user language is only a hint when nothing was chosen in the app
			if (!storedLang() && app.branding.language === "auto" && app.user.language) {
				const l = app.user.language.slice(0, 2)
				if (l === "ar" || l === "en") setLang(l, false)
			}
		} catch (e) {
			// no network is not a logout: keep the session and offer a retry instead of the login screen
			if (e?.status === 0) app.offlineBoot = true
			else resetSession()
		}
	}

	setUnauthorizedHandler(() => {
		if (!app.loggedIn) return
		resetSession()
		router.replace({ path: "/login", query: { redirect: router.currentRoute.value.fullPath } })
	})

	app.booted = true
	createApp(App).use(router).mount("#app")

	if ("serviceWorker" in navigator && import.meta.env.PROD) {
		const hadController = !!navigator.serviceWorker.controller
		navigator.serviceWorker.addEventListener("controllerchange", () => { if (hadController) updateState.ready = true })
		window.addEventListener("load", () => {
			navigator.serviceWorker.register("/ess/sw.js", { scope: "/ess" }).catch(() => {})
		})
	}
}

start()
