<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount } from "vue"
import { useRoute, useRouter } from "vue-router"
import { Plus, Search, LoaderCircle } from "lucide-vue-next"
import { get } from "@/lib/api"
import { app, docModule } from "@/lib/store"
import { t, lang } from "@/lib/i18n"
import { getMeta, flatFields, displayValue } from "@/lib/doctype"
import { relative } from "@/lib/format"
import { docRoute, moduleLabel } from "@/lib/modules"
import PageHeader from "@/components/PageHeader.vue"
import ModuleIcon from "@/components/ModuleIcon.vue"
import StatusChip from "@/components/StatusChip.vue"
import EmptyState from "@/components/EmptyState.vue"
import Segmented from "@/components/Segmented.vue"

const route = useRoute()
const router = useRouter()
const doctype = computed(() => route.params.doctype)
const mod = computed(() => docModule(doctype.value))

const meta = ref(null)
const rows = ref([])
const hasMore = ref(false)
const loading = ref(true)
const loadingMore = ref(false)
const error = ref(null)
const q = ref("")
const status = ref("")
const scope = ref(null)
const sentinel = ref(null)
let observer, timer

const fieldMap = computed(() => Object.fromEntries(meta.value ? flatFields(meta.value).map((f) => [f.fieldname, f]) : []))
const cols = computed(() => (meta.value?.list_fields || []).map((n) => fieldMap.value[n]).filter(Boolean))
const title = computed(() => (mod.value ? moduleLabel(mod.value) : meta.value?.label || doctype.value))
const canCreate = computed(() => meta.value?.config.allow_create && meta.value.permissions.create && mod.value?.can_create !== false)
const showScope = computed(() => meta.value?.config.scope === "Mine" && app.isAdmin)

async function fetchRows(reset) {
	if (reset) { loading.value = true; rows.value = [] } else loadingMore.value = true
	try {
		const res = await get("engine.records", {
			doctype: doctype.value,
			search: q.value || undefined,
			status: status.value || undefined,
			scope: scope.value || undefined,
			start: reset ? 0 : rows.value.length,
			page_length: 20,
			lang: lang.value,
		})
		rows.value = reset ? res.rows : [...rows.value, ...res.rows]
		hasMore.value = res.has_more
		error.value = null
	} catch (e) { error.value = e.message } finally { loading.value = false; loadingMore.value = false }
}

async function init() {
	loading.value = true
	meta.value = null
	try {
		meta.value = await getMeta(doctype.value)
		scope.value = meta.value.config.scope === "Mine" ? "Mine" : null
		await fetchRows(true)
	} catch (e) { error.value = e.message; loading.value = false }
}
onMounted(() => {
	init()
	observer = new IntersectionObserver((e) => e[0].isIntersecting && hasMore.value && !loadingMore.value && !loading.value && fetchRows(false), { rootMargin: "300px" })
})
onBeforeUnmount(() => observer?.disconnect())
watch(sentinel, (el) => el && observer?.observe(el))
watch([doctype, lang], init)
watch([status, scope], () => meta.value && fetchRows(true))
watch(q, () => { clearTimeout(timer); timer = setTimeout(() => fetchRows(true), 300) })

const statusLabel = (v) => meta.value?.status_options.find((o) => o.value === v)?.label || v
const statusStyle = (v) => meta.value?.workflow?.styles?.[v]
const docstatusLabel = (r) => (r.docstatus === 1 ? "Submitted" : r.docstatus === 2 ? "Cancelled" : "Draft")
// in "my requests" the employee name would repeat on every card: lead with the document number instead
const own = computed(() => scope.value === "Mine")
const cardTitle = (r) => (own.value && r._title === r.employee_name ? r.name : r._title)
const cardSub = (r) => (cardTitle(r) === r.name ? relative(r.modified) : `${r.name} · ${relative(r.modified)}`)
const facts = (r) => cols.value.filter((c) => r[c.fieldname] !== null && r[c.fieldname] !== undefined && r[c.fieldname] !== "")
</script>

<template>
	<div class="pb-32">
		<PageHeader :title="title" back="/services" />
		<div class="space-y-3 px-4">
			<div class="relative">
				<Search :size="19" class="pointer-events-none absolute start-3.5 top-1/2 -translate-y-1/2 text-muted" />
				<input v-model="q" class="input ps-11" :placeholder="t('search')" />
			</div>

			<Segmented v-if="showScope" v-model="scope" :options="[{ value: 'Mine', label: t('list.mine') }, { value: 'All permitted', label: t('list.all') }]" />

			<div v-if="meta?.status_options?.length" class="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1">
				<button class="shrink-0 rounded-full px-3.5 py-1.5 text-sm font-semibold transition" :class="!status ? 'bg-brand-600 text-white' : 'bg-surface-2 text-muted'" @click="status = ''">{{ t("list.all") }}</button>
				<button v-for="o in meta.status_options" :key="o.value" class="shrink-0 rounded-full px-3.5 py-1.5 text-sm font-semibold transition" :class="status === o.value ? 'bg-brand-600 text-white' : 'bg-surface-2 text-muted'" @click="status = o.value">{{ o.label || o.value }}</button>
			</div>

			<div v-if="loading" class="space-y-3"><div v-for="i in 4" :key="i" class="skeleton h-[88px] rounded-2xl" /></div>

			<div v-else-if="error" class="card p-6 text-center">
				<p class="font-semibold">{{ t("err.load") }}</p><p class="mt-1 text-sm text-muted">{{ error }}</p>
				<button class="btn btn-primary mt-3" @click="init">{{ t("retry") }}</button>
			</div>

			<EmptyState v-else-if="!rows.length" :icon="mod?.icon || 'file-text'" :title="t('list.empty')" :text="canCreate ? t('list.empty_hint') : ''">
				<router-link v-if="canCreate" :to="`${docRoute(doctype)}/new`" class="btn btn-primary"><Plus :size="18" /> {{ t("list.new") }}</router-link>
			</EmptyState>

			<template v-else>
				<router-link
					v-for="r in rows"
					:key="r.name"
					:to="docRoute(doctype, r.name)"
					class="card block p-4 transition active:scale-[0.985]"
				>
					<div class="flex items-start gap-3">
						<ModuleIcon :name="mod?.icon || 'file-text'" :color="mod?.color" :size="42" />
						<div class="min-w-0 flex-1">
							<div class="flex items-start justify-between gap-2">
								<p class="break-words font-bold leading-snug">{{ cardTitle(r) }}</p>
								<StatusChip v-if="r._status" :value="r._status" :label="statusLabel(r._status)" :style="statusStyle(r._status)" class="shrink-0" />
								<StatusChip v-else-if="meta?.is_submittable" :value="docstatusLabel(r)" class="shrink-0" />
							</div>
							<p class="mt-0.5 truncate text-[12.5px] text-muted">{{ cardSub(r) }}</p>
						</div>
					</div>
					<div v-if="facts(r).length" class="mt-3 grid grid-cols-2 gap-2">
						<div v-for="(c, i) in facts(r)" :key="c.fieldname" class="min-w-0 rounded-xl bg-surface-2 px-3 py-2" :class="i === facts(r).length - 1 && facts(r).length % 2 === 1 ? 'col-span-2' : ''">
							<p class="truncate text-[11px] font-medium text-muted">{{ c.label }}</p>
							<p class="tabular mt-0.5 break-words text-[13.5px] font-bold leading-snug">{{ displayValue(c, r[c.fieldname], { doc: r }) }}</p>
						</div>
					</div>
				</router-link>
				<div ref="sentinel" class="flex h-12 items-center justify-center"><LoaderCircle v-if="loadingMore" :size="22" class="animate-spin text-muted" /></div>
			</template>
		</div>

		<router-link v-if="canCreate && !loading" :to="`${docRoute(doctype)}/new`" class="fixed bottom-28 end-5 z-30 grid h-14 w-14 place-items-center rounded-2xl bg-brand-600 text-white shadow-float active:scale-95 sm:end-[calc(50%-240px)]">
			<Plus :size="26" />
		</router-link>
	</div>
</template>
