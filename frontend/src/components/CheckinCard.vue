<script setup>
import { ref, computed, onMounted, onBeforeUnmount, watch } from "vue"
import { LogIn, LogOut, MapPin, Clock, Check, LoaderCircle, Navigation, CircleAlert, ShieldCheck } from "lucide-vue-next"
import { post, errorText } from "@/lib/api"
import { t } from "@/lib/i18n"
import { fmtTime, fmtDate, fmtHM, fmtDuration, vibrate, parse, timeParts } from "@/lib/format"
import { toastError } from "@/lib/toast"
import { useGeo, haversine } from "@/composables/useGeo"
import Sheet from "./Sheet.vue"

const props = defineProps({ state: Object, autoOpen: Boolean })
const emit = defineEmits(["changed"])

const now = ref(new Date())
const fetchedAt = ref(Date.now())
let timer
onMounted(() => { timer = setInterval(() => (now.value = new Date()), 1000) })
onBeforeUnmount(() => clearInterval(timer))
watch(() => props.state, () => (fetchedAt.value = Date.now()))

const running = computed(() => !!props.state?.open_since)
const isIn = computed(() => props.state?.next_type !== "OUT")
const worked = computed(() => {
	const base = props.state?.worked_seconds || 0
	return base + (running.value ? Math.floor((Date.now() - fetchedAt.value) / 1000) : 0)
})
const hms = computed(() => {
	void now.value
	const d = fmtDuration(worked.value)
	return [d.h, d.m, d.s].map((n) => String(n).padStart(2, "0")).join(":")
})
const lastOut = computed(() => [...(props.state?.logs || [])].reverse().find((l) => l.log_type === "OUT"))
const hasLogsToday = computed(() => (props.state?.logs || []).length > 0)

// ---------------------------------------------------------------- sheet
const open = ref(false)
const busy = ref(false)
const done = ref(null)
const { geo, locate } = useGeo()
const needsLocation = computed(() => props.state?.require_location)
const fence = computed(() => props.state?.geofence)
const distance = computed(() =>
	fence.value?.enabled && geo.status === "ok" ? Math.round(haversine(geo.lat, geo.lon, fence.value.lat, fence.value.lon)) : null,
)
const inside = computed(() => distance.value === null || distance.value - Math.min(geo.accuracy || 0, 100) <= fence.value.radius)
const canConfirm = computed(() => {
	if (busy.value) return false
	if (needsLocation.value && geo.status !== "ok") return false
	if (distance.value !== null && !inside.value && !fence.value.allow_outside) return false
	return true
})

async function openSheet() {
	done.value = null
	open.value = true
	vibrate(8)
	if (needsLocation.value || navigator.geolocation) locate()
}

async function confirm() {
	busy.value = true
	try {
		const res = await post("attendance.checkin", {
			latitude: geo.status === "ok" ? geo.lat : undefined,
			longitude: geo.status === "ok" ? geo.lon : undefined,
			accuracy: geo.accuracy ?? undefined,
		})
		vibrate([18, 40, 18])
		done.value = res
		emit("changed", res.state)
		setTimeout(() => { open.value = false }, 1500)
	} catch (e) {
		toastError(errorText(e) || t("err.offline"))
	} finally {
		busy.value = false
	}
}

watch(() => props.autoOpen, (v) => { if (v && props.state?.enabled) openSheet() }, { immediate: true })
</script>

<template>
	<section
		class="relative overflow-hidden rounded-[22px] p-5 hero-brand shadow-float"
	>
		<svg class="pointer-events-none absolute -end-10 -top-10 opacity-[.13]" width="220" height="220" viewBox="0 0 220 220" fill="none">
			<circle cx="110" cy="110" r="108" stroke="white" stroke-width="2" />
			<circle cx="110" cy="110" r="76" stroke="white" stroke-width="2" />
			<circle cx="110" cy="110" r="44" stroke="white" stroke-width="2" />
		</svg>

		<div class="relative flex items-start justify-between gap-3">
			<div>
				<p class="text-sm font-medium text-white/75">{{ fmtDate(now, { weekday: "long", day: "numeric", month: "long" }) }}</p>
				<p class="tabular mt-1 flex items-baseline gap-1.5 leading-none tracking-tight">
					<span class="text-[44px] font-bold">{{ timeParts(now).main }}</span>
					<span class="text-lg font-semibold text-white/80">{{ timeParts(now).period }}</span>
				</p>
			</div>
			<span
				class="mt-1 inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 text-xs font-semibold backdrop-blur"
			>
				<span class="h-2 w-2 rounded-full" :class="running ? 'animate-pulse bg-white' : 'bg-white/60'" />
				{{ running ? t("checkin.working") : hasLogsToday ? t("checkin.done_today") : t("checkin.not_yet") }}
			</span>
		</div>

		<div class="relative mt-5 flex items-end justify-between gap-3">
			<div class="min-w-0 space-y-1.5 text-sm">
				<p v-if="running" class="flex items-center gap-1.5 text-white/90">
					<Clock :size="15" />
					{{ t("checkin.since", { time: fmtTime(state.open_since) }) }}
				</p>
				<p v-else-if="lastOut" class="flex items-center gap-1.5 text-white/90">
					<Check :size="15" />
					{{ t("checkin.left_at", { time: fmtTime(lastOut.time) }) }}
				</p>
				<p v-if="hasLogsToday || running" class="tabular text-2xl font-bold leading-none">{{ hms }}</p>
				<p v-if="state?.shift" class="flex items-center gap-1.5 text-xs text-white/70">
					<Clock :size="13" />
					<bdi>{{ state.shift.name }}</bdi> · <bdi>{{ fmtHM(state.shift.start) }}</bdi> – <bdi>{{ fmtHM(state.shift.end) }}</bdi>
				</p>
			</div>

			<button
				v-if="state?.enabled"
				class="group relative grid h-[84px] w-[84px] shrink-0 place-items-center rounded-full bg-white shadow-float transition active:scale-95"
				:class="isIn ? 'text-ok' : 'text-bad'"
				:aria-label="isIn ? t('checkin.in') : t('checkin.out')"
				@click="openSheet"
			>
				<span class="absolute inset-0 animate-pulse-ring rounded-full" :class="isIn ? 'bg-ok/40' : 'bg-bad/40'" />
				<span class="relative flex flex-col items-center gap-0.5">
					<component :is="isIn ? LogIn : LogOut" :size="28" class="rtl:-scale-x-100" />
					<span class="text-[11px] font-bold">{{ isIn ? t("checkin.in") : t("checkin.out") }}</span>
				</span>
			</button>
		</div>
	</section>

	<Sheet v-model="open" :title="done ? undefined : isIn ? t('checkin.sheet_in') : t('checkin.sheet_out')">
		<div v-if="done" class="flex flex-col items-center py-8">
			<span class="grid h-24 w-24 animate-pop place-items-center rounded-full bg-ok/15 text-ok">
				<svg width="52" height="52" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round">
					<path d="M5 12.5l4.5 4.5L19 7.5" stroke-dasharray="26" stroke-dashoffset="26" class="animate-draw" />
				</svg>
			</span>
			<p class="mt-4 text-xl font-bold">{{ done.log_type === "IN" ? t("checkin.ok_in") : t("checkin.ok_out") }}</p>
			<p class="tabular mt-1 text-muted">{{ fmtTime(done.time, true) }}</p>
			<p v-if="done.outside" class="mt-3 flex items-center gap-1.5 rounded-xl bg-warn/10 px-3 py-2 text-sm text-warn">
				<CircleAlert :size="16" /> {{ t("checkin.outside_flag") }}
			</p>
		</div>

		<div v-else class="space-y-4 pb-1">
			<div class="rounded-2xl bg-surface-2 p-4 text-center">
				<p class="tabular text-4xl font-bold">{{ fmtTime(now, true) }}</p>
				<p class="mt-1 text-sm text-muted">{{ fmtDate(now, { weekday: "long", day: "numeric", month: "long", year: "numeric" }) }}</p>
			</div>

			<div class="flex items-start gap-3 rounded-2xl border border-line p-4">
				<span
					class="grid h-11 w-11 shrink-0 place-items-center rounded-xl"
					:class="geo.status === 'ok' ? (inside ? 'bg-ok/15 text-ok' : 'bg-warn/15 text-warn') : geo.status === 'locating' ? 'bg-brand-500/10 text-brand-600' : 'bg-bad/10 text-bad'"
				>
					<LoaderCircle v-if="geo.status === 'locating'" :size="22" class="animate-spin" />
					<ShieldCheck v-else-if="geo.status === 'ok' && inside" :size="22" />
					<MapPin v-else :size="22" />
				</span>
				<div class="min-w-0 flex-1">
					<p class="font-semibold">
						<template v-if="geo.status === 'locating'">{{ t("geo.locating") }}</template>
						<template v-else-if="geo.status === 'ok' && distance !== null">
							{{ inside ? t("geo.inside") : t("geo.outside") }}
						</template>
						<template v-else-if="geo.status === 'ok'">{{ t("geo.found") }}</template>
						<template v-else-if="geo.status === 'idle'">{{ t("geo.optional") }}</template>
						<template v-else>{{ t("geo.denied") }}</template>
					</p>
					<p class="mt-0.5 text-sm text-muted">
						<template v-if="geo.status === 'ok'">
							<span v-if="distance !== null">{{ t("geo.distance", { m: distance, r: fence.radius }) }} · </span>
							{{ t("geo.accuracy", { m: geo.accuracy }) }}
						</template>
						<template v-else-if="geo.status === 'locating'">{{ t("geo.wait") }}</template>
						<template v-else-if="needsLocation">{{ t("geo.required_hint") }}</template>
						<template v-else>{{ t("geo.skip_hint") }}</template>
					</p>
					<button
						v-if="!['locating', 'ok'].includes(geo.status)"
						class="btn btn-soft mt-3 h-9 px-3 text-sm"
						@click="locate"
					>
						<Navigation :size="16" /> {{ t("geo.retry") }}
					</button>
				</div>
			</div>

			<p v-if="distance !== null && !inside && !fence.allow_outside" class="rounded-xl bg-bad/10 px-3 py-2.5 text-sm font-medium text-bad">
				{{ t("geo.blocked", { r: fence.radius }) }}
			</p>
		</div>

		<template v-if="!done" #footer>
			<button class="btn btn-lg w-full text-white" :class="isIn ? 'bg-ok' : 'bg-bad'" :disabled="!canConfirm" @click="confirm">
				<LoaderCircle v-if="busy" :size="20" class="animate-spin" />
				<component :is="isIn ? LogIn : LogOut" v-else :size="20" class="rtl:-scale-x-100" />
				{{ isIn ? t("checkin.confirm_in") : t("checkin.confirm_out") }}
			</button>
		</template>
	</Sheet>
</template>
