<script setup>
import { ref, computed, onMounted, watch } from "vue"
import { useRoute, useRouter } from "vue-router"
import { Check, X, ChevronRight, Bell, LoaderCircle, ExternalLink } from "lucide-vue-next"
import { get, post, errorText } from "@/lib/api"
import { app } from "@/lib/store"
import { t, lang } from "@/lib/i18n"
import { relative, fmtDateShort, fmtMoney, fmtNumber } from "@/lib/format"
import { docRoute } from "@/lib/modules"
import { toastOk, toastError } from "@/lib/toast"
import PageHeader from "@/components/PageHeader.vue"
import Segmented from "@/components/Segmented.vue"
import Avatar from "@/components/Avatar.vue"
import Sheet from "@/components/Sheet.vue"
import EmptyState from "@/components/EmptyState.vue"
import StatusChip from "@/components/StatusChip.vue"
import Notice from "@/components/Notice.vue"

const route = useRoute()
const router = useRouter()
const tab = ref(route.query.tab === "notifications" ? "notifications" : "approvals")
const approvals = ref([])
const notes = ref([])
const loading = ref(true)
const busy = ref(null)
const rejecting = ref(null)
const wfAsk = ref(null) // {item, a}: a workflow action that asks for a reason first
const comment = ref("")

async function load() {
	loading.value = true
	try {
		const [a, n] = await Promise.all([
			get("approvals.pending", { lang: lang.value }),
			get("core.notifications"),
		])
		approvals.value = a.items
		notes.value = n.items
		app.approvals = a.items.length
		app.unread = n.unread
	} finally { loading.value = false }
}
onMounted(load)
watch(lang, load)

const tabs = computed(() => [
	{ value: "approvals", label: t("inbox.approvals"), badge: approvals.value.length },
	{ value: "notifications", label: t("inbox.notifications"), badge: app.unread },
])

const keyOf = (i) => i.doctype + i.name
const hasSimple = (i) => !i.workflow

async function decide(item, action) {
	busy.value = keyOf(item)
	try {
		await post("approvals.act", { doctype: item.doctype, name: item.name, action, comment: comment.value || undefined })
		approvals.value = approvals.value.filter((x) => keyOf(x) !== keyOf(item))
		app.approvals = approvals.value.length
		toastOk(action === "approve" ? t("inbox.approved") : t("inbox.rejected"))
	} catch (e) {
		toastError(errorText(e))
	} finally {
		busy.value = null; rejecting.value = null; comment.value = ""
	}
}

async function runAction(item, a, reason) {
	busy.value = keyOf(item)
	try {
		await post("approvals.act", { doctype: item.doctype, name: item.name, action: "workflow", workflow_action: a.action, comment: reason || undefined })
		toastOk(a.label || a.action)
		await load() // the document may now wait for somebody else, or for me at the next stage
	} catch (e) {
		toastError(errorText(e))
	} finally {
		busy.value = null; wfAsk.value = null; comment.value = ""
	}
}
const wfClass = (a) => (a.style === "Success" ? "btn-ok" : a.style === "Danger" ? "btn-ghost text-bad" : a.style === "Warning" ? "btn-soft" : "btn-primary")
const onAction = (item, a) => (a.style === "Danger" ? (wfAsk.value = { item, a }) : runAction(item, a))

const open = (i) => router.push(docRoute(i.doctype, i.name))
function value(l) {
	if (l.fieldtype === "Date") return fmtDateShort(l.value)
	if (l.fieldtype === "Currency") return fmtMoney(l.value, app.currency)
	if (["Float", "Int"].includes(l.fieldtype)) return fmtNumber(l.value, 1)
	return String(l.value).slice(0, 90)
}

async function openNote(n) {
	if (!n.read) {
		n.read = 1
		app.unread = Math.max(0, app.unread - 1)
		post("core.mark_notification_read", { name: n.name }).catch(() => {})
	}
	if (n.document_type && n.document_name) router.push(docRoute(n.document_type, n.document_name))
}
async function readAll() {
	notes.value.forEach((n) => (n.read = 1))
	app.unread = 0
	post("core.mark_notification_read", {}).catch(() => {})
}
</script>

<template>
	<div class="pb-32">
		<PageHeader :title="t('tab.inbox')" :back="false" />
		<div class="space-y-4 px-4">
			<Segmented v-model="tab" :options="tabs" />

			<div v-if="loading" class="space-y-3"><div v-for="i in 3" :key="i" class="skeleton h-32 rounded-2xl" /></div>

			<template v-else-if="tab === 'approvals'">
				<EmptyState v-if="!approvals.length" icon="stamp" :title="t('inbox.none')" :text="t('inbox.none_hint')" />
				<article v-for="i in approvals" :key="keyOf(i)" class="card overflow-hidden">
					<button class="flex w-full items-start gap-3 p-4 text-start" @click="open(i)">
						<Avatar :name="i.employee_name || i.title" :size="44" />
						<div class="min-w-0 flex-1">
							<div class="flex items-start justify-between gap-2">
								<p class="font-bold leading-snug">{{ i.employee_name || i.name }}</p>
								<span class="shrink-0 text-xs text-muted">{{ relative(i.created) }}</span>
							</div>
							<StatusChip v-if="i.workflow && i.state" :value="i.state" :label="i.state_label" class="mt-1" />
							<p class="text-[13px] text-muted">{{ i.title }} · {{ i.name }}</p>
							<div v-if="i.lines.length" class="mt-2.5 space-y-1">
								<p v-for="l in i.lines" :key="l.label" class="flex gap-2 text-sm"><span class="shrink-0 text-muted">{{ (l.label || "").replace(/[^?؟]$/, "$&:") }}</span><span class="min-w-0 truncate font-medium">{{ value(l) }}</span></p>
							</div>
						</div>
					</button>
					<Notice v-if="i.notice" :notice="i.notice" class="mx-3 mb-3" />
					<div class="flex flex-wrap gap-2 border-t border-line p-3">
						<template v-if="i.workflow && i.actions?.length">
							<button v-for="a in i.actions.slice(0, i.actions.length > 3 ? 2 : 3)" :key="a.action" class="btn min-w-[96px] flex-1" :class="wfClass(a)" :disabled="busy === keyOf(i)" @click="onAction(i, a)">
								<LoaderCircle v-if="busy === keyOf(i)" :size="18" class="animate-spin" />{{ a.label || a.action }}
							</button>
							<button v-if="i.actions.length > 3" class="btn btn-ghost min-w-[96px] flex-1" @click="open(i)"><ExternalLink :size="17" /> {{ t("inbox.review") }}</button>
						</template>
						<template v-else-if="hasSimple(i)">
							<button class="btn btn-ghost flex-1 text-bad" :disabled="busy === keyOf(i)" @click="rejecting = i"><X :size="18" /> {{ t("inbox.reject") }}</button>
							<button class="btn btn-ok flex-1" :disabled="busy === keyOf(i)" @click="decide(i, 'approve')">
								<LoaderCircle v-if="busy === keyOf(i)" :size="18" class="animate-spin" /><Check v-else :size="18" /> {{ t("inbox.approve") }}
							</button>
						</template>
						<button v-else class="btn btn-soft flex-1" @click="open(i)"><ExternalLink :size="17" /> {{ t("inbox.review") }}</button>
					</div>
				</article>
			</template>

			<template v-else>
				<button v-if="notes.some((n) => !n.read)" class="ms-auto block text-sm font-semibold text-brand-600" @click="readAll">{{ t("inbox.read_all") }}</button>
				<EmptyState v-if="!notes.length" icon="bell" :title="t('inbox.no_notes')" />
				<div v-else class="card divide-line">
					<button v-for="n in notes" :key="n.name" class="row w-full text-start active:bg-surface-2" @click="openNote(n)">
						<span class="relative grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-brand-500/10 text-brand-600">
							<Bell :size="19" /><span v-if="!n.read" class="absolute -end-0.5 -top-0.5 h-3 w-3 rounded-full border-2 border-surface bg-accent-500" />
						</span>
						<div class="min-w-0 flex-1">
							<p class="line-clamp-2 text-sm" :class="n.read ? 'text-muted' : 'font-semibold'">{{ n.subject }}</p>
							<p class="mt-0.5 text-xs text-muted">{{ relative(n.creation) }}</p>
						</div>
						<ChevronRight v-if="n.document_name" :size="17" class="text-muted rtl:rotate-180" />
					</button>
				</div>
			</template>
		</div>

		<Sheet :model-value="!!(rejecting || wfAsk)" :title="wfAsk ? wfAsk.a.label || wfAsk.a.action : t('inbox.reject_title')" @update:model-value="rejecting = null; wfAsk = null">
			<label class="label">{{ t("inbox.reason") }}</label>
			<textarea v-model="comment" class="input" :placeholder="t('inbox.reason_ph')" />
			<template #footer>
				<button class="btn btn-danger btn-lg w-full" :disabled="!!busy" @click="wfAsk ? runAction(wfAsk.item, wfAsk.a, comment) : decide(rejecting, 'reject')"><X :size="19" /> {{ wfAsk ? wfAsk.a.label || wfAsk.a.action : t("inbox.reject") }}</button>
			</template>
		</Sheet>
	</div>
</template>
