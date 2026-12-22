<script setup>
import { ref, computed, onMounted, watch, nextTick } from "vue"
import { ArrowUp, ArrowDown, Plus, Search, Star, LoaderCircle, Save, Trash2, Sparkles, Crosshair, ExternalLink, Layers, Pin, ChevronRight } from "lucide-vue-next"
import { get, post, errorText } from "@/lib/api"
import { app, loadSession } from "@/lib/store"
import { t, pick } from "@/lib/i18n"
import { applyBrand, isHex } from "@/lib/theme"
import { ICON_NAMES } from "@/lib/icons"
import { moduleLabel, GROUP_ORDER } from "@/lib/modules"
import { toastOk, toastError } from "@/lib/toast"
import PageHeader from "@/components/PageHeader.vue"
import Segmented from "@/components/Segmented.vue"
import ModuleIcon from "@/components/ModuleIcon.vue"
import Sheet from "@/components/Sheet.vue"
import FormEditorSheet from "@/components/FormEditorSheet.vue"

const tab = ref("modules")
const cfg = ref(null)
const s = ref({}) // settings copy
const mods = ref([]) // modules copy
const forms = ref({}) // { doctype: layout } - how each request looks
const formEditing = ref(null)
const touched = new Set() // DocTypes whose layout was edited since the last save
const dirty = ref(false)
const saving = ref(false)
const editing = ref(null) // module being edited
const addOpen = ref(false)
const found = ref([])
const q = ref("")
const searching = ref(false)
let timer

const PRESETS = ["#0F766E", "#0E7490", "#0369A1", "#1D4ED8", "#15803D", "#4D7C0F", "#B45309", "#C2410C", "#B91C1C", "#BE123C", "#475569", "#0F172A"]
const ACCENTS = ["#D9480F", "#C2410C", "#B45309", "#CA8A04", "#BE123C", "#0E7490", "#15803D", "#475569"]
const TILE_COLORS = ["#0F766E", "#0369A1", "#0E7490", "#15803D", "#4D7C0F", "#B45309", "#C2410C", "#B91C1C", "#BE123C", "#475569"]

function hydrate(c) {
	cfg.value = c
	s.value = { ...c.settings }
	mods.value = c.settings.modules.map((m) => ({ ...m }))
	forms.value = Object.fromEntries((c.settings.forms || []).map((f) => [f.reference_doctype, f.layout]))
	// the watchers below fire after this assignment: only edits made later count as changes
	nextTick(() => (dirty.value = false))
}
async function load() { hydrate(await get("admin.get_config")) }
onMounted(load)

watch(s, () => (dirty.value = true), { deep: true })
watch(mods, () => (dirty.value = true), { deep: true })
watch(forms, () => (dirty.value = true), { deep: true })
watch(() => s.value.tile_style, (v) => { if (v) app.branding.tile_style = v })
watch(() => [s.value.primary_color, s.value.accent_color], ([p, a]) => { if (isHex(p) && isHex(a || "#F59E0B")) applyBrand(p, a) })

const label = (m) => {
	if (m.module_type === "Built-in") return pick(m.label, m.label_ar) || t(`mod.${m.builtin_key}`)
	return pick(m.label, m.label_ar) || m.reference_doctype
}
const SPEC = {
	attendance: ["calendar-check", "#0284C7", "Main"], leave: ["tree-palm", "#059669", "Main"], payslips: ["wallet", "#B45309", "Finance"],
	custody: ["package", "#F97316", "Assets"], approvals: ["stamp", "#EF4444", "Main"], holidays: ["party-popper", "#E11D48", "HR"],
}
const spec = (m) => (m.module_type === "Built-in" ? SPEC[m.builtin_key] : null)
const iconOf = (m) => (spec(m) && (!m.icon || m.icon === "file-text") ? spec(m)[0] : m.icon || "file-text")
const colorOf = (m) => m.color || spec(m)?.[1] || "#475569"
const groupOf = (m) => (spec(m) && (!m.group_name || m.group_name === "Other") ? spec(m)[2] : m.group_name || "Other")

function move(i, d) {
	const j = i + d
	if (j < 0 || j >= mods.value.length) return
	const next = [...mods.value]
	;[next[i], next[j]] = [next[j], next[i]]
	mods.value = next
}
function removeRow(m) {
	mods.value = mods.value.filter((x) => x !== m)
	editing.value = null
}

async function saveAll(silent) {
	saving.value = true
	try {
		const payload = { ...s.value }
		delete payload.modules
		delete payload.logo
		const res = await post("admin.save_config", {
			settings: payload,
			modules: mods.value,
			forms: [...touched].map((reference_doctype) => ({ reference_doctype, layout: forms.value[reference_doctype] })),
		})
		touched.clear()
		hydrate({ ...cfg.value, settings: res })
		await loadSession()
		if (!silent) toastOk(t("admin.saved"))
		return true
	} catch (e) {
		toastError(errorText(e))
		return false
	} finally { saving.value = false }
}

// --------------------------------------------------------- discover / add
async function search() {
	searching.value = true
	try { found.value = await get("admin.discover", { txt: q.value || undefined }) } finally { searching.value = false }
}
function openAdd() { addOpen.value = true; q.value = ""; search() }
watch(q, () => { clearTimeout(timer); timer = setTimeout(search, 280) })

async function addDoctype(d) {
	if (dirty.value && !(await saveAll(true))) return
	try {
		await post("admin.add_doctypes", { doctypes: [d.name] })
		await load()
		await loadSession()
		found.value = found.value.filter((x) => x.name !== d.name)
		cfg.value.new_doctypes = Math.max(0, cfg.value.new_doctypes - 1)
		toastOk(t("admin.added", { name: d.name }))
		editing.value = mods.value.find((m) => m.reference_doctype === d.name) || null
		addOpen.value = false
	} catch (e) { toastError(errorText(e)) }
}

// ------------------------------------------------------ check-in helpers
function useMyLocation() {
	navigator.geolocation?.getCurrentPosition(
		(p) => { s.value.office_latitude = +p.coords.latitude.toFixed(6); s.value.office_longitude = +p.coords.longitude.toFixed(6); toastOk(t("admin.loc_set")) },
		() => toastError(t("geo.denied")),
		{ enableHighAccuracy: true, timeout: 12000 },
	)
}

const tabs = computed(() => [
	{ value: "modules", label: t("admin.modules") },
	{ value: "forms", label: t("admin.forms") },
	{ value: "look", label: t("admin.look") },
	{ value: "checkin", label: t("admin.checkin") },
	{ value: "privacy", label: t("admin.privacy") },
])
const isCustom = (dt) => {
	const l = forms.value[dt]
	return !!l && !!(Object.keys(l.fields || {}).length || l.summary?.length || !l.comments || !l.attachments || !l.timeline)
}
const hiddenCount = (dt) => Object.values(forms.value[dt]?.fields || {}).filter((r) => r.hidden === 1).length
const TILE_STYLES = computed(() => [{ value: "Unified", label: t("admin.tile_unified") }, { value: "Colorful", label: t("admin.tile_colorful") }])
const HOME_BLOCKS = [
	["home_show_checkin", "admin.home_checkin"],
	["home_show_stats", "admin.home_stats"],
	["home_show_quick_access", "admin.home_quick"],
	["home_show_events", "admin.home_events"],
	["home_show_recent", "admin.home_recent"],
]
const flag = (k) => !!s.value[k]
const setFlag = (k, v) => (s.value[k] = v ? 1 : 0)
const THEMES = computed(() => [{ value: "Auto", label: t("pro.auto") }, { value: "Light", label: t("pro.light") }, { value: "Dark", label: t("pro.dark") }])
const LANGS = computed(() => [{ value: "Auto", label: t("pro.auto") }, { value: "Arabic", label: "العربية" }, { value: "English", label: "English" }])
</script>

<template>
	<div class="pb-40">
		<PageHeader :title="t('admin.title')" back="/services">
			<template #actions>
				<a href="/app/ksa-hr-settings#mobile_tab" class="grid h-10 w-10 place-items-center rounded-full text-muted active:bg-surface-2" :title="t('pro.desk')"><ExternalLink :size="19" /></a>
			</template>
		</PageHeader>

		<div v-if="!cfg" class="space-y-3 px-4"><div v-for="i in 4" :key="i" class="skeleton h-20 rounded-2xl" /></div>

		<div v-else class="space-y-4 px-4">
			<Segmented v-model="tab" :options="tabs" />

			<!-- ======================================================== modules -->
			<template v-if="tab === 'modules'">
				<p class="text-sm text-muted">{{ t("admin.modules_hint") }}</p>

				<button v-if="cfg.new_doctypes" class="flex w-full items-center gap-3 rounded-2xl border border-brand-500/30 bg-brand-500/10 p-4 text-start" @click="openAdd">
					<Sparkles :size="22" class="shrink-0 text-brand-600" />
					<div class="flex-1"><p class="font-bold text-brand-700 dark:text-brand-200">{{ t("admin.new_found", { n: cfg.new_doctypes }) }}</p><p class="text-xs text-muted">{{ t("admin.new_found_hint") }}</p></div>
				</button>

				<div class="card divide-line">
					<div v-for="(m, i) in mods" :key="m.name || i" class="flex items-center gap-2 px-3 py-3" :class="m.enabled ? '' : 'opacity-55'">
						<div class="flex flex-col">
							<button class="grid h-8 w-10 place-items-center text-muted disabled:opacity-20" :disabled="i === 0" @click="move(i, -1)"><ArrowUp :size="16" /></button>
							<button class="grid h-8 w-10 place-items-center text-muted disabled:opacity-20" :disabled="i === mods.length - 1" @click="move(i, 1)"><ArrowDown :size="16" /></button>
						</div>
						<button class="flex min-w-0 flex-1 items-center gap-3 text-start" @click="editing = m">
							<ModuleIcon :name="iconOf(m)" :color="colorOf(m)" :size="42" force />
							<div class="min-w-0">
								<p class="truncate font-bold">{{ label(m) }}</p>
								<p class="truncate text-xs text-muted">{{ m.module_type === "Built-in" ? t("admin.builtin") : m.reference_doctype }} · {{ t(`group.${groupOf(m)}`) }}</p>
							</div>
						</button>
						<button class="grid h-9 w-9 place-items-center rounded-xl" :class="m.show_on_home ? 'text-amber-500' : 'text-muted/50'" @click="m.show_on_home = m.show_on_home ? 0 : 1"><Pin :size="18" :class="m.show_on_home ? 'fill-amber-500/30' : ''" /></button>
						<label class="relative inline-flex cursor-pointer">
							<input type="checkbox" class="peer sr-only" :checked="!!m.enabled" @change="m.enabled = $event.target.checked ? 1 : 0" />
							<span class="h-6 w-10 rounded-full bg-line transition peer-checked:bg-brand-600 after:absolute after:start-0.5 after:top-0.5 after:h-5 after:w-5 after:rounded-full after:bg-white after:shadow after:transition peer-checked:after:translate-x-4 rtl:peer-checked:after:-translate-x-4" />
						</label>
					</div>
				</div>

				<button class="btn btn-soft btn-lg w-full" @click="openAdd"><Plus :size="19" /> {{ t("admin.add_doctype") }}</button>
			</template>

			<!-- ========================================================== forms -->
			<template v-else-if="tab === 'forms'">
				<p class="text-sm text-muted">{{ t("admin.forms_hint") }}</p>
				<div class="card divide-line">
					<button v-for="f in cfg.form_targets" :key="f.doctype" class="row w-full text-start active:bg-surface-2" @click="formEditing = f.doctype">
						<ModuleIcon :name="f.icon || 'file-text'" :color="f.color" :size="42" />
						<div class="min-w-0 flex-1">
							<p class="truncate font-bold">{{ pick(f.label, f.label_ar) }}</p>
							<p class="truncate text-xs text-muted">{{ f.doctype }}<template v-if="hiddenCount(f.doctype)"> · {{ t("admin.n_hidden", { n: hiddenCount(f.doctype) }) }}</template></p>
						</div>
						<span class="chip shrink-0" :class="isCustom(f.doctype) ? 'bg-brand-500/12 text-brand-700 dark:text-brand-200' : 'bg-surface-2 text-muted'">{{ isCustom(f.doctype) ? t("admin.forms_custom") : t("admin.forms_default") }}</span>
						<ChevronRight :size="18" class="shrink-0 text-muted rtl:rotate-180" />
					</button>
				</div>
			</template>

			<!-- ============================================================ look -->
			<template v-else-if="tab === 'look'">
				<section class="card space-y-4 p-4">
					<div>
						<label class="label">{{ t("admin.primary") }}</label>
						<div class="flex flex-wrap items-center gap-2.5">
							<button v-for="c in PRESETS" :key="c" class="h-9 w-9 rounded-full ring-offset-2 ring-offset-surface transition active:scale-90" :class="s.primary_color?.toLowerCase() === c.toLowerCase() ? 'ring-2 ring-ink' : ''" :style="{ background: c }" @click="s.primary_color = c" />
							<label class="grid h-9 w-9 cursor-pointer place-items-center overflow-hidden rounded-full border-2 border-dashed border-line text-muted"><Plus :size="16" /><input type="color" class="sr-only" :value="s.primary_color" @input="s.primary_color = $event.target.value.toUpperCase()" /></label>
						</div>
					</div>
					<div>
						<label class="label">{{ t("admin.accent") }}</label>
						<div class="flex flex-wrap items-center gap-2.5">
							<button v-for="c in ACCENTS" :key="c" class="h-8 w-8 rounded-full ring-offset-2 ring-offset-surface transition active:scale-90" :class="s.accent_color?.toLowerCase() === c.toLowerCase() ? 'ring-2 ring-ink' : ''" :style="{ background: c }" @click="s.accent_color = c" />
						</div>
					</div>
				</section>

				<section class="overflow-hidden rounded-[22px] p-5 hero-brand shadow-float">
					<p class="text-xs font-semibold uppercase tracking-wide text-white/70">{{ t("admin.preview") }}</p>
					<p class="mt-2 text-2xl font-bold">{{ s.app_title }}</p>
					<div class="mt-4 flex gap-2"><span class="chip bg-white/20 text-white">{{ t("tab.home") }}</span><span class="chip bg-accent-500 text-white">{{ t("tile.new") }}</span></div>
				</section>

				<section class="card space-y-4 p-4">
					<div>
						<label class="label">{{ t("admin.tile_style") }}</label>
						<Segmented :model-value="s.tile_style || 'Unified'" :options="TILE_STYLES" @update:model-value="s.tile_style = $event" />
						<p class="mt-1.5 text-xs text-muted">{{ t("admin.tile_style_hint") }}</p>
					</div>
				</section>

				<section class="card divide-line">
					<p class="px-4 pb-1 pt-4 text-[13px] font-bold uppercase tracking-wide text-muted">{{ t("admin.home_blocks") }}</p>
					<label v-for="row in HOME_BLOCKS" :key="row[0]" class="row cursor-pointer justify-between gap-4">
						<span class="font-semibold">{{ t(row[1]) }}</span>
						<input type="checkbox" class="peer sr-only" :checked="flag(row[0])" @change="setFlag(row[0], $event.target.checked)" />
						<span class="relative h-7 w-12 shrink-0 rounded-full bg-line transition peer-checked:bg-brand-600 after:absolute after:start-0.5 after:top-0.5 after:h-6 after:w-6 after:rounded-full after:bg-white after:shadow after:transition peer-checked:after:translate-x-5 rtl:peer-checked:after:-translate-x-5" />
					</label>
				</section>

				<section class="card space-y-4 p-4">
					<div><label class="label">{{ t("admin.title_en") }}</label><input v-model="s.app_title" class="input" /></div>
					<div><label class="label">{{ t("admin.title_ar") }}</label><input v-model="s.app_title_ar" class="input" dir="rtl" /></div>
					<div><label class="label">{{ t("admin.def_theme") }}</label><Segmented :model-value="s.default_theme" :options="THEMES" @update:model-value="s.default_theme = $event" /></div>
					<div><label class="label">{{ t("admin.def_lang") }}</label><Segmented :model-value="s.default_language" :options="LANGS" @update:model-value="s.default_language = $event" /></div>
				</section>
			</template>

			<!-- ======================================================== checkin -->
			<template v-else-if="tab === 'checkin'">
				<section class="card divide-line">
					<label v-for="row in [['enable_checkin', 'admin.enable_checkin'], ['require_location', 'admin.require_location'], ['enable_geofence', 'admin.geofence']]" :key="row[0]" class="row cursor-pointer justify-between">
						<span class="font-semibold">{{ t(row[1]) }}</span>
						<input type="checkbox" class="peer sr-only" :checked="flag(row[0])" @change="setFlag(row[0], $event.target.checked)" />
						<span class="relative h-7 w-12 rounded-full bg-line transition peer-checked:bg-brand-600 after:absolute after:start-0.5 after:top-0.5 after:h-6 after:w-6 after:rounded-full after:bg-white after:shadow after:transition peer-checked:after:translate-x-5 rtl:peer-checked:after:-translate-x-5" />
					</label>
				</section>

				<section v-if="flag('enable_geofence')" class="card space-y-4 p-4">
					<div class="grid grid-cols-2 gap-3">
						<div><label class="label">{{ t("admin.lat") }}</label><input v-model.number="s.office_latitude" type="number" step="any" class="input tabular" dir="ltr" /></div>
						<div><label class="label">{{ t("admin.lon") }}</label><input v-model.number="s.office_longitude" type="number" step="any" class="input tabular" dir="ltr" /></div>
					</div>
					<button class="btn btn-soft w-full" @click="useMyLocation"><Crosshair :size="18" /> {{ t("admin.use_location") }}</button>
					<div>
						<label class="label flex justify-between"><span>{{ t("admin.radius") }}</span><b class="tabular text-ink">{{ s.geofence_radius }} {{ t("admin.m") }}</b></label>
						<input v-model.number="s.geofence_radius" type="range" min="20" max="1000" step="10" class="w-full accent-[rgb(var(--brand-600))]" />
					</div>
					<label class="flex cursor-pointer items-center justify-between">
						<span class="font-semibold">{{ t("admin.allow_outside") }}</span>
						<input type="checkbox" class="peer sr-only" :checked="flag('allow_outside_geofence')" @change="setFlag('allow_outside_geofence', $event.target.checked)" />
						<span class="relative h-7 w-12 rounded-full bg-line transition peer-checked:bg-brand-600 after:absolute after:start-0.5 after:top-0.5 after:h-6 after:w-6 after:rounded-full after:bg-white after:shadow after:transition peer-checked:after:translate-x-5 rtl:peer-checked:after:-translate-x-5" />
					</label>
				</section>

				<section class="card space-y-4 p-4">
					<div><label class="label">{{ t("admin.min_gap") }}</label><input v-model.number="s.min_gap_seconds" type="number" min="0" class="input tabular" /></div>
					<div><label class="label">{{ t("admin.stale") }}</label><input v-model.number="s.stale_in_hours" type="number" min="1" class="input tabular" /><p class="mt-1.5 text-xs text-muted">{{ t("admin.stale_hint") }}</p></div>
				</section>
			</template>

			<!-- ======================================================== privacy -->
			<template v-else>
				<section class="card divide-line">
					<label v-for="row in [['show_colleague_events', 'admin.p_events', 'admin.p_events_hint'], ['custody_ignore_permissions', 'admin.p_custody', 'admin.p_custody_hint'], ['mask_amounts_by_default', 'admin.p_mask', 'admin.p_mask_hint'], ['auto_add_new_doctypes', 'admin.p_auto', 'admin.p_auto_hint']]" :key="row[0]" class="row cursor-pointer justify-between gap-4">
						<div><p class="font-semibold">{{ t(row[1]) }}</p><p class="text-xs text-muted">{{ t(row[2]) }}</p></div>
						<input type="checkbox" class="peer sr-only" :checked="flag(row[0])" @change="setFlag(row[0], $event.target.checked)" />
						<span class="relative h-7 w-12 shrink-0 rounded-full bg-line transition peer-checked:bg-brand-600 after:absolute after:start-0.5 after:top-0.5 after:h-6 after:w-6 after:rounded-full after:bg-white after:shadow after:transition peer-checked:after:translate-x-5 rtl:peer-checked:after:-translate-x-5" />
					</label>
				</section>
			</template>
		</div>

		<!-- save bar -->
		<Transition name="fade">
			<div v-if="dirty" class="fixed inset-x-0 bottom-0 z-40 mx-auto max-w-[520px] border-t border-line bg-bg/90 px-4 pb-4 pt-3 backdrop-blur-xl safe-bottom">
				<div class="flex gap-2">
					<button class="btn btn-ghost btn-lg" :disabled="saving" @click="load">{{ t("cancel") }}</button>
					<button class="btn btn-primary btn-lg flex-1" :disabled="saving" @click="saveAll()"><LoaderCircle v-if="saving" :size="20" class="animate-spin" /><Save v-else :size="19" /> {{ t("admin.save") }}</button>
				</div>
			</div>
		</Transition>

		<FormEditorSheet :doctype="formEditing" :forms="forms" @change="touched.add($event)" @close="formEditing = null" />

		<!-- edit module -->
		<Sheet :model-value="!!editing" :title="editing ? label(editing) : ''" @update:model-value="editing = null">
			<div v-if="editing" class="space-y-4">
				<div class="grid grid-cols-2 gap-3">
					<div><label class="label">{{ t("admin.label_en") }}</label><input v-model="editing.label" class="input" /></div>
					<div><label class="label">{{ t("admin.label_ar") }}</label><input v-model="editing.label_ar" class="input" dir="rtl" /></div>
				</div>
				<div>
					<label class="label">{{ t("admin.color") }}</label>
					<div class="flex flex-wrap items-center gap-2.5">
						<button v-for="c in TILE_COLORS" :key="c" class="h-8 w-8 rounded-full ring-offset-2 ring-offset-surface" :class="editing.color?.toLowerCase() === c.toLowerCase() ? 'ring-2 ring-ink' : ''" :style="{ background: c }" @click="editing.color = c" />
					</div>
				</div>
				<div>
					<label class="label">{{ t("admin.icon") }}</label>
					<div class="grid max-h-44 grid-cols-7 gap-1.5 overflow-y-auto rounded-2xl bg-surface-2 p-2">
						<button v-for="n in ICON_NAMES" :key="n" class="grid aspect-square place-items-center rounded-xl transition" :class="editing.icon === n ? 'bg-brand-600 text-white' : 'text-muted active:bg-surface'" @click="editing.icon = n">
							<ModuleIcon :name="n" :color="editing.icon === n ? '#ffffff' : '#64748b'" :size="34" class="!bg-transparent" />
						</button>
					</div>
				</div>
				<div>
					<label class="label">{{ t("admin.group") }}</label>
					<select v-model="editing.group_name" class="input"><option v-for="g in GROUP_ORDER" :key="g" :value="g">{{ t(`group.${g}`) }}</option></select>
				</div>
				<template v-if="editing.module_type === 'DocType'">
					<div>
						<label class="label">{{ t("admin.scope") }}</label>
						<Segmented :model-value="editing.list_scope" :options="[{ value: 'Mine', label: t('admin.scope_mine') }, { value: 'All permitted', label: t('admin.scope_all') }]" @update:model-value="editing.list_scope = $event" />
						<p class="mt-1.5 text-xs text-muted">{{ editing.list_scope === "Mine" ? t("admin.scope_mine_hint") : t("admin.scope_all_hint") }}</p>
					</div>
					<div class="grid grid-cols-2 gap-3">
						<label class="flex cursor-pointer items-center justify-between rounded-xl bg-surface-2 px-3.5 py-3"><span class="font-semibold">{{ t("admin.allow_create") }}</span><input type="checkbox" class="h-5 w-5 accent-[rgb(var(--brand-600))]" :checked="!!editing.allow_create" @change="editing.allow_create = $event.target.checked ? 1 : 0" /></label>
						<label class="flex cursor-pointer items-center justify-between rounded-xl bg-surface-2 px-3.5 py-3"><span class="font-semibold">{{ t("admin.allow_edit") }}</span><input type="checkbox" class="h-5 w-5 accent-[rgb(var(--brand-600))]" :checked="!!editing.allow_edit" @change="editing.allow_edit = $event.target.checked ? 1 : 0" /></label>
					</div>
					<div><label class="label">{{ t("admin.list_fields") }}</label><input v-model="editing.list_fields" class="input" dir="ltr" placeholder="from_date, to_date, status" /><p class="mt-1.5 text-xs text-muted">{{ t("admin.list_fields_hint") }}</p></div>
				</template>
				<div><label class="label">{{ t("admin.role") }}</label><input v-model="editing.allowed_role" class="input" dir="ltr" placeholder="HR Manager" /><p class="mt-1.5 text-xs text-muted">{{ t("admin.role_hint") }}</p></div>
			</div>
			<template #footer>
				<div class="flex gap-2">
					<button class="btn btn-ghost btn-lg text-bad" @click="removeRow(editing)"><Trash2 :size="19" /></button>
					<button class="btn btn-primary btn-lg flex-1" @click="editing = null">{{ t("done") }}</button>
				</div>
			</template>
		</Sheet>

		<!-- add doctype -->
		<Sheet v-model="addOpen" :title="t('admin.add_doctype')">
			<div class="relative mb-3">
				<Search :size="18" class="pointer-events-none absolute start-3.5 top-1/2 -translate-y-1/2 text-muted" />
				<input v-model="q" class="input ps-10" :placeholder="t('admin.search_doctype')" />
				<LoaderCircle v-if="searching" :size="18" class="absolute end-3.5 top-1/2 -translate-y-1/2 animate-spin text-muted" />
			</div>
			<p v-if="!q" class="mb-2 text-xs text-muted">{{ t("admin.suggested") }}</p>
			<div class="max-h-[50dvh] overflow-y-auto">
				<button v-for="d in found" :key="d.name" class="flex w-full items-center gap-3 rounded-xl px-2 py-2.5 text-start active:bg-surface-2" @click="addDoctype(d)">
					<ModuleIcon :name="d.icon" :size="40" />
					<div class="min-w-0 flex-1">
						<p class="truncate font-semibold">{{ d.name }}</p>
						<p class="truncate text-xs text-muted">{{ d.module }}</p>
					</div>
					<span v-if="d.has_employee" class="chip bg-ok/12 text-ok">{{ t("admin.employee_linked") }}</span>
					<span v-if="d.custom" class="chip bg-accent-500/15 text-accent-700">{{ t("admin.custom") }}</span>
				</button>
				<p v-if="!searching && !found.length" class="py-8 text-center text-sm text-muted">{{ t("nothing_found") }}</p>
			</div>
		</Sheet>
	</div>
</template>
