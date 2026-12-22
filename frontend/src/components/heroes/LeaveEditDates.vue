<script setup>
import { ref, watch, computed, onMounted } from "vue"
import { CircleAlert } from "lucide-vue-next"
import { get } from "@/lib/api"
import { t } from "@/lib/i18n"
import { fmtNumber } from "@/lib/format"
import DateRange from "@/components/DateRange.vue"

// Dates of an existing leave request while it is being edited: the same big date blocks and -/+ buttons
// as the application form, with a live check of the days, the balance and overlaps.
const props = defineProps({ doc: Object, name: String })
const preview = ref(null)
const checking = ref(false)
let timer

function refresh() {
	const d = props.doc
	if (!d.leave_type || !d.from_date || !d.to_date) return
	clearTimeout(timer)
	checking.value = true
	timer = setTimeout(async () => {
		try {
			preview.value = await get("leave.preview", {
				leave_type: d.leave_type,
				from_date: d.from_date,
				to_date: d.to_date,
				half_day: d.half_day ? 1 : 0,
				half_day_date: d.half_day ? d.half_day_date || d.from_date : undefined,
				exclude: props.name,
			})
		} catch (e) { preview.value = null } finally { checking.value = false }
	}, 280)
}
onMounted(refresh)
watch(() => [props.doc.from_date, props.doc.to_date, props.doc.half_day, props.doc.half_day_date, props.doc.leave_type], refresh)
// the end date can never fall before the start date
watch(() => props.doc.from_date, (v) => { if (v && props.doc.to_date < v) props.doc.to_date = v })

const days = computed(() => (preview.value && !preview.value.error ? preview.value.days : props.doc.total_leave_days))
const notice = computed(() => {
	const p = preview.value
	if (!p) return null
	if (p.error) return p.error
	if (Number(p.days) <= 0) return t("leave.zero_days")
	if (p.overlap) return t("leave.overlap", { name: p.overlap })
	if (p.sufficient === false) return t("leave.insufficient")
	return null
})
</script>

<template>
	<section class="card p-4">
		<DateRange :from="doc.from_date" :to="doc.to_date" :days="days" :busy="checking" editable @update:from="doc.from_date = $event || doc.from_date" @update:to="doc.to_date = $event || doc.to_date" />
		<p v-if="preview && preview.after !== null && preview.after !== undefined && !preview.error" class="mt-3 flex items-center justify-between rounded-xl bg-surface-2 px-3.5 py-2.5 text-sm" :class="{ 'opacity-50': checking }">
			<span class="text-muted">{{ t("leave.balance_after") }}</span>
			<b class="tabular" :class="preview.sufficient === false ? 'text-bad' : 'text-ok'">{{ fmtNumber(preview.after, 1) }}</b>
		</p>
		<p v-if="notice" class="mt-3 flex items-center gap-2 rounded-xl bg-bad/10 px-3 py-2 text-sm font-medium text-bad"><CircleAlert :size="16" /> {{ notice }}</p>
	</section>
</template>
