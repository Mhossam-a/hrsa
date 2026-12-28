<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from "vue"
import { useRoute, useRouter } from "vue-router"
import { Bell, ChevronRight, TreePalm, Stamp, Wallet, Package, Cake, PartyPopper, CalendarDays, LayoutGrid, Sparkles } from "lucide-vue-next"
import { get } from "@/lib/api"
import { app, hasBuiltin } from "@/lib/store"
import { t, lang } from "@/lib/i18n"
import { fmtDate, fmtMonth, fmtNumber, relative, daysUntil, fmtDateShort } from "@/lib/format"
import { moduleRoute, moduleLabel, docRoute } from "@/lib/modules"
import Avatar from "@/components/Avatar.vue"
import Ring from "@/components/Ring.vue"
import ModuleIcon from "@/components/ModuleIcon.vue"
import StatusChip from "@/components/StatusChip.vue"
import CheckinCard from "@/components/CheckinCard.vue"
import MaskedAmount from "@/components/MaskedAmount.vue"

const route = useRoute()
const router = useRouter()
const data = ref(null)
const loading = ref(true)
const failed = ref(false)

async function load() {
	try {
		data.value = await get("core.dashboard", { lang: lang.value })
		app.approvals = data.value.approvals || 0
		app.unread = data.value.unread || 0
		failed.value = false
	} catch (e) {
		failed.value = true
	} finally {
		loading.value = false
	}
}
let refresh
onMounted(() => {
	load()
	refresh = setInterval(load, 120000)
	document.addEventListener("visibilitychange", onVisible)
})
onBeforeUnmount(() => {
	clearInterval(refresh)
	document.removeEventListener("visibilitychange", onVisible)
})
const onVisible = () => document.visibilityState === "visible" && load()

const greeting = computed(() => {
	void lang.value
	const h = new Date().getHours()
	return h < 5 ? t("hi.night") : h < 12 ? t("hi.morning") : h < 18 ? t("hi.afternoon") : t("hi.evening")
})
const firstName = computed(() => (app.employee?.first_name || app.user?.full_name || "").split(" ")[0])

const mainLeave = computed(() => {
	const rows = (data.value?.leave_balances || []).filter((b) => b.total > 0)
	return rows.find((b) => b.annual) || rows.sort((a, b) => b.total - a.total)[0]
})
const pinned = computed(() => app.modules.filter((m) => m.pin).slice(0, 7))

const events = computed(() => {
	const out = []
	for (const h of data.value?.holidays || []) out.push({ kind: "holiday", date: h.date, title: h.description })
	for (const e of data.value?.events || []) out.push({ kind: e.type, date: e.date, title: e.employee_name, e })
	return out.sort((a, b) => a.date.localeCompare(b.date)).slice(0, 4)
})
const dayLabel = (d) => {
	const n = daysUntil(d)
	return n === 0 ? t("today") : n === 1 ? t("tomorrow") : fmtDateShort(d)
}

const recentLabel = (r) => {
	const m = app.modules.find((x) => x.doctype === r.doctype)
	return m ? moduleLabel(m) : r.doctype === "Leave Application" ? t("mod.leave") : r.doctype
}
const recentModule = (r) => app.modules.find((x) => x.doctype === r.doctype) || app.modules.find((x) => x.key === "leave")

const autoCheckin = computed(() => route.query.checkin === "1")
</script>

<template>
	<div class="px-4 pb-32 safe-top">
		<!-- header -->
		<header class="flex items-center gap-3 pb-4 pt-4">
			<router-link to="/profile" :aria-label="t('tab.me')"><Avatar :name="app.user?.full_name" :src="app.user?.image" :size="46" /></router-link>
			<div class="min-w-0 flex-1">
				<p class="text-[13px] text-muted">{{ greeting }}</p>
				<h1 class="truncate text-xl font-bold leading-tight">{{ firstName }}</h1>
			</div>
			<router-link to="/inbox?tab=notifications" :aria-label="t('tab.inbox')" class="relative grid h-11 w-11 place-items-center rounded-xl border border-line bg-surface shadow-card">
				<Bell :size="21" />
				<span v-if="app.unread" class="absolute -end-0.5 -top-0.5 grid h-5 min-w-5 place-items-center rounded-full bg-accent-500 px-1 text-[11px] font-bold text-white">{{ app.unread > 9 ? "9+" : app.unread }}</span>
			</router-link>
		</header>

		<template v-if="loading">
			<div class="skeleton h-[200px] rounded-[28px]" />
			<div class="mt-4 grid grid-cols-2 gap-3"><div v-for="i in 4" :key="i" class="skeleton h-[112px] rounded-2xl" /></div>
		</template>

		<div v-else-if="failed && !data" class="card p-6 text-center">
			<p class="font-semibold">{{ t("err.load") }}</p>
			<button class="btn btn-primary mt-3" @click="load">{{ t("retry") }}</button>
		</div>

		<template v-else>
			<p v-if="!app.employee" class="mb-3 rounded-2xl bg-warn/10 p-4 text-sm text-warn">{{ t("no_employee") }}</p>

			<CheckinCard v-if="app.home.checkin && data?.checkin" :state="data.checkin" :auto-open="autoCheckin" @changed="(s) => { data.checkin = s; load() }" />

			<!-- stat tiles -->
			<div v-if="app.home.stats" class="mt-4 grid grid-cols-2 gap-3">
				<router-link v-if="hasBuiltin('leave')" to="/leave" class="card flex flex-col gap-3 p-4 active:scale-[0.98]">
					<div class="flex items-center justify-between">
						<span class="tile-brand grid h-9 w-9 place-items-center rounded-[10px]"><TreePalm :size="19" /></span>
						<Ring v-if="mainLeave" :value="mainLeave.remaining / (mainLeave.total || 1)" :size="38" :stroke="5" color="rgb(var(--brand-600))" />
					</div>
					<div>
						<p class="tabular text-2xl font-bold leading-none">{{ mainLeave ? fmtNumber(mainLeave.remaining, 1) : "—" }}</p>
						<p class="mt-1.5 text-[13px] text-muted">{{ mainLeave ? t("tile.leave_of", { type: mainLeave.label }) : t("tile.leave") }}</p>
					</div>
				</router-link>

				<router-link v-if="hasBuiltin('approvals')" to="/inbox" class="card flex flex-col gap-3 p-4 active:scale-[0.98]">
					<div class="flex items-center justify-between">
						<span class="tile-brand grid h-9 w-9 place-items-center rounded-[10px]"><Stamp :size="19" /></span>
						<span v-if="data?.approvals" class="chip bg-bad/12 text-bad">{{ t("tile.new") }}</span>
					</div>
					<div>
						<p class="tabular text-2xl font-bold leading-none">{{ data?.approvals ?? 0 }}</p>
						<p class="mt-1.5 text-[13px] text-muted">{{ t("tile.approvals") }}</p>
					</div>
				</router-link>

				<router-link v-if="hasBuiltin('payslips')" to="/payslips" class="card flex flex-col gap-3 p-4 active:scale-[0.98]">
					<span class="tile-brand grid h-9 w-9 place-items-center rounded-[10px]"><Wallet :size="19" /></span>
					<div v-if="data?.latest_payslip">
						<p class="text-lg font-bold leading-none"><MaskedAmount :value="data.latest_payslip.net_pay" :currency="data.latest_payslip.currency || app.currency" /></p>
						<p class="mt-1.5 text-[13px] text-muted">{{ t("tile.payslip", { month: fmtMonth(data.latest_payslip.end_date) }) }}</p>
					</div>
					<div v-else>
						<p class="text-lg font-bold leading-none">—</p>
						<p class="mt-1.5 text-[13px] text-muted">{{ t("tile.no_payslip") }}</p>
					</div>
				</router-link>

				<router-link v-if="hasBuiltin('custody')" to="/custody" class="card flex flex-col gap-3 p-4 active:scale-[0.98]">
					<span class="tile-brand grid h-9 w-9 place-items-center rounded-[10px]"><Package :size="19" /></span>
					<div>
						<p class="tabular text-2xl font-bold leading-none">{{ (data?.custody?.assets ?? 0) + (data?.custody?.open_advances ?? 0) }}</p>
						<p class="mt-1.5 text-[13px] text-muted">{{ t("tile.custody") }}</p>
					</div>
				</router-link>
			</div>

			<!-- quick access -->
			<div v-if="app.home.quick_access && pinned.length" class="mt-6">
				<div class="mb-3 flex items-center justify-between">
					<h2 class="section-title">{{ t("home.quick") }}</h2>
					<router-link to="/services" class="-my-2 flex items-center gap-0.5 py-2 ps-2 text-sm font-semibold text-brand-600">{{ t("home.all") }} <ChevronRight :size="16" class="rtl:rotate-180" /></router-link>
				</div>
				<div class="grid grid-cols-4 gap-x-2 gap-y-4">
					<router-link v-for="m in pinned" :key="m.id" :to="moduleRoute(m)" class="flex flex-col items-center gap-2 text-center active:scale-95">
						<ModuleIcon :name="m.icon" :color="m.color" :size="54" />
						<span class="line-clamp-2 text-[12px] font-semibold leading-tight">{{ moduleLabel(m) }}</span>
					</router-link>
					<router-link to="/services" class="flex flex-col items-center gap-2 text-center active:scale-95">
						<span class="grid h-[54px] w-[54px] place-items-center rounded-2xl bg-surface-2 text-muted"><LayoutGrid :size="26" /></span>
						<span class="text-[12px] font-semibold">{{ t("home.all") }}</span>
					</router-link>
				</div>
			</div>

			<!-- upcoming -->
			<div v-if="app.home.events && events.length" class="mt-6">
				<h2 class="section-title mb-3">{{ t("home.upcoming") }}</h2>
				<div class="card divide-line">
					<div v-for="(ev, i) in events" :key="i" class="row">
						<Avatar v-if="ev.e?.image" :name="ev.title" :src="ev.e.image" :size="40" />
						<span v-else class="grid h-10 w-10 shrink-0 place-items-center rounded-xl" :class="ev.kind === 'holiday' ? 'tile-brand' : 'bg-accent-500/12 text-accent-700 dark:text-accent-300'">
							<PartyPopper v-if="ev.kind === 'holiday'" :size="20" />
							<Cake v-else-if="ev.kind === 'birthday'" :size="20" />
							<Sparkles v-else :size="20" />
						</span>
						<div class="min-w-0 flex-1">
							<p class="truncate font-semibold">
								<template v-if="ev.kind === 'birthday'">{{ ev.e.is_me ? t("ev.my_birthday") : t("ev.birthday", { name: ev.title }) }}</template>
								<template v-else-if="ev.kind === 'anniversary'">{{ t("ev.anniv", { name: ev.title, y: ev.e.years }) }}</template>
								<template v-else>{{ ev.title }}</template>
							</p>
							<p class="text-[13px] text-muted">{{ fmtDate(ev.date, { weekday: "long", day: "numeric", month: "short" }) }}</p>
						</div>
						<span class="chip bg-surface-2 text-muted">{{ dayLabel(ev.date) }}</span>
					</div>
				</div>
			</div>

			<!-- recent requests -->
			<div v-if="app.home.recent && data?.recent?.length" class="mt-6">
				<h2 class="section-title mb-3">{{ t("home.recent") }}</h2>
				<div class="card divide-line">
					<router-link v-for="r in data.recent" :key="r.doctype + r.name" :to="docRoute(r.doctype, r.name)" class="row active:bg-surface-2">
						<ModuleIcon v-if="recentModule(r)" :name="recentModule(r).icon" :color="recentModule(r).color" :size="40" />
						<div class="min-w-0 flex-1">
							<p class="truncate font-semibold">{{ recentLabel(r) }}</p>
							<p class="truncate text-[13px] text-muted">{{ r.name }} · {{ relative(r.modified) }}</p>
						</div>
						<StatusChip :value="r.status || (r.docstatus === 1 ? 'Submitted' : 'Draft')" />
					</router-link>
				</div>
			</div>
		</template>
	</div>
</template>
