<script setup>
import { ref, computed, watch, nextTick } from "vue"
import { Eye, EyeOff, Star, Pencil, Lock, Search, RotateCcw, LoaderCircle, Sparkles } from "lucide-vue-next"
import { get, errorText } from "@/lib/api"
import { t, lang } from "@/lib/i18n"
import { toastError } from "@/lib/toast"
import Sheet from "./Sheet.vue"

// Edits the presentation rules of one DocType: hidden fields, renamed labels, highlighted facts, optional parts.
// ``forms`` is the shared { doctype: layout } map of the control center (saved with the rest of the config).
const props = defineProps({ doctype: String, forms: Object })
const emit = defineEmits(["close", "change"])

const loading = ref(false)
const fields = ref([])
const autoSummary = ref([])
const q = ref("")
const renaming = ref(null)
const MAX_SUMMARY = 6

const open = computed({ get: () => !!props.doctype, set: (v) => { if (!v) emit("close") } })

const blank = () => ({ fields: {}, summary: [], comments: 1, attachments: 1, timeline: 1 })
const clone = (o) => JSON.parse(JSON.stringify(o))
// edited on a private copy and written back to the shared map only after a real change (opening never marks the config dirty)
const layout = ref(blank())
let ready = false

watch(
	() => props.doctype,
	async (dt) => {
		ready = false
		fields.value = []
		q.value = ""
		renaming.value = null
		if (!dt) return
		layout.value = clone(props.forms[dt] || blank())
		loading.value = true
		try {
			const res = await get("admin.form_fields", { doctype: dt })
			fields.value = res.fields
			autoSummary.value = res.auto_summary || []
			if (!props.forms[dt]) layout.value = clone(res.layout)
		} catch (e) { toastError(errorText(e)); emit("close") } finally { loading.value = false }
		await nextTick()
		ready = true
	},
	{ immediate: true },
)
watch(layout, (v) => { if (ready && props.doctype) { props.forms[props.doctype] = clone(v); emit("change", props.doctype) } }, { deep: true })

const rule = (f) => layout.value.fields[f.fieldname]
const isHidden = (f) => (rule(f)?.hidden !== undefined ? !!rule(f).hidden : !!f.technical)
const isAuto = (f) => rule(f)?.hidden === undefined && !!f.technical
const starred = (f) => layout.value.summary.includes(f.fieldname)

function tidy(f) {
	const r = rule(f)
	if (r && r.hidden === undefined && !r.label && !r.label_ar) delete layout.value.fields[f.fieldname]
}
function toggleHidden(f) {
	if (f.locked) return
	const next = !isHidden(f)
	const r = (layout.value.fields[f.fieldname] ||= {})
	// back to the default look = drop the explicit rule
	if (next === !!f.technical) delete r.hidden
	else r.hidden = next ? 1 : 0
	tidy(f)
	if (next && starred(f)) toggleStar(f)
}
function toggleStar(f) {
	const list = layout.value.summary
	const i = list.indexOf(f.fieldname)
	if (i >= 0) list.splice(i, 1)
	else if (list.length < MAX_SUMMARY) list.push(f.fieldname)
}
function setLabel(f, key, value) {
	const r = (layout.value.fields[f.fieldname] ||= {})
	if (value) r[key] = value
	else delete r[key]
	tidy(f)
}

const visibleFields = computed(() => {
	const needle = q.value.trim().toLowerCase()
	return fields.value.filter((f) => !needle || f.fieldname.includes(needle) || f.label.toLowerCase().includes(needle) || (f.label_ar || "").includes(needle))
})
// consecutive fields of one section are listed under its heading
const groups = computed(() => {
	const out = []
	for (const f of visibleFields.value) {
		const last = out[out.length - 1]
		if (last && last.section === f.section) last.fields.push(f)
		else out.push({ section: f.section, fields: [f] })
	}
	return out
})
const labelOf = (f) => (lang.value === "ar" ? rule(f)?.label_ar || f.label_ar || f.label : rule(f)?.label || f.label)
const byName = computed(() => Object.fromEntries(fields.value.map((f) => [f.fieldname, f])))
const nHidden = computed(() => fields.value.filter(isHidden).length)

const PARTS = [["timeline", "admin.part_timeline"], ["comments", "admin.part_comments"], ["attachments", "admin.part_attachments"]]
function reset() {
	layout.value = blank()
}
</script>

<template>
	<Sheet v-model="open" :title="doctype">
		<div v-if="loading" class="space-y-2 py-2"><div v-for="i in 5" :key="i" class="skeleton h-14 rounded-xl" /></div>

		<div v-else class="space-y-5 pb-2">
			<p class="rounded-xl bg-surface-2 px-3.5 py-2.5 text-xs leading-relaxed text-muted">{{ t("admin.forms_cosmetic") }}</p>

			<!-- highlights -->
			<section>
				<h4 class="mb-1 flex items-center gap-2 text-[13px] font-bold uppercase tracking-wide text-muted"><Sparkles :size="15" /> {{ t("admin.highlights") }}</h4>
				<p class="mb-2 text-xs text-muted">{{ t("admin.highlights_hint") }}</p>
				<div v-if="layout.summary.length" class="flex flex-wrap gap-2">
					<button v-for="n in layout.summary" :key="n" class="chip h-8 gap-1.5 bg-amber-500/15 text-amber-700 dark:text-amber-300" @click="toggleStar(byName[n] || { fieldname: n })">
						<Star :size="13" class="fill-current" /> {{ byName[n] ? labelOf(byName[n]) : n }}
					</button>
				</div>
				<div v-else class="flex flex-wrap gap-2 opacity-70">
					<span v-for="n in autoSummary" :key="n" class="chip h-8 gap-1.5 border border-dashed border-line bg-transparent text-muted">{{ byName[n] ? labelOf(byName[n]) : n }}</span>
					<span class="self-center text-xs text-muted">{{ t("admin.auto_pick") }}</span>
				</div>
			</section>

			<!-- optional parts -->
			<section>
				<h4 class="mb-2 text-[13px] font-bold uppercase tracking-wide text-muted">{{ t("admin.form_parts") }}</h4>
				<div class="grid grid-cols-3 gap-2">
					<label v-for="[key, text] in PARTS" :key="key" class="flex cursor-pointer flex-col items-center gap-2 rounded-xl px-2 py-3 text-center text-[12.5px] font-semibold transition" :class="layout[key] ? 'bg-brand-500/12 text-brand-700 dark:text-brand-200' : 'bg-surface-2 text-muted'">
						<input type="checkbox" class="sr-only" :checked="!!layout[key]" @change="layout[key] = $event.target.checked ? 1 : 0" />
						{{ t(text) }}
					</label>
				</div>
			</section>

			<!-- fields -->
			<section>
				<div class="mb-2 flex items-center justify-between">
					<h4 class="text-[13px] font-bold uppercase tracking-wide text-muted">{{ t("admin.fields") }}</h4>
					<span class="text-xs text-muted">{{ t("admin.n_hidden", { n: nHidden }) }}</span>
				</div>
				<div class="relative mb-3">
					<Search :size="17" class="pointer-events-none absolute start-3.5 top-1/2 -translate-y-1/2 text-muted" />
					<input v-model="q" class="input h-11 ps-10" :placeholder="t('admin.fields_search')" />
				</div>

				<div v-for="(g, gi) in groups" :key="gi" class="mb-3">
					<p v-if="g.section" class="mb-1 px-1 text-[11.5px] font-bold uppercase tracking-wide text-muted/80">{{ g.section }}</p>
					<div class="overflow-hidden rounded-2xl border border-line">
						<div v-for="f in g.fields" :key="f.fieldname" class="border-b border-line bg-surface last:border-0">
							<div class="flex items-center gap-2 px-3 py-2.5" :class="isHidden(f) ? 'opacity-55' : ''">
								<div class="min-w-0 flex-1">
									<p class="truncate text-[14.5px] font-semibold">{{ labelOf(f) }}</p>
									<p class="truncate text-[11.5px] text-muted" dir="ltr">{{ f.fieldname }} · {{ f.fieldtype }}<template v-if="isAuto(f)"> · {{ t("admin.field_auto") }}</template></p>
								</div>
								<button class="grid h-9 w-9 shrink-0 place-items-center rounded-xl text-muted active:bg-surface-2" :class="renaming === f.fieldname ? 'bg-surface-2 text-ink' : ''" @click="renaming = renaming === f.fieldname ? null : f.fieldname"><Pencil :size="16" /></button>
								<button class="grid h-9 w-9 shrink-0 place-items-center rounded-xl active:bg-surface-2" :class="starred(f) ? 'text-amber-500' : 'text-muted/60'" :disabled="isHidden(f)" @click="toggleStar(f)"><Star :size="17" :class="starred(f) ? 'fill-amber-500/40' : ''" /></button>
								<button class="grid h-9 w-9 shrink-0 place-items-center rounded-xl active:bg-surface-2" :class="f.locked ? 'text-muted/40' : isHidden(f) ? 'text-bad' : 'text-ok'" :title="f.locked ? t('admin.field_required') : ''" @click="toggleHidden(f)">
									<Lock v-if="f.locked" :size="16" /><EyeOff v-else-if="isHidden(f)" :size="18" /><Eye v-else :size="18" />
								</button>
							</div>
							<div v-if="renaming === f.fieldname" class="grid grid-cols-2 gap-2 bg-surface-2/60 px-3 pb-3 pt-1">
								<div><label class="label">{{ t("admin.field_label_en") }}</label><input class="input h-11" :value="rule(f)?.label || ''" :placeholder="f.label" @input="setLabel(f, 'label', $event.target.value.trim())" /></div>
								<div><label class="label">{{ t("admin.field_label_ar") }}</label><input class="input h-11" dir="rtl" :value="rule(f)?.label_ar || ''" :placeholder="f.label_ar || f.label" @input="setLabel(f, 'label_ar', $event.target.value.trim())" /></div>
							</div>
						</div>
					</div>
				</div>
				<p v-if="!groups.length" class="py-6 text-center text-sm text-muted">{{ t("nothing_found") }}</p>
			</section>
		</div>

		<template #footer>
			<div class="flex gap-2">
				<button class="btn btn-ghost btn-lg" @click="reset"><RotateCcw :size="18" /> {{ t("admin.reset_form") }}</button>
				<button class="btn btn-primary btn-lg flex-1" @click="open = false"><LoaderCircle v-if="loading" :size="19" class="animate-spin" />{{ t("done") }}</button>
			</div>
		</template>
	</Sheet>
</template>
