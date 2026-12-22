<script setup>
import { ref, onMounted } from "vue"
import { ChevronRight } from "lucide-vue-next"
import { get } from "@/lib/api"
import { app } from "@/lib/store"
import { t } from "@/lib/i18n"
import { fmtMonth, fmtDateShort, parse, range } from "@/lib/format"
import PageHeader from "@/components/PageHeader.vue"
import MaskedAmount from "@/components/MaskedAmount.vue"
import StatusChip from "@/components/StatusChip.vue"
import EmptyState from "@/components/EmptyState.vue"

const data = ref(null)
const year = ref(null)
const loading = ref(true)

async function load() {
	loading.value = true
	try {
		data.value = await get("payroll.slips", { year: year.value })
		year.value = data.value.year
	} finally { loading.value = false }
}
onMounted(load)
const pick = (y) => { year.value = y; load() }
</script>

<template>
	<div class="pb-32">
		<PageHeader :title="t('mod.payslips')" />
		<div class="px-4">
			<div v-if="loading && !data" class="space-y-3"><div v-for="i in 4" :key="i" class="skeleton h-[76px] rounded-2xl" /></div>
			<template v-else-if="data">
				<div v-if="data.years.length > 1" class="mb-4 flex gap-2 overflow-x-auto">
					<button v-for="y in data.years" :key="y" class="rounded-full px-4 py-1.5 text-sm font-bold transition" :class="y === data.year ? 'bg-brand-600 text-white' : 'bg-surface-2 text-muted'" @click="pick(y)">{{ y }}</button>
				</div>

				<div v-if="data.slips.length" class="hero-brand mb-5 rounded-[22px] p-5 shadow-float">
					<p class="text-sm text-white/75">{{ t("pay.total_year", { y: data.year }) }}</p>
					<p class="mt-1 text-3xl font-bold"><MaskedAmount :value="data.ytd_net" :currency="data.slips[0].currency || app.currency" :masked="data.mask" /></p>
					<p class="mt-1 text-sm text-white/70">{{ t("pay.count", { n: data.slips.length }) }}</p>
				</div>

				<EmptyState v-if="!data.slips.length" icon="wallet" :title="t('pay.none')" :text="t('pay.none_hint')" />
				<div v-else class="card divide-line">
					<router-link v-for="s in data.slips" :key="s.name" :to="`/payslips/${encodeURIComponent(s.name)}`" class="row active:bg-surface-2">
						<span class="grid h-11 w-11 shrink-0 place-items-center rounded-2xl tile-brand text-xs font-bold">{{ parse(s.end_date).getMonth() + 1 }}/{{ String(parse(s.end_date).getFullYear()).slice(2) }}</span>
						<div class="min-w-0 flex-1">
							<p class="font-bold">{{ fmtMonth(s.end_date) }}</p>
							<p class="tabular text-[13px] text-muted">{{ range(fmtDateShort(s.start_date), fmtDateShort(s.end_date)) }}</p>
						</div>
						<div class="text-end">
							<p class="font-bold"><MaskedAmount :value="s.net_pay" :currency="s.currency || app.currency" :masked="data.mask" bare /></p>
							<StatusChip v-if="s.status && s.status !== 'Submitted'" :value="s.status" />
						</div>
						<ChevronRight :size="18" class="text-muted rtl:rotate-180" />
					</router-link>
				</div>
			</template>
		</div>
	</div>
</template>
