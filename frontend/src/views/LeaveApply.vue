<script setup>
import { ref, computed, watch, onMounted } from "vue"
import { useRouter } from "vue-router"
import { LoaderCircle, Send, UserCheck, CircleAlert, ArrowRight, Info } from "lucide-vue-next"
import { get, post, errorText } from "@/lib/api"
import { t, lang } from "@/lib/i18n"
import { iso, fmtNumber } from "@/lib/format"
import { nameColor } from "@/lib/detail"
import { toastOk, toastError } from "@/lib/toast"
import PageHeader from "@/components/PageHeader.vue"
import ModuleIcon from "@/components/ModuleIcon.vue"
import DateRange from "@/components/DateRange.vue"

const router = useRouter()
const ov = ref(null)
const form = ref({ leave_type: "", from_date: iso(new Date()), to_date: iso(new Date()), half_day: false, half_day_date: "", description: "" })
const preview = ref(null)
const busy = ref(false)
const checking = ref(false)

onMounted(async () => {
	ov.value = await get("leave.overview", { lang: lang.value })
	const first = ov.value.leave_types.find((x) => !x.is_lwp) || ov.value.leave_types[0]
	if (first) form.value.leave_type = first.name
})

watch(() => form.value.from_date, (v) => { if (form.value.to_date < v) form.value.to_date = v })

let timer
function refreshPreview() {
	const f = form.value
	if (!f.leave_type || !f.from_date || !f.to_date) return
	clearTimeout(timer)
	checking.value = true
	timer = setTimeout(async () => {
		try {
			preview.value = await get("leave.preview", {
				leave_type: f.leave_type,
				from_date: f.from_date,
				to_date: f.to_date,
				half_day: f.half_day ? 1 : 0,
				half_day_date: f.half_day ? f.half_day_date || f.from_date : undefined,
				lang: lang.value,
			})
		} catch (e) { preview.value = null } finally { checking.value = false }
	}, 280)
}
watch(form, refreshPreview, { deep: true })
watch(ov, refreshPreview)

const noDays = computed(() => !!preview.value && !preview.value.error && Number(preview.value.days) <= 0)
const valid = computed(() => form.value.leave_type && form.value.from_date && form.value.to_date && (!preview.value || !preview.value.error) && !preview.value?.overlap && !noDays.value)
const blocked = computed(() => preview.value && (preview.value.sufficient === false || !!preview.value.problem))
const selected = computed(() => ov.value?.leave_types.find((x) => x.name === form.value.leave_type))
const color = computed(() => nameColor(form.value.leave_type))
// the balance on the day the leave starts: a leave in January is taken from the balance of the new year
const before = computed(() => (selected.value && !selected.value.is_lwp ? preview.value?.remaining ?? selected.value.remaining ?? null : null))
// how much of that balance is left after this request
const left = computed(() => (before.value && preview.value?.after !== null && preview.value?.after !== undefined ? Math.max(0, Math.min(1, preview.value.after / before.value)) : null))

async function submit() {
	busy.value = true
	try {
		const f = form.value
		const res = await post("leave.apply", {
			leave_type: f.leave_type,
			from_date: f.from_date,
			to_date: f.to_date,
			description: f.description,
			half_day: f.half_day ? 1 : 0,
			half_day_date: f.half_day ? f.half_day_date || f.from_date : undefined,
			leave_approver: ov.value.approver.leave_approver || undefined,
		})
		toastOk(t("leave.sent", { name: res.name }))
		router.replace("/leave")
	} catch (e) {
		toastError(errorText(e))
	} finally { busy.value = false }
}
</script>

<template>
	<div class="pb-36">
		<PageHeader :title="t('leave.apply')" />
		<div v-if="!ov" class="space-y-3 px-4"><div v-for="i in 4" :key="i" class="skeleton h-20 rounded-2xl" /></div>

		<div v-else class="space-y-5 px-4">
			<section>
				<label class="label">{{ t("leave.type") }}</label>
				<div class="grid grid-cols-2 gap-2.5">
					<button
						v-for="lt in ov.leave_types"
						:key="lt.name"
						class="flex items-center gap-3 rounded-2xl border-2 bg-surface p-3 text-start transition active:scale-[0.97]"
						:style="form.leave_type === lt.name ? { borderColor: nameColor(lt.name), background: nameColor(lt.name) + '14' } : { borderColor: 'transparent' }"
						:class="form.leave_type === lt.name ? '' : 'shadow-card'"
						@click="form.leave_type = lt.name"
					>
						<ModuleIcon name="tree-palm" :color="nameColor(lt.name)" :size="38" force />
						<div class="min-w-0">
							<p class="line-clamp-2 break-words text-[14px] font-bold leading-tight">{{ lt.label }}</p>
							<p class="tabular mt-0.5 truncate text-[11.5px] text-muted">{{ lt.is_lwp ? t("leave.unpaid") : t("leave.left", { n: fmtNumber(lt.remaining ?? 0, 1) }) }}</p>
						</div>
					</button>
				</div>
			</section>

			<section class="card p-4">
				<DateRange :from="form.from_date" :to="form.to_date" :days="preview && !preview.error ? preview.days : null" :busy="checking" editable @update:from="form.from_date = $event || form.from_date" @update:to="form.to_date = $event || form.to_date" />
			</section>

			<section class="card divide-line">
				<label class="row cursor-pointer justify-between">
					<span class="font-semibold">{{ t("leave.half_day") }}</span>
					<input v-model="form.half_day" type="checkbox" class="peer sr-only" />
					<span class="relative h-7 w-12 rounded-full bg-line transition peer-checked:bg-brand-600 after:absolute after:start-0.5 after:top-0.5 after:h-6 after:w-6 after:rounded-full after:bg-white after:shadow after:transition peer-checked:after:translate-x-5 rtl:peer-checked:after:-translate-x-5" />
				</label>
				<div v-if="form.half_day && form.from_date !== form.to_date" class="px-4 py-3">
					<label class="label">{{ t("leave.half_day_date") }}</label>
					<input v-model="form.half_day_date" type="date" :min="form.from_date" :max="form.to_date" class="input" />
				</div>
			</section>

			<!-- live preview -->
			<section v-if="preview && !preview.error" class="card p-4" :class="blocked || preview.overlap ? 'border-bad/40' : ''">
				<div class="flex items-end justify-between gap-3" :class="{ 'opacity-50': checking }">
					<div v-if="before !== null">
						<p class="text-xs text-muted">{{ t("leave.balance") }}</p>
						<p class="tabular text-2xl font-bold leading-tight">{{ fmtNumber(before, 1) }}</p>
					</div>
					<ArrowRight v-if="before !== null" :size="18" class="mb-1.5 text-muted/60 rtl:rotate-180" />
					<div :class="before !== null ? 'text-end' : ''">
						<p class="text-xs text-muted">{{ t("leave.balance_after") }}</p>
						<p class="tabular text-2xl font-bold leading-tight" :class="blocked ? 'text-bad' : 'text-ok'">{{ preview.after === null ? "∞" : fmtNumber(preview.after, 1) }}</p>
					</div>
				</div>
				<div v-if="left !== null" class="mt-3 h-2 overflow-hidden rounded-full bg-surface-2">
					<div class="h-full rounded-full transition-all duration-300" :class="blocked ? 'bg-bad' : 'bg-ok'" :style="{ width: Math.round(left * 100) + '%' }" />
				</div>
				<p v-if="noDays" class="mt-3 flex items-center gap-2 rounded-xl bg-warn/10 px-3 py-2 text-sm font-medium text-warn"><CircleAlert :size="16" /> {{ t("leave.zero_days") }}</p>
				<p v-else-if="preview.overlap" class="mt-3 flex items-center gap-2 rounded-xl bg-bad/10 px-3 py-2 text-sm font-medium text-bad"><CircleAlert :size="16" /> {{ t("leave.overlap", { name: preview.overlap }) }}</p>
				<p v-else-if="blocked" class="mt-3 flex items-center gap-2 rounded-xl bg-bad/10 px-3 py-2 text-sm font-medium text-bad"><CircleAlert :size="16" class="shrink-0" /> {{ preview.problem || t("leave.insufficient") }}</p>
				<p v-if="preview.pay" class="mt-3 flex items-center gap-2 rounded-xl bg-info/10 px-3 py-2 text-sm font-medium text-info"><Info :size="16" class="shrink-0" /> {{ preview.pay }}</p>
			</section>
			<p v-else-if="preview?.error" class="rounded-xl bg-bad/10 px-3 py-2 text-sm font-medium text-bad">{{ preview.error }}</p>

			<section>
				<label class="label">{{ t("leave.reason") }}</label>
				<textarea v-model="form.description" class="input" :placeholder="t('leave.reason_ph')" />
			</section>

			<section v-if="ov.approver.leave_approver" class="flex items-center gap-3 rounded-2xl bg-surface-2 px-4 py-3">
				<UserCheck :size="20" class="text-brand-600" />
				<div class="min-w-0">
					<p class="text-xs text-muted">{{ t("leave.approver") }}</p>
					<p class="truncate font-semibold">{{ ov.approver.leave_approver_name || ov.approver.leave_approver }}</p>
				</div>
			</section>
		</div>

		<div v-if="ov" class="fixed inset-x-0 bottom-0 z-40 mx-auto max-w-[520px] border-t border-line bg-bg/90 px-4 pb-4 pt-3 backdrop-blur-xl safe-bottom">
			<button class="btn btn-primary btn-lg w-full" :disabled="!valid || busy || blocked" @click="submit">
				<LoaderCircle v-if="busy" :size="20" class="animate-spin" /><Send v-else :size="19" class="rtl:-scale-x-100" />
				{{ t("leave.submit") }}
			</button>
		</div>
	</div>
</template>
