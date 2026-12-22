import { reactive } from "vue"

export const toasts = reactive([])
let id = 0

export function toast(text, type = "info", ms = 3200) {
	if (!text) return
	const item = { id: ++id, text, type }
	toasts.push(item)
	setTimeout(() => {
		const i = toasts.findIndex((t) => t.id === item.id)
		if (i >= 0) toasts.splice(i, 1)
	}, ms)
}
export const toastOk = (t) => toast(t, "ok")
export const toastError = (t) => toast(t, "bad", 4800)
