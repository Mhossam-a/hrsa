import { ref } from "vue"

export const installEvent = ref(null)
export const isStandalone = ref(matchMedia("(display-mode: standalone)").matches || !!navigator.standalone)
export const isIOS = /iphone|ipad|ipod/i.test(navigator.userAgent)

window.addEventListener("beforeinstallprompt", (e) => {
	e.preventDefault()
	installEvent.value = e
})
window.addEventListener("appinstalled", () => {
	isStandalone.value = true
	installEvent.value = null
})

export async function promptInstall() {
	if (!installEvent.value) return false
	installEvent.value.prompt()
	const choice = await installEvent.value.userChoice
	installEvent.value = null
	return choice.outcome === "accepted"
}
