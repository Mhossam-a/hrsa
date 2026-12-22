<script setup>
import { computed } from "vue"
import { Paperclip } from "lucide-vue-next"
import { t } from "@/lib/i18n"
import { displayValue, stripHtml } from "@/lib/doctype"
import ChildTable from "./ChildTable.vue"

// read-only rendering of one field, laid out as a "label .... value" row (or stacked for long content)
const props = defineProps({ field: Object, value: null, doc: Object, title: String })
const f = computed(() => props.field)
const stacked = computed(() => ["Small Text", "Text", "Long Text", "Text Editor", "Markdown Editor", "HTML Editor", "Table", "Attach", "Attach Image", "Code", "JSON"].includes(f.value.fieldtype))
const shown = computed(() => displayValue(f.value, props.value, { titles: props.title ? { [f.value.fieldname]: props.title } : {}, doc: props.doc || {} }))
const href = computed(() => {
	const v = String(props.value ?? "")
	if (f.value.fieldtype === "Phone" || f.value.options === "Phone") return `tel:${v}`
	if (f.value.options === "Email") return `mailto:${v}`
	if (f.value.options === "URL") return v
	return null
})
const emphasis = computed(() => ["Currency", "Float", "Int", "Percent", "Duration"].includes(f.value.fieldtype))
const fileName = computed(() => (props.value ? decodeURIComponent(String(props.value).split("/").pop()) : ""))
const rating = computed(() => Math.round((+props.value || 0) * 5))
</script>

<template>
	<ChildTable v-if="f.fieldtype === 'Table'" :field="f" :rows="value || []" :read-only="true" :parent-doc="doc" class="py-3" />
	<div v-else class="py-3" :class="stacked ? '' : 'flex items-start justify-between gap-5'">
		<dt class="text-[13px] leading-6 text-muted" :class="stacked ? 'mb-1' : 'max-w-[44%] shrink-0'">{{ f.label }}</dt>
		<dd class="min-w-0 text-[14.5px] font-semibold leading-6" :class="[stacked ? '' : 'text-end', emphasis ? 'tabular' : '']">
			<template v-if="f.fieldtype === 'Check'">
				<span class="chip" :class="value ? 'bg-ok/[.13] text-ok' : 'bg-surface-2 text-muted'">{{ value ? t("yes") : t("no") }}</span>
			</template>
			<template v-else-if="f.fieldtype === 'Attach' || f.fieldtype === 'Attach Image'">
				<a :href="value" target="_blank" class="inline-flex items-center gap-2 text-brand-600"><Paperclip :size="16" /> {{ fileName }}</a>
			</template>
			<template v-else-if="f.fieldtype === 'Color'">
				<span class="inline-flex items-center gap-2"><span class="h-4 w-4 rounded-full ring-1 ring-line" :style="{ background: value }" /> {{ value }}</span>
			</template>
			<template v-else-if="f.fieldtype === 'Rating'"><span class="tracking-widest text-amber-500">{{ "★".repeat(rating) }}<span class="text-line">{{ "★".repeat(5 - rating) }}</span></span></template>
			<a v-else-if="href" :href="href" class="text-brand-600" dir="ltr">{{ shown }}</a>
			<span v-else-if="stacked" class="block whitespace-pre-line font-medium">{{ shown }}</span>
			<template v-else>{{ shown }}</template>
		</dd>
	</div>
</template>
