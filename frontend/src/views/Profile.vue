<script setup>
import { ref, computed, onMounted } from "vue"
import { useRouter } from "vue-router"
import { Moon, Sun, SunMoon, Languages, LogOut, KeyRound, Download, Settings2, ExternalLink, Mail, Phone, Briefcase, CalendarDays, UserCheck, Building2, LoaderCircle, Smartphone, IdCard } from "lucide-vue-next"
import { get, post, logout, errorText } from "@/lib/api"
import { app, resetSession } from "@/lib/store"
import { t, lang, setLang } from "@/lib/i18n"
import { setMode, getMode } from "@/lib/theme"
import { fmtDate } from "@/lib/format"
import { installEvent, isStandalone, isIOS, promptInstall } from "@/lib/pwa"
import { toastOk, toastError } from "@/lib/toast"
import Avatar from "@/components/Avatar.vue"
import Segmented from "@/components/Segmented.vue"
import Sheet from "@/components/Sheet.vue"

const router = useRouter()
const prof = ref(null)
const mode = ref(getMode() || "auto")
const pwOpen = ref(false)
const pw = ref({ old: "", next: "", again: "" })
const busy = ref(false)
const installHelp = ref(false)

onMounted(async () => { prof.value = (await get("core.profile")).employee })

const emp = computed(() => prof.value || app.employee)
const rows = computed(() => {
	const e = emp.value
	if (!e) return []
	return [
		e.employee_number || e.name ? { icon: IdCard, label: t("pro.id"), value: e.employee_number || e.name } : null,
		e.department ? { icon: Building2, label: t("pro.department"), value: e.department } : null,
		e.reports_to_name ? { icon: UserCheck, label: t("pro.manager"), value: e.reports_to_name } : null,
		e.date_of_joining ? { icon: CalendarDays, label: t("pro.joined"), value: fmtDate(e.date_of_joining) } : null,
		e.company_email || e.personal_email ? { icon: Mail, label: t("pro.email"), value: e.company_email || e.personal_email } : null,
		e.cell_number ? { icon: Phone, label: t("pro.phone"), value: e.cell_number, ltr: true } : null,
		e.branch ? { icon: Briefcase, label: t("pro.branch"), value: e.branch } : null,
	].filter(Boolean)
})

const modes = computed(() => [
	{ value: "auto", label: t("pro.auto") },
	{ value: "light", label: t("pro.light") },
	{ value: "dark", label: t("pro.dark") },
])
const setTheme = (m) => { mode.value = m; setMode(m) }

async function changePw() {
	if (pw.value.next.length < 8) return toastError(t("pro.pw_short"))
	if (pw.value.next !== pw.value.again) return toastError(t("pro.pw_mismatch"))
	busy.value = true
	try {
		await post("frappe.core.doctype.user.user.update_password", { old_password: pw.value.old, new_password: pw.value.next, logout_all_sessions: 0 })
		toastOk(t("pro.pw_ok"))
		pwOpen.value = false
		pw.value = { old: "", next: "", again: "" }
	} catch (e) { toastError(errorText(e)) } finally { busy.value = false }
}

async function install() {
	if (installEvent.value) await promptInstall()
	else installHelp.value = true
}
async function signOut() {
	await logout()
	resetSession()
	router.replace("/login")
}
</script>

<template>
	<div class="px-4 pb-32 safe-top">
		<header class="pb-4 pt-5"><h1 class="text-2xl font-bold">{{ t("tab.me") }}</h1></header>

		<section class="relative overflow-hidden rounded-[22px] p-5 hero-brand shadow-float">
			<svg class="pointer-events-none absolute -end-12 -top-12 opacity-[.13]" width="200" height="200" viewBox="0 0 200 200" fill="none"><circle cx="100" cy="100" r="98" stroke="white" stroke-width="2" /><circle cx="100" cy="100" r="62" stroke="white" stroke-width="2" /></svg>
			<div class="relative flex items-center gap-4">
				<Avatar :name="app.user?.full_name" :src="app.user?.image" :size="68" on-dark />
				<div class="min-w-0">
					<h2 class="truncate text-xl font-bold">{{ emp?.employee_name || app.user?.full_name }}</h2>
					<p class="truncate text-white/80">{{ emp?.designation || app.user?.name }}</p>
					<p v-if="emp?.company" class="truncate text-sm text-white/65">{{ emp.company }}</p>
				</div>
			</div>
		</section>

		<section v-if="rows.length" class="card divide-line mt-4">
			<div v-for="r in rows" :key="r.label" class="row">
				<span class="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-surface-2 text-muted"><component :is="r.icon" :size="18" /></span>
				<span class="text-muted">{{ r.label }}</span>
				<span class="ms-auto min-w-0 truncate font-semibold" :dir="r.ltr ? 'ltr' : undefined">{{ r.value }}</span>
			</div>
		</section>

		<h2 class="section-title mb-3 mt-6">{{ t("pro.preferences") }}</h2>
		<section class="card space-y-4 p-4">
			<div>
				<p class="mb-2 flex items-center gap-2 text-sm font-semibold"><Languages :size="17" class="text-muted" /> {{ t("pro.language") }}</p>
				<Segmented :model-value="lang" :options="[{ value: 'ar', label: 'العربية' }, { value: 'en', label: 'English' }]" @update:model-value="setLang" />
			</div>
			<div>
				<p class="mb-2 flex items-center gap-2 text-sm font-semibold"><SunMoon :size="17" class="text-muted" /> {{ t("pro.theme") }}</p>
				<Segmented :model-value="mode" :options="modes" @update:model-value="setTheme" />
			</div>
		</section>

		<h2 class="section-title mb-3 mt-6">{{ t("pro.account") }}</h2>
		<section class="card divide-line">
			<button v-if="!isStandalone" class="row w-full text-start" @click="install"><Download :size="20" class="text-brand-600" /><span class="flex-1 font-semibold">{{ t("pro.install") }}</span></button>
			<button class="row w-full text-start" @click="pwOpen = true"><KeyRound :size="20" class="text-muted" /><span class="flex-1 font-semibold">{{ t("pro.password") }}</span></button>
			<router-link v-if="app.isAdmin" to="/admin" class="row"><Settings2 :size="20" class="text-muted" /><span class="flex-1 font-semibold">{{ t("admin.title") }}</span></router-link>
			<a v-if="app.isAdmin" href="/app" class="row"><ExternalLink :size="20" class="text-muted" /><span class="flex-1 font-semibold">{{ t("pro.desk") }}</span></a>
			<button class="row w-full text-start text-bad" @click="signOut"><LogOut :size="20" class="rtl:-scale-x-100" /><span class="flex-1 font-semibold">{{ t("pro.logout") }}</span></button>
		</section>

		<p class="mt-6 text-center text-xs text-muted">{{ app.branding.title }} · v{{ app.version || "0.1" }}</p>

		<Sheet v-model="pwOpen" :title="t('pro.password')">
			<div class="space-y-4">
				<div><label class="label">{{ t("pro.pw_old") }}</label><input v-model="pw.old" type="password" class="input" autocomplete="current-password" /></div>
				<div><label class="label">{{ t("pro.pw_new") }}</label><input v-model="pw.next" type="password" class="input" autocomplete="new-password" /></div>
				<div><label class="label">{{ t("pro.pw_again") }}</label><input v-model="pw.again" type="password" class="input" autocomplete="new-password" /></div>
			</div>
			<template #footer>
				<button class="btn btn-primary btn-lg w-full" :disabled="busy || !pw.old || !pw.next" @click="changePw"><LoaderCircle v-if="busy" :size="19" class="animate-spin" /> {{ t("form.save") }}</button>
			</template>
		</Sheet>

		<Sheet v-model="installHelp" :title="t('pro.install')">
			<div class="flex items-start gap-3"><Smartphone :size="26" class="mt-0.5 shrink-0 text-brand-600" /><p class="text-muted">{{ isIOS ? t("pro.install_ios") : t("pro.install_other") }}</p></div>
		</Sheet>
	</div>
</template>
