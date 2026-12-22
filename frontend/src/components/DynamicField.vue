<script setup>
import { ref, computed } from "vue"
import { ChevronDown, Paperclip, X, LoaderCircle, Star } from "lucide-vue-next"
import { upload, errorText } from "@/lib/api"
import { t } from "@/lib/i18n"
import { displayValue, stripHtml } from "@/lib/doctype"
import { toastError } from "@/lib/toast"
import LinkPicker from "./LinkPicker.vue"
import ChildTable from "./ChildTable.vue"

const props = defineProps({
	field: Object,
	doc: Object, // the whole document (for Currency options etc.)
	modelValue: null,
	readOnly: Boolean,
	plain: Boolean, // read-only without the grey box (view mode)
	required: Boolean,
	title: String, // resolved title of a Link value
	error: Boolean,
	doctype: String,
})
const emit = defineEmits(["update:modelValue", "title"])

const f = computed(() => props.field)
const v = computed(() => props.modelValue)
const set = (x) => emit("update:modelValue", x)

const inputType = computed(() => {
	const o = f.value.options
	if (f.value.fieldtype === "Phone" || o === "Phone") return "tel"
	if (o === "Email") return "email"
	if (o === "URL") return "url"
	return "text"
})
const numeric = computed(() => ["Int", "Float", "Currency", "Percent", "Duration"].includes(f.value.fieldtype))
const textarea = computed(() => ["Small Text", "Text", "Long Text", "Markdown Editor", "HTML Editor", "Text Editor"].includes(f.value.fieldtype))
const richReadOnly = computed(() => f.value.fieldtype === "Text Editor" && /<[a-z][\s\S]*>/i.test(String(v.value || "")))

// datetime-local <-> "YYYY-MM-DD HH:mm:ss"
const dtLocal = computed({
	get: () => (v.value ? String(v.value).replace(" ", "T").slice(0, 16) : ""),
	set: (x) => set(x ? x.replace("T", " ") + ":00" : null),
})

const pickerOpen = ref(false)
const shown = computed(() => displayValue(f.value, v.value, { titles: props.title ? { [f.value.fieldname]: props.title } : {}, doc: props.doc || {} }))

const busy = ref(false)
async function onFile(ev) {
	const file = ev.target.files?.[0]
	if (!file) return
	busy.value = true
	try {
		const res = await upload(file, { isPrivate: true })
		set(res.file_url)
	} catch (e) { toastError(errorText(e)) } finally { busy.value = false; ev.target.value = "" }
}
const fileName = computed(() => (v.value ? decodeURIComponent(String(v.value).split("/").pop()) : ""))
const rating = computed(() => Math.round((+v.value || 0) * 5))
</script>

<template>
	<div>
		<!-- label -->
		<label v-if="f.fieldtype !== 'Check' && f.fieldtype !== 'Table'" class="label">
			{{ f.label }}<span v-if="required && !readOnly" class="ms-0.5 text-bad">*</span>
		</label>

		<!-- table -->
		<ChildTable v-if="f.fieldtype === 'Table'" :field="f" :rows="v || []" :read-only="readOnly" :parent-doc="doc" @update:rows="set" />

		<!-- read-only -->
		<div v-else-if="readOnly || richReadOnly" class="text-[15px]" :class="[textarea ? 'whitespace-pre-line' : '', plain ? 'font-medium' : 'rounded-xl bg-surface-2/70 px-3.5 py-3']">
			<template v-if="f.fieldtype === 'Check'"><span class="font-semibold">{{ f.label }}:</span> {{ v ? t("yes") : t("no") }}</template>
			<template v-else-if="f.fieldtype === 'Attach' || f.fieldtype === 'Attach Image'">
				<a v-if="v" :href="v" target="_blank" class="flex items-center gap-2 font-semibold text-brand-600"><Paperclip :size="16" /> {{ fileName }}</a><span v-else class="text-muted">—</span>
			</template>
			<template v-else>{{ shown || "—" }}</template>
		</div>

		<!-- check -->
		<label v-else-if="f.fieldtype === 'Check'" class="flex cursor-pointer items-center justify-between rounded-xl bg-surface-2 px-3.5 py-3">
			<span class="font-semibold">{{ f.label }}</span>
			<input :checked="!!v" type="checkbox" class="peer sr-only" @change="set($event.target.checked ? 1 : 0)" />
			<span class="relative h-7 w-12 rounded-full bg-line transition peer-checked:bg-brand-600 after:absolute after:start-0.5 after:top-0.5 after:h-6 after:w-6 after:rounded-full after:bg-white after:shadow after:transition peer-checked:after:translate-x-5 rtl:peer-checked:after:-translate-x-5" />
		</label>

		<!-- select -->
		<div v-else-if="f.fieldtype === 'Select'" class="relative">
			<select class="input appearance-none pe-10" :class="error ? 'border-bad' : ''" :value="v ?? ''" @change="set($event.target.value)">
				<option v-for="o in f.options" :key="o.value" :value="o.value">{{ o.label || "—" }}</option>
			</select>
			<ChevronDown :size="18" class="pointer-events-none absolute end-3.5 top-1/2 -translate-y-1/2 text-muted" />
		</div>

		<!-- link -->
		<template v-else-if="f.fieldtype === 'Link'">
			<button type="button" class="input flex items-center justify-between text-start" :class="error ? 'border-bad' : ''" @click="pickerOpen = true">
				<span class="truncate" :class="v ? '' : 'text-muted/70'">{{ shown || t("choose") }}</span>
				<ChevronDown :size="18" class="shrink-0 text-muted" />
			</button>
			<LinkPicker v-model="pickerOpen" :doctype="f.options" :filters="f.link_filters" :selected="v" :label="f.label" :clearable="!required" :reference-doctype="doctype" @pick="(r) => { set(r.value); emit('title', r.description) }" />
		</template>

		<!-- dates -->
		<input v-else-if="f.fieldtype === 'Date'" type="date" class="input" :class="error ? 'border-bad' : ''" :value="v || ''" @input="set($event.target.value || null)" />
		<input v-else-if="f.fieldtype === 'Datetime'" v-model="dtLocal" type="datetime-local" class="input" :class="error ? 'border-bad' : ''" />
		<input v-else-if="f.fieldtype === 'Time'" type="time" class="input" :value="v || ''" @input="set($event.target.value || null)" />

		<!-- rating -->
		<div v-else-if="f.fieldtype === 'Rating'" class="flex gap-1.5 py-1">
			<button v-for="n in 5" :key="n" type="button" @click="set(n / 5)"><Star :size="30" :class="n <= rating ? 'fill-amber-400 text-amber-400' : 'text-line'" /></button>
		</div>

		<!-- color -->
		<input v-else-if="f.fieldtype === 'Color'" type="color" class="input p-1" :value="v || '#000000'" @input="set($event.target.value)" />

		<!-- attach -->
		<div v-else-if="f.fieldtype === 'Attach' || f.fieldtype === 'Attach Image'" class="flex items-center gap-2">
			<label class="input flex flex-1 cursor-pointer items-center gap-2 overflow-hidden" :class="error ? 'border-bad' : ''">
				<LoaderCircle v-if="busy" :size="18" class="animate-spin text-muted" /><Paperclip v-else :size="18" class="shrink-0 text-muted" />
				<span class="truncate" :class="v ? '' : 'text-muted/70'">{{ v ? fileName : t("attach.choose") }}</span>
				<input type="file" class="sr-only" :accept="f.fieldtype === 'Attach Image' ? 'image/*' : undefined" @change="onFile" />
			</label>
			<button v-if="v" type="button" class="grid h-12 w-12 place-items-center rounded-xl bg-surface-2 text-bad" @click="set(null)"><X :size="18" /></button>
		</div>

		<!-- numbers -->
		<input v-else-if="numeric" type="number" inputmode="decimal" class="input tabular" :class="error ? 'border-bad' : ''" :value="v ?? ''" :step="f.fieldtype === 'Int' ? 1 : 'any'" @input="set($event.target.value === '' ? null : +$event.target.value)" />

		<!-- long text -->
		<textarea v-else-if="textarea" class="input" :class="error ? 'border-bad' : ''" :value="stripHtml(v)" @input="set($event.target.value)" />

		<!-- default text -->
		<input v-else :type="inputType" class="input" :class="error ? 'border-bad' : ''" :value="v ?? ''" @input="set($event.target.value)" />

		<p v-if="f.description && !readOnly && f.fieldtype !== 'Table'" class="mt-1.5 text-xs text-muted">{{ f.description }}</p>
	</div>
</template>
