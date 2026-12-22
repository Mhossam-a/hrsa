<script setup>
import { ref, computed, onMounted } from "vue"
import { Package, HandCoins, ArrowDownLeft, ArrowUpRight, ChevronRight } from "lucide-vue-next"
import { get } from "@/lib/api"
import { app, docModule } from "@/lib/store"
import { t } from "@/lib/i18n"
import { fmtDate, fmtMoney, fmtNumber } from "@/lib/format"
import { docRoute } from "@/lib/modules"
import PageHeader from "@/components/PageHeader.vue"
import Segmented from "@/components/Segmented.vue"
import MaskedAmount from "@/components/MaskedAmount.vue"
import EmptyState from "@/components/EmptyState.vue"
import StatusChip from "@/components/StatusChip.vue"

const data = ref(null)
const tab = ref("assets")
const loading = ref(true)
onMounted(async () => {
	try { data.value = await get("custody.overview") } finally { loading.value = false }
})
const tabs = computed(() => [
	{ value: "assets", label: t("cus.assets"), badge: 0 },
	{ value: "advances", label: t("cus.advances") },
	{ value: "history", label: t("cus.history") },
])
const balance = computed(() => (data.value?.advances || []).reduce((s, a) => s + Math.max(a.balance, 0), 0))
const advanceModule = computed(() => docModule("Employee Advance"))
</script>

<template>
	<div class="pb-32">
		<PageHeader :title="t('mod.custody')" />
		<div class="space-y-4 px-4">
			<Segmented v-model="tab" :options="tabs" />

			<div v-if="loading" class="space-y-3"><div v-for="i in 3" :key="i" class="skeleton h-24 rounded-2xl" /></div>

			<template v-else-if="data">
				<!-- assets -->
				<template v-if="tab === 'assets'">
					<EmptyState v-if="!data.assets.length" icon="package" :title="t('cus.none_assets')" :text="t('cus.none_assets_hint')" />
					<div v-for="a in data.assets" :key="a.name" class="card flex gap-4 p-4">
						<img v-if="a.image" :src="a.image" class="h-16 w-16 shrink-0 rounded-2xl object-cover" alt="" />
						<span v-else class="grid h-16 w-16 shrink-0 place-items-center rounded-2xl tile-brand"><Package :size="28" /></span>
						<div class="min-w-0 flex-1">
							<div class="flex items-start justify-between gap-2">
								<p class="line-clamp-2 font-bold leading-snug">{{ a.asset_name || a.item_name || a.name }}</p>
								<StatusChip v-if="a.status && a.status !== 'Submitted'" :value="a.status" />
							</div>
							<p class="mt-0.5 text-[13px] text-muted">{{ a.name }}<template v-if="a.asset_category"> · {{ a.asset_category }}</template></p>
							<div class="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
								<span v-if="a.location">📍 {{ a.location }}</span>
								<span v-if="a.serial_no">S/N {{ a.serial_no }}</span>
								<span v-if="a.available_for_use_date || a.purchase_date">{{ fmtDate(a.available_for_use_date || a.purchase_date) }}</span>
							</div>
						</div>
					</div>
				</template>

				<!-- cash advances -->
				<template v-else-if="tab === 'advances'">
					<div v-if="data.advances.length" class="hero-brand rounded-[22px] p-5 shadow-float">
						<p class="text-sm text-white/80">{{ t("cus.outstanding") }}</p>
						<p class="mt-1 text-3xl font-bold"><MaskedAmount :value="balance" :currency="data.advances[0].currency || app.currency" :masked="data.mask" /></p>
					</div>
					<EmptyState v-if="!data.advances.length" icon="hand-coins" :title="t('cus.none_adv')" :text="t('cus.none_adv_hint')" />
					<component :is="advanceModule ? 'router-link' : 'div'" v-for="a in data.advances" :key="a.name" :to="advanceModule ? docRoute('Employee Advance', a.name) : undefined" class="card block p-4">
						<div class="flex items-start justify-between gap-2">
							<div class="min-w-0">
								<p class="truncate font-bold">{{ a.purpose || a.name }}</p>
								<p class="text-[13px] text-muted">{{ a.name }} · {{ fmtDate(a.posting_date) }}</p>
							</div>
							<StatusChip :value="a.status" />
						</div>
						<div class="mt-3 grid grid-cols-3 gap-2 text-center">
							<div class="rounded-xl bg-surface-2 py-2"><p class="text-[11px] text-muted">{{ t("cus.paid") }}</p><p class="text-sm font-bold"><MaskedAmount :value="a.paid_amount" :currency="a.currency || app.currency" :masked="data.mask" bare /></p></div>
							<div class="rounded-xl bg-surface-2 py-2"><p class="text-[11px] text-muted">{{ t("cus.claimed") }}</p><p class="text-sm font-bold"><MaskedAmount :value="a.claimed_amount" :currency="a.currency || app.currency" :masked="data.mask" bare /></p></div>
							<div class="rounded-xl bg-warn/10 py-2"><p class="text-[11px] text-warn">{{ t("cus.balance") }}</p><p class="text-sm font-bold text-warn"><MaskedAmount :value="a.balance" :currency="a.currency || app.currency" :masked="data.mask" bare /></p></div>
						</div>
					</component>
				</template>

				<!-- movements -->
				<template v-else>
					<EmptyState v-if="!data.history.length" icon="clock" :title="t('cus.none_hist')" />
					<div v-else class="card divide-line">
						<div v-for="(h, i) in data.history" :key="i" class="row">
							<span class="grid h-10 w-10 shrink-0 place-items-center rounded-xl" :class="h.to_employee && !h.from_employee ? 'bg-ok/12 text-ok' : 'bg-info/12 text-info'">
								<component :is="h.to_employee && !h.from_employee ? ArrowDownLeft : ArrowUpRight" :size="20" />
							</span>
							<div class="min-w-0 flex-1">
								<p class="truncate font-semibold">{{ h.asset_name || h.asset }}</p>
								<p class="text-[13px] text-muted">{{ h.purpose ? t(`mv.${h.purpose}`) : "" }} · {{ fmtDate(h.transaction_date) }}</p>
							</div>
						</div>
					</div>
				</template>
			</template>
		</div>
	</div>
</template>
