<script setup>
import { computed, onBeforeUnmount, ref } from "vue"
import { ArrowRight, Minus, Plus } from "lucide-vue-next"
import { t } from "@/lib/i18n"
import { addDays, daysLabel, fmtDate, fmtNumber, vibrate } from "@/lib/format"

// "from -> to" with the number of days in between.
// Editable: every date block opens the native date picker, and the -/+ buttons add or remove a day
// (hold to repeat), so the length of a request can always be changed - with or without a date picker.
const props = defineProps({ from: String, to: String, days: [Number, String], color: { type: String, default: "rgb(var(--brand-700))" }, editable: Boolean, busy: Boolean })
const emit = defineEmits(["update:from", "update:to"])

const block = (v) => (v ? { weekday: fmtDate(v, { weekday: "short" }), day: fmtDate(v, { day: "numeric" }), month: fmtDate(v, { month: "short", year: "numeric" }) } : { weekday: "", day: "–", month: "" })
const a = computed(() => block(props.from))
const b = computed(() => block(props.to))
const canShrink = computed(() => !!props.from && !!props.to && props.to > props.from)

// native pickers: tapping works on phones; desktop browsers need showPicker()
const open = (ev) => { try { ev.target.showPicker?.() } catch (e) { /* needs a user gesture: the native tap already handles it */ } }

function shift(n) {
	const base = props.to || props.from
	if (!base) return
	const next = addDays(base, n)
	if (props.from && next < props.from) return false
	emit("update:to", next)
	vibrate(8)
	return true
}
// press and hold keeps adding / removing days
let delay, repeat
function press(n) {
	if (shift(n) === false) return
	delay = setTimeout(() => { repeat = setInterval(() => { if (shift(n) === false) release() }, 110) }, 420)
}
function release() { clearTimeout(delay); clearInterval(repeat) }
onBeforeUnmount(release)

const length = computed(() => (props.days === undefined || props.days === null || props.days === "" ? "–" : fmtNumber(props.days, 1)))
const dayWord = computed(() => t("leave.duration"))
const ready = ref(true)
</script>

<template>
	<div>
		<div class="flex items-stretch gap-2">
			<div class="relative flex-1 rounded-2xl bg-surface/80 px-3 py-3 text-center ring-1 ring-line/70" :class="editable ? 'transition active:scale-[0.97]' : ''">
				<p class="text-[11.5px] font-semibold uppercase tracking-wide text-muted">{{ t("leave.from") }}</p>
				<p class="tabular mt-1 text-[30px] font-extrabold leading-none">{{ a.day }}</p>
				<p class="mt-1.5 text-[12.5px] font-semibold">{{ a.weekday }}</p>
				<p class="text-[12px] text-muted">{{ a.month }}</p>
				<input v-if="editable" type="date" class="absolute inset-0 h-full w-full cursor-pointer opacity-0" :aria-label="t('leave.from')" :value="from" @click="open" @input="emit('update:from', $event.target.value)" />
			</div>
			<div class="flex w-[64px] shrink-0 flex-col items-center justify-center text-center">
				<span class="tabular text-[22px] font-extrabold leading-none transition" :class="busy ? 'opacity-40' : ''" :style="{ color }">{{ length }}</span>
				<span class="mt-1 text-[11.5px] font-medium text-muted">{{ dayWord }}</span>
				<ArrowRight :size="16" class="mt-1.5 text-muted/70 rtl:rotate-180" />
			</div>
			<div class="relative flex-1 rounded-2xl bg-surface/80 px-3 py-3 text-center ring-1 ring-line/70" :class="editable ? 'transition active:scale-[0.97]' : ''">
				<p class="text-[11.5px] font-semibold uppercase tracking-wide text-muted">{{ t("leave.to") }}</p>
				<p class="tabular mt-1 text-[30px] font-extrabold leading-none">{{ b.day }}</p>
				<p class="mt-1.5 text-[12.5px] font-semibold">{{ b.weekday }}</p>
				<p class="text-[12px] text-muted">{{ b.month }}</p>
				<input v-if="editable" type="date" class="absolute inset-0 h-full w-full cursor-pointer opacity-0" :aria-label="t('leave.to')" :value="to" :min="from" @click="open" @input="emit('update:to', $event.target.value)" />
			</div>
		</div>

		<!-- one-tap length adjustment -->
		<div v-if="editable" class="mt-3 flex items-center gap-3 rounded-2xl bg-surface-2 p-1.5">
			<button
				type="button"
				class="grid h-12 w-14 shrink-0 select-none place-items-center rounded-xl bg-surface text-ink shadow-card transition active:scale-95 disabled:opacity-35"
				:disabled="!canShrink"
				:aria-label="t('leave.less')"
				@pointerdown.prevent="press(-1)"
				@pointerup="release"
				@pointerleave="release"
				@pointercancel="release"
				@keydown.enter.prevent="shift(-1)"
				@keydown.space.prevent="shift(-1)"
			>
				<Minus :size="22" :stroke-width="2.4" />
			</button>
			<div class="min-w-0 flex-1 text-center">
				<p class="text-[12px] font-medium text-muted">{{ t("leave.adjust") }}</p>
				<p class="tabular text-[15px] font-bold" :class="busy ? 'opacity-50' : ''">{{ length === "–" ? "–" : daysLabel(days) }}</p>
			</div>
			<button
				type="button"
				class="grid h-12 w-14 shrink-0 select-none place-items-center rounded-xl bg-brand-600 text-white shadow-card transition active:scale-95"
				:aria-label="t('leave.more')"
				@pointerdown.prevent="press(1)"
				@pointerup="release"
				@pointerleave="release"
				@pointercancel="release"
				@keydown.enter.prevent="shift(1)"
				@keydown.space.prevent="shift(1)"
			>
				<Plus :size="22" :stroke-width="2.4" />
			</button>
		</div>
	</div>
</template>
