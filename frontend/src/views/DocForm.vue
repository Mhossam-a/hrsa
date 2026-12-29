<script setup>
import { ref, computed, watch, onMounted, nextTick } from "vue"
import { useRoute, useRouter, onBeforeRouteLeave } from "vue-router"
import { Pencil, Save, X, Send, Trash2, Ban, EllipsisVertical, FileDown, Paperclip, LoaderCircle, MessageSquare, ChevronDown, History } from "lucide-vue-next"
import { get, post, upload, errorText } from "@/lib/api"
import { app, docModule } from "@/lib/store"
import { t, lang } from "@/lib/i18n"
import { getMeta, fieldState, isEmpty } from "@/lib/doctype"
import { buildFacts, personOf } from "@/lib/detail"
import { HEROES } from "@/lib/heroes"
import { relative } from "@/lib/format"
import { docRoute, moduleLabel } from "@/lib/modules"
import { toastOk, toastError } from "@/lib/toast"
import PageHeader from "@/components/PageHeader.vue"
import DynamicField from "@/components/DynamicField.vue"
import StatusChip from "@/components/StatusChip.vue"
import Sheet from "@/components/Sheet.vue"
import Avatar from "@/components/Avatar.vue"
import DocHero from "@/components/DocHero.vue"
import FieldValue from "@/components/FieldValue.vue"
import Timeline from "@/components/Timeline.vue"
import Notice from "@/components/Notice.vue"

const route = useRoute()
const router = useRouter()
const doctype = computed(() => route.params.doctype)
const isNew = computed(() => route.name === "doc-new")
const mod = computed(() => docModule(doctype.value))

const meta = ref(null)
const payload = ref(null)
const doc = ref({})
const titles = ref({})
const editing = ref(false)
const loading = ref(true)
const failed = ref(null)
const saving = ref(false)
const errors = ref(new Set())
const collapsed = ref({})
const moreOpen = ref(false)
const confirmAction = ref(null)
const comment = ref("")
const uploading = ref(false)
const busyAction = ref("")
const wfStyle = (state) => meta.value?.workflow?.styles?.[state]

const clone = (o) => JSON.parse(JSON.stringify(o))
let skipGuard = false // set by actions that leave on purpose (created, deleted, discarded)

async function load() {
	loading.value = true
	failed.value = null
	try {
		meta.value = await getMeta(doctype.value)
		if (isNew.value) {
			doc.value = { ...clone(meta.value.defaults), ...Object.fromEntries(Object.entries(route.query).filter(([k]) => k !== "edit")) }
			payload.value = null
			editing.value = true
		} else {
			await refresh()
			editing.value = route.query.edit === "1" && canEdit.value
		}
	} catch (e) { failed.value = errorText(e) } finally { loading.value = false }
}
async function refresh(p) {
	payload.value = p || (await get("engine.get", { doctype: doctype.value, name: route.params.name, lang: lang.value }))
	doc.value = clone(payload.value.doc)
	titles.value = payload.value.link_titles || {}
}
onMounted(load)
watch(() => route.fullPath, (n, o) => { if (n !== o && route.params.doctype) load() })
watch(lang, load)

// ------------------------------------------------------------ derived state
const docstatus = computed(() => (isNew.value ? 0 : doc.value.docstatus ?? 0))
const perms = computed(() => payload.value?.permissions || { write: false, submit: false, cancel: false, delete: false })
const canEdit = computed(() => !isNew.value && payload.value?.can_edit && docstatus.value === 0)
const canEditSubmitted = computed(() => !isNew.value && payload.value?.can_edit && docstatus.value === 1 && flatAll.value.some((f) => f.allow_on_submit && !f.read_only))
const locked = computed(() => (meta.value?.employee_field && !app.isAdmin ? [meta.value.employee_field] : []))
const flatAll = computed(() => meta.value?.sections.flatMap((s) => s.fields) || [])
const stateOf = (f) => fieldState(f, doc.value, { docstatus: docstatus.value, isNew: isNew.value, locked: locked.value })
const readOnly = (f) => !editing.value || stateOf(f).readOnly

// presentation rules from the control center: hidden fields, technical noise (series, user ids ...)
function hiddenByLayout(f) {
	if (f.hide === "always") return true
	if (f.hide !== "view") return false
	// technical fields only appear while editing when the person has to fill them in
	return !(editing.value && f.reqd && !stateOf(f).readOnly && isEmpty(doc.value[f.fieldname]))
}
const hero = computed(() => (!isNew.value && !editing.value ? HEROES[doctype.value] : null))
const editor = computed(() => (editing.value ? HEROES[doctype.value]?.edit : null))
const facts = computed(() => (!meta.value || isNew.value || editing.value ? [] : hero.value ? hero.value.facts(meta.value, doc.value, titles.value) : buildFacts(meta.value, doc.value, titles.value)))
// fields already drawn by the header: not repeated in the details list
const consumed = computed(() => {
	if (editing.value) return new Set(HEROES[doctype.value]?.editOwn || [])
	if (isNew.value || !meta.value) return new Set()
	const own = new Set([...(hero.value?.own || []), ...facts.value.flatMap((f) => f.consumes), meta.value.status_field].filter(Boolean))
	if (!hero.value && person.value?.isTitle) for (const n of ["employee_name", "designation", "department"]) own.add(n)
	return own
})

function shows(f) {
	const st = stateOf(f)
	if (!st.visible || hiddenByLayout(f)) return false
	// the employee is implied by the login: show only the name
	if (locked.value.includes(f.fieldname) && flatAll.value.some((x) => x.fieldname === "employee_name")) return false
	if (consumed.value.has(f.fieldname)) return false
	const empty = isEmpty(doc.value[f.fieldname]) && f.fieldtype !== "Check" && f.fieldtype !== "Table"
	if (editing.value) return !(st.readOnly && empty)
	return !empty
}
const sections = computed(() =>
	(meta.value?.sections || [])
		.map((s, i) => ({ ...s, i, fields: s.fields.filter(shows) }))
		.filter((s) => s.fields.length && (!s.depends_on || fieldState({ depends_on: s.depends_on }, doc.value).visible)),
)

const kind = computed(() => (mod.value ? moduleLabel(mod.value) : meta.value?.label || doctype.value))
// "New Attendance Request" (the DocType's own, singular name) - the module label is a plural heading in English
const singular = computed(() => (lang.value === "ar" ? kind.value : meta.value?.label || kind.value))
const title = computed(() => (isNew.value ? t("form.new", { name: singular.value }) : kind.value))
const docTitle = computed(() => payload.value?.title || route.params.name)
const person = computed(() => (isNew.value ? null : personOf(doc.value, docTitle.value)))
const statusValue = computed(() => (meta.value?.status_field ? doc.value[meta.value.status_field] : null))
const statusLabel = computed(() => meta.value?.status_options.find((o) => o.value === statusValue.value)?.label)
const docstatusName = computed(() => ["Draft", "Submitted", "Cancelled"][docstatus.value])
// what the status chip shows: the status field, else the document status of submittable DocTypes
const heroStatus = computed(() => {
	if (statusValue.value) return { value: statusValue.value, label: statusLabel.value, style: wfStyle(statusValue.value) }
	if (meta.value?.is_submittable) return { value: docstatusName.value }
	return null
})
const showTimeline = computed(() => !isNew.value && meta.value?.layout?.timeline && (payload.value?.activity?.length || 0) > 1 && !hero.value)
const transitions = computed(() => payload.value?.transitions || [])
const canSubmit = computed(() => !isNew.value && meta.value?.is_submittable && docstatus.value === 0 && perms.value.submit && !meta.value?.workflow)
const canCancel = computed(() => !isNew.value && meta.value?.is_submittable && docstatus.value === 1 && perms.value.cancel && !meta.value?.workflow)
const canDelete = computed(() => !isNew.value && docstatus.value !== 1 && perms.value.delete)
const pdfUrl = computed(() => `/api/method/frappe.utils.print_format.download_pdf?doctype=${encodeURIComponent(doctype.value)}&name=${encodeURIComponent(route.params.name || "")}&no_letterhead=0&_lang=${lang.value}`)
const hasMore = computed(() => !isNew.value)

// ----------------------------------------------------------------- actions
function validate() {
	const missing = new Set()
	for (const f of flatAll.value) {
		const st = stateOf(f)
		if (st.visible && !st.readOnly && st.required && isEmpty(doc.value[f.fieldname]) && f.fieldtype !== "Check") missing.add(f.fieldname)
	}
	errors.value = missing
	return !missing.size
}
async function save() {
	if (!validate()) {
		toastError(t("form.required"))
		await nextTick()
		document.querySelector("[data-err='1']")?.scrollIntoView({ behavior: "smooth", block: "center" })
		return
	}
	saving.value = true
	try {
		const res = await post("engine.save", { doctype: doctype.value, doc: doc.value, lang: lang.value })
		toastOk(t("form.saved"))
		if (isNew.value) { skipGuard = true; return router.replace(docRoute(doctype.value, res.doc.name)) }
		await refresh(res)
		editing.value = false
	} catch (e) { toastError(errorText(e)) } finally { saving.value = false }
}
// leaving with unsaved edits asks first
const touched = computed(() => editing.value && JSON.stringify(doc.value) !== JSON.stringify(isNew.value ? { ...clone(meta.value?.defaults || {}), ...Object.fromEntries(Object.entries(route.query).filter(([k]) => k !== "edit")) } : payload.value?.doc))
onBeforeRouteLeave(() => {
	if (!skipGuard && touched.value && !window.confirm(t("form.unsaved"))) return false
})
function discard() {
	if (isNew.value) { skipGuard = true; return router.back() }
	doc.value = clone(payload.value.doc)
	errors.value = new Set()
	editing.value = false
}
async function run(action, workflowAction) {
	busyAction.value = action + (workflowAction || "")
	try {
		const res = await post("engine.action", { doctype: doctype.value, name: route.params.name, action, workflow_action: workflowAction, lang: lang.value })
		if (res.deleted) { skipGuard = true; toastOk(t("form.deleted")); return router.replace(`/m/${encodeURIComponent(doctype.value)}`) }
		await refresh(res)
		toastOk(t("form.done"))
	} catch (e) { toastError(errorText(e)) } finally { busyAction.value = ""; confirmAction.value = null; moreOpen.value = false }
}
async function attach(ev) {
	const file = ev.target.files?.[0]
	if (!file) return
	uploading.value = true
	try {
		await upload(file, { doctype: doctype.value, docname: route.params.name, isPrivate: true })
		await refresh(await get("engine.get", { doctype: doctype.value, name: route.params.name, lang: lang.value }))
	} catch (e) { toastError(errorText(e)) } finally { uploading.value = false; ev.target.value = "" }
}
async function removeFile(f) {
	try {
		await post("engine.remove_attachment", { doctype: doctype.value, name: route.params.name, file: f.name })
		payload.value.attachments = payload.value.attachments.filter((x) => x.name !== f.name)
	} catch (e) { toastError(errorText(e)) }
}
async function sendComment() {
	if (!comment.value.trim()) return
	try {
		await post("engine.add_comment", { doctype: doctype.value, name: route.params.name, text: comment.value })
		comment.value = ""
		await refresh(await get("engine.get", { doctype: doctype.value, name: route.params.name, lang: lang.value }))
	} catch (e) { toastError(errorText(e)) }
}
</script>

<template>
	<div class="pb-40">
		<PageHeader :title="title" :subtitle="isNew ? '' : route.params.name">
			<template #actions>
				<button v-if="hasMore && !editing" class="grid h-10 w-10 place-items-center rounded-full active:bg-surface-2" :aria-label="t('form.more')" @click="moreOpen = true"><EllipsisVertical :size="21" /></button>
			</template>
		</PageHeader>

		<div v-if="loading" class="space-y-3 px-4"><div class="skeleton h-14 rounded-2xl" /><div v-for="i in 3" :key="i" class="skeleton h-28 rounded-2xl" /></div>
		<div v-else-if="failed" class="px-4"><div class="card p-6 text-center"><p class="font-semibold">{{ t("err.load") }}</p><p class="mt-1 text-sm text-muted">{{ failed }}</p></div></div>

		<div v-else class="space-y-4 px-4">
			<!-- view: header card, the facts that matter, then a clean list of the remaining fields -->
			<template v-if="!isNew && !editing">
				<component :is="hero.component" v-if="hero" :doc="doc" :meta="meta" :payload="payload" :facts="facts" :status="heroStatus" />
				<DocHero v-else :title="docTitle" :kicker="route.params.name" :person="person" :status="heroStatus" :icon="mod?.icon" :color="mod?.color" :facts="facts" :modified="doc.modified" />
				<Notice v-if="payload.notice" :notice="payload.notice" />

				<section v-for="(s, n) in sections" :key="s.i" class="card overflow-hidden">
					<button type="button" class="flex w-full items-center justify-between px-4 pt-4 text-start" :class="s.collapsible ? '' : 'pointer-events-none'" @click="s.collapsible && (collapsed[s.i] = !collapsed[s.i])">
						<h3 class="text-[13px] font-bold uppercase tracking-wide text-muted">{{ s.label || (n === 0 ? t("form.details") : "") }}</h3>
						<ChevronDown v-if="s.collapsible" :size="18" class="text-muted transition" :class="collapsed[s.i] ? '-rotate-90 rtl:rotate-90' : ''" />
					</button>
					<dl v-show="!collapsed[s.i]" class="divide-y divide-line px-4 pb-1">
						<FieldValue v-for="f in s.fields" :key="f.fieldname" :field="f" :value="doc[f.fieldname]" :doc="doc" :title="titles[f.fieldname]" />
					</dl>
				</section>

				<section v-if="showTimeline" class="card p-4">
					<h3 class="mb-4 flex items-center gap-2 text-[13px] font-bold uppercase tracking-wide text-muted"><History :size="15" /> {{ t("form.activity") }}</h3>
					<Timeline :events="payload.activity" :styles="meta.workflow?.styles || {}" />
				</section>
			</template>

			<!-- edit / new -->
			<template v-else>
				<div v-if="!isNew" class="flex flex-wrap items-center gap-2">
					<StatusChip v-if="heroStatus" :value="heroStatus.value" :label="heroStatus.label" :style="heroStatus.style" />
					<span class="text-xs text-muted">{{ docTitle }} · {{ relative(doc.modified) }}</span>
				</div>

				<component :is="editor" v-if="editor" :doc="doc" :name="route.params.name" />

				<section v-for="s in sections" :key="s.i" class="card overflow-hidden">
					<button v-if="s.label" type="button" class="flex w-full items-center justify-between px-4 pb-1 pt-4 text-start" @click="s.collapsible && (collapsed[s.i] = !collapsed[s.i])">
						<h3 class="text-[13px] font-bold uppercase tracking-wide text-muted">{{ s.label }}</h3>
						<ChevronDown v-if="s.collapsible" :size="18" class="text-muted transition" :class="collapsed[s.i] ? '-rotate-90 rtl:rotate-90' : ''" />
					</button>
					<div v-show="!collapsed[s.i]" class="space-y-4 p-4" :class="s.label ? 'pt-3' : ''">
						<div v-for="f in s.fields" :key="f.fieldname" :data-err="errors.has(f.fieldname) ? '1' : null">
							<DynamicField
								v-model="doc[f.fieldname]"
								:field="f"
								:doc="doc"
								:doctype="doctype"
								:title="titles[f.fieldname]"
								:read-only="readOnly(f)"
								:required="stateOf(f).required"
								:error="errors.has(f.fieldname)"
								@title="(x) => (titles[f.fieldname] = x)"
							/>
						</div>
					</div>
				</section>
			</template>

			<!-- attachments -->
			<section v-if="!isNew && meta.layout?.attachments && (payload.attachments.length || canEdit || canEditSubmitted)" class="card p-4">
				<h3 class="mb-3 text-[13px] font-bold uppercase tracking-wide text-muted">{{ t("form.attachments") }}</h3>
				<div class="space-y-2">
					<div v-for="f in payload.attachments" :key="f.name" class="flex items-center gap-3 rounded-xl bg-surface-2 px-3 py-2.5">
						<Paperclip :size="17" class="shrink-0 text-brand-600" />
						<a :href="f.file_url" target="_blank" class="min-w-0 flex-1 truncate text-sm font-semibold">{{ f.file_name }}</a>
						<button v-if="perms.write" class="text-bad" @click="removeFile(f)"><X :size="17" /></button>
					</div>
				</div>
				<label v-if="perms.write" class="btn btn-soft mt-3 w-full cursor-pointer">
					<LoaderCircle v-if="uploading" :size="18" class="animate-spin" /><Paperclip v-else :size="18" /> {{ t("form.add_file") }}
					<input type="file" class="sr-only" @change="attach" />
				</label>
			</section>

			<!-- comments -->
			<section v-if="!isNew" class="card p-4">
				<h3 class="mb-3 flex items-center gap-2 text-[13px] font-bold uppercase tracking-wide text-muted"><MessageSquare :size="15" /> {{ t("form.comments") }}</h3>
				<div class="space-y-3">
					<div v-for="c in payload.comments" :key="c.name" class="flex gap-3">
						<Avatar :name="c.by" :size="32" />
						<div class="min-w-0 flex-1 rounded-2xl rounded-ss-md bg-surface-2 px-3.5 py-2.5">
							<p class="text-xs"><b>{{ c.by }}</b> <span class="text-muted">· {{ relative(c.creation) }}</span></p>
							<p class="mt-0.5 whitespace-pre-line text-sm">{{ c.content }}</p>
						</div>
					</div>
				</div>
				<div class="mt-3 flex gap-2">
					<input v-model="comment" class="input" :placeholder="t('form.comment_ph')" @keyup.enter="sendComment" />
					<button class="grid h-12 w-12 shrink-0 place-items-center rounded-xl bg-brand-600 text-white disabled:opacity-40" :disabled="!comment.trim()" @click="sendComment"><Send :size="18" class="rtl:-scale-x-100" /></button>
				</div>
			</section>
		</div>

		<!-- action bar -->
		<div v-if="!loading && !failed" class="fixed inset-x-0 bottom-0 z-40 mx-auto max-w-[520px] border-t border-line bg-bg/90 px-4 pb-4 pt-3 backdrop-blur-xl safe-bottom">
			<div v-if="editing" class="flex gap-2">
				<button class="btn btn-ghost btn-lg" @click="discard"><X :size="19" /> {{ t("cancel") }}</button>
				<button class="btn btn-primary btn-lg flex-1" :disabled="saving" @click="save">
					<LoaderCircle v-if="saving" :size="20" class="animate-spin" /><Save v-else :size="19" /> {{ isNew ? t("form.create") : t("form.save") }}
				</button>
			</div>
			<div v-else class="flex flex-wrap gap-2">
				<button v-for="tr in transitions" :key="tr.action" class="btn btn-primary btn-lg min-w-[120px] flex-1" :disabled="!!busyAction" @click="run('workflow', tr.action)">
					<LoaderCircle v-if="busyAction === 'workflow' + tr.action" :size="19" class="animate-spin" />{{ tr.label || tr.action }}
				</button>
				<button v-if="canSubmit" class="btn btn-ok btn-lg flex-1" :disabled="!!busyAction" @click="confirmAction = 'submit'"><Send :size="19" class="rtl:-scale-x-100" /> {{ t("form.submit") }}</button>
				<button v-if="canEdit || canEditSubmitted" class="btn btn-lg flex-1" :class="canSubmit ? 'btn-ghost' : 'btn-primary'" @click="editing = true"><Pencil :size="19" /> {{ t("form.edit") }}</button>
				<p v-if="!transitions.length && !canSubmit && !canEdit && !canEditSubmitted" class="w-full py-1 text-center text-sm text-muted">{{ t("form.read_only") }}</p>
			</div>
		</div>

		<!-- more actions -->
		<Sheet v-model="moreOpen" :title="t('form.more')">
			<div class="space-y-2">
				<button v-if="canCancel" class="btn btn-ghost w-full justify-start text-warn" @click="confirmAction = 'cancel'"><Ban :size="19" /> {{ t("form.cancel_doc") }}</button>
				<button v-if="canDelete" class="btn btn-ghost w-full justify-start text-bad" @click="confirmAction = 'delete'"><Trash2 :size="19" /> {{ t("form.delete") }}</button>
			</div>
		</Sheet>

		<Sheet :model-value="!!confirmAction" :title="t('form.confirm')" @update:model-value="confirmAction = null">
			<p class="text-muted">{{ t(`form.confirm_${confirmAction}`) }}</p>
			<template #footer>
				<div class="flex gap-2">
					<button class="btn btn-ghost btn-lg" @click="confirmAction = null">{{ t("cancel") }}</button>
					<button class="btn btn-lg flex-1" :class="confirmAction === 'submit' ? 'btn-ok' : 'btn-danger'" :disabled="!!busyAction" @click="run(confirmAction)">
						<LoaderCircle v-if="busyAction" :size="19" class="animate-spin" />{{ t("confirm") }}
					</button>
				</div>
			</template>
		</Sheet>
	</div>
</template>
