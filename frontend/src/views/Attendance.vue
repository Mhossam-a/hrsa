<script setup>
import { ref, computed, watch, onMounted } from "vue"
import { ChevronLeft, ChevronRight, Clock, LogIn, LogOut, FilePen } from "lucide-vue-next"
import { get } from "@/lib/api"
import { app, docModule } from "@/lib/store"
import { t, lang } from "@/lib/i18n"
import { fmtMonth, fmtDate, fmtNumber, fmtHM, parse } from "@/lib/format"
import { docRoute } from "@/lib/modules"
import PageHeader from "@/components/PageHeader.vue"
import Sheet from "@/components/Sheet.vue"
import StatusChip from "@/components/StatusChip.vue"

const today = new Date()
const year = ref(today.getFullYear())
const month = ref(today.getMonth() + 1)
const data = ref(null)
const loading = ref(true)
const selected = ref(null)

async function load() {
	loading.value = true
	try { data.value = await get("attendance.month", { year: year.value, month: month.value }) }
	finally { loading.value = false }
}
onMounted(load)
watch([year, month], load)

function shift(delta) {
	let m = month.value + delta, y = year.value
	if (m < 1) { m = 12; y-- } else if (m > 12) { m = 1; y++ }
	month.value = m; year.value = y
}
const isCurrent = computed(() => year.value === today.getFullYear() && month.value === today.getMonth() + 1)

// week layout honours System Settings -> first day of the week
const startIndex = computed(() => ({ Sunday: 0, Monday: 1, Saturday: 6 })[app.firstDay] ?? 1)
const weekdays = computed(() => {
	void lang.value
	const base = new Date(2024, 0, 7) // a Sunday
	return Array.from({ length: 7 }, (_, i) => {
		const d = new Date(base); d.setDate(base.getDate() + ((startIndex.value + i) % 7))
		return fmtDate(d, { weekday: "short" })
	})
})
const cells = computed(() => {
	if (!data.value) return []
	const first = parse(data.value.days[0].date)
	const lead = (first.getDay() - startIndex.value + 7) % 7
	return [...Array(lead).fill(null), ...data.value.days]
})

const TONE = {
	Present: "bg-ok/15 text-ok",
	"Work From Home": "bg-ok/15 text-ok",
	Absent: "bg-bad/15 text-bad",
	"On Leave": "bg-info/15 text-info",
	"Half Day": "bg-warn/15 text-warn",
	Holiday: "bg-slate-500/12 text-slate-600 dark:text-slate-300",
	"No Record": "text-muted",
}
const cellClass = (d) => (d.status ? TONE[d.status] || "" : "text-muted")
const dayNum = (d) => parse(d.date).getDate()
const isToday = (d) => d.date === data.value.today

const stats = computed(() => {
	const s = data.value?.summary
	if (!s) return []
	return [
		{ k: "present", v: s.present, c: "text-ok" },
		{ k: "absent", v: s.absent, c: "text-bad" },
		{ k: "leave", v: s.leave, c: "text-info" },
		{ k: "late", v: s.late, c: "text-warn" },
		{ k: "hours", v: fmtNumber(s.hours, 1), c: "text-brand-600" },
	]
})
const corrections = computed(() => docModule("Attendance Request"))
</script>

<template>
	<div class="pb-32">
		<PageHeader :title="t('mod.attendance')" :back="false" />

		<div class="px-4">
			<div class="mb-4 flex items-center justify-between rounded-2xl border border-line bg-surface p-1.5 shadow-card">
				<button class="grid h-10 w-10 place-items-center rounded-xl active:bg-surface-2" @click="shift(-1)"><ChevronLeft :size="20" class="rtl:rotate-180" /></button>
				<p class="font-bold">{{ fmtMonth(new Date(year, month - 1, 1)) }}</p>
				<button class="grid h-10 w-10 place-items-center rounded-xl active:bg-surface-2 disabled:opacity-30" :disabled="isCurrent" @click="shift(1)"><ChevronRight :size="20" class="rtl:rotate-180" /></button>
			</div>

			<div class="mb-4 grid grid-cols-5 gap-2">
				<div v-for="s in stats" :key="s.k" class="card px-1 py-2.5 text-center">
					<p class="tabular text-lg font-bold leading-none" :class="s.c">{{ s.v }}</p>
					<p class="mt-1.5 text-[11px] font-medium text-muted">{{ t(`att.${s.k}`) }}</p>
				</div>
			</div>

			<div class="card p-3">
				<div class="mb-1 grid grid-cols-7 text-center text-[11px] font-semibold text-muted">
					<span v-for="w in weekdays" :key="w" class="py-1.5">{{ w }}</span>
				</div>
				<div v-if="loading" class="grid grid-cols-7 gap-1.5"><div v-for="i in 35" :key="i" class="skeleton aspect-square rounded-xl" /></div>
				<div v-else class="grid grid-cols-7 gap-1.5">
					<template v-for="(d, i) in cells" :key="i">
						<span v-if="!d" />
						<button
							v-else
							class="relative aspect-square rounded-xl text-sm font-semibold transition active:scale-90"
							:class="[cellClass(d), isToday(d) ? 'ring-2 ring-brand-500' : '']"
							@click="selected = d"
						>
							{{ dayNum(d) }}
							<span v-if="d.late" class="absolute bottom-1 start-1/2 h-1 w-1 -translate-x-1/2 rounded-full bg-warn" />
						</button>
					</template>
				</div>
				<div class="mt-3 flex flex-wrap gap-x-4 gap-y-1.5 border-t border-line pt-3 text-[11px] text-muted">
					<span v-for="k in ['Present', 'Absent', 'On Leave', 'Half Day', 'Holiday']" :key="k" class="flex items-center gap-1.5">
						<span class="h-2.5 w-2.5 rounded-[4px]" :class="TONE[k].split(' ')[0]" /> {{ t(`st.${k}`) }}
					</span>
				</div>
			</div>

			<router-link v-if="corrections" :to="docRoute('Attendance Request') + '/new'" class="btn btn-soft mt-4 w-full">
				<FilePen :size="18" /> {{ t("att.request") }}
			</router-link>
		</div>

		<Sheet :model-value="!!selected" :title="selected ? fmtDate(selected.date, { weekday: 'long', day: 'numeric', month: 'long' }) : ''" @update:model-value="selected = null">
			<div v-if="selected" class="space-y-4">
				<div class="flex flex-wrap items-center gap-2">
					<StatusChip v-if="selected.status" :value="selected.status" />
					<span v-if="selected.holiday" class="chip bg-slate-500/12 text-slate-600 dark:text-slate-300">{{ selected.holiday }}</span>
					<span v-if="selected.leave_type" class="chip bg-info/12 text-info">{{ selected.leave_type }}</span>
					<span v-if="selected.late" class="chip bg-warn/14 text-warn">{{ t("att.late") }}</span>
					<span v-if="selected.provisional" class="chip bg-surface-2 text-muted">{{ t("att.provisional") }}</span>
				</div>
				<div v-if="selected.in || selected.out" class="grid grid-cols-3 gap-2">
					<div class="rounded-2xl bg-surface-2 p-3 text-center"><LogIn :size="18" class="mx-auto text-ok" /><p class="tabular mt-1 font-bold">{{ fmtHM(selected.in) || "—" }}</p><p class="text-[11px] text-muted">{{ t("checkin.in") }}</p></div>
					<div class="rounded-2xl bg-surface-2 p-3 text-center"><LogOut :size="18" class="mx-auto text-bad" /><p class="tabular mt-1 font-bold">{{ fmtHM(selected.out) || "—" }}</p><p class="text-[11px] text-muted">{{ t("checkin.out") }}</p></div>
					<div class="rounded-2xl bg-surface-2 p-3 text-center"><Clock :size="18" class="mx-auto text-brand-600" /><p class="tabular mt-1 font-bold">{{ selected.hours ? fmtNumber(selected.hours, 1) : "—" }}</p><p class="text-[11px] text-muted">{{ t("att.hours_short") }}</p></div>
				</div>
				<div v-if="selected.logs.length" class="divide-line overflow-hidden rounded-2xl border border-line">
					<div v-for="(l, i) in selected.logs" :key="i" class="flex items-center justify-between px-4 py-3">
						<span class="flex items-center gap-2 font-semibold" :class="l.log_type === 'IN' ? 'text-ok' : 'text-bad'">
							<component :is="l.log_type === 'IN' ? LogIn : LogOut" :size="17" class="rtl:-scale-x-100" /> {{ l.log_type === "IN" ? t("checkin.in") : t("checkin.out") }}
						</span>
						<span class="tabular text-muted">{{ fmtHM(l.time) }}</span>
					</div>
				</div>
				<p v-else-if="!selected.status || selected.status === 'No Record'" class="py-2 text-center text-sm text-muted">{{ t("att.no_logs") }}</p>
			</div>
		</Sheet>
	</div>
</template>
