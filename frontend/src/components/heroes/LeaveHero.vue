<script setup>
import { computed } from "vue"
import { Quote, SunMedium } from "lucide-vue-next"
import { t } from "@/lib/i18n"
import { tone as toneOf } from "@/lib/status"
import { toneWash, nameColor } from "@/lib/detail"
import { fmtDate } from "@/lib/format"
import { stripHtml } from "@/lib/doctype"
import ModuleIcon from "@/components/ModuleIcon.vue"
import StatusChip from "@/components/StatusChip.vue"
import FactGrid from "@/components/FactGrid.vue"
import Timeline from "@/components/Timeline.vue"
import DateRange from "@/components/DateRange.vue"

const props = defineProps({ doc: Object, meta: Object, payload: Object, facts: Array, status: Object })

const typeColor = computed(() => nameColor(props.doc.leave_type))
const tone = computed(() => toneOf(props.status?.value, props.status?.style))
const label = (name, fallback) => props.meta.sections.flatMap((s) => s.fields).find((f) => f.fieldname === name)?.label || fallback
const person = computed(() => [props.doc.employee_name, props.doc.department].filter(Boolean).join(" · "))
const reason = computed(() => stripHtml(props.doc.description))
const waiting = computed(() => props.doc.docstatus === 0 && props.doc.status === "Open")
const pending = computed(() => (waiting.value ? { label: t("leave.waiting"), by: props.doc.leave_approver_name || "" } : null))
</script>

<template>
	<div class="space-y-4">
		<section class="card overflow-hidden">
			<div class="px-4 pb-4 pt-4" :style="{ background: toneWash(tone) }">
				<div class="flex items-center gap-3.5">
					<ModuleIcon name="tree-palm" :color="typeColor" :size="48" force />
					<div class="min-w-0 flex-1">
						<h2 class="break-words text-[19px] font-bold leading-snug">{{ payload?.link_titles?.leave_type || doc.leave_type }}</h2>
						<p class="mt-0.5 break-words text-[13px] leading-snug text-muted">{{ person }}</p>
					</div>
					<StatusChip v-if="status?.value" :value="status.value" :label="status.label" :style="status.style" class="shrink-0" />
				</div>

				<DateRange class="mt-5" :from="doc.from_date" :to="doc.to_date" :days="doc.total_leave_days" />

				<p v-if="doc.half_day" class="mt-3 inline-flex items-center gap-1.5 rounded-full bg-warn/[.14] px-3 py-1 text-xs font-semibold text-warn">
					<SunMedium :size="14" /> {{ t("leave.half_day") }}<template v-if="doc.half_day_date"> · {{ fmtDate(doc.half_day_date, { day: "numeric", month: "short" }) }}</template>
				</p>
			</div>
			<FactGrid :facts="facts" />
		</section>

		<section v-if="payload.activity?.length || pending" class="card p-4">
			<h3 class="mb-4 text-[13px] font-bold uppercase tracking-wide text-muted">{{ t("leave.approval") }}</h3>
			<Timeline :events="payload.activity || []" :pending="pending" :styles="meta.workflow?.styles || {}" />
		</section>

		<section v-if="reason" class="card flex gap-3 p-4">
			<Quote :size="20" class="mt-0.5 shrink-0 text-muted/60 rtl:-scale-x-100" />
			<div class="min-w-0">
				<h3 class="mb-1 text-[13px] font-bold uppercase tracking-wide text-muted">{{ label("description", t("leave.reason")) }}</h3>
				<p class="whitespace-pre-line text-[15px] leading-relaxed">{{ reason }}</p>
			</div>
		</section>
	</div>
</template>
