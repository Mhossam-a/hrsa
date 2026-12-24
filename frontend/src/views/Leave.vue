<script setup>
import { ref, onMounted } from "vue"
import { CalendarPlus, ChevronRight } from "lucide-vue-next"
import { get } from "@/lib/api"
import { t, lang } from "@/lib/i18n"
import { daysLabel, fmtDateShort, fmtNumber, range } from "@/lib/format"
import { docRoute } from "@/lib/modules"
import PageHeader from "@/components/PageHeader.vue"
import Ring from "@/components/Ring.vue"
import StatusChip from "@/components/StatusChip.vue"
import EmptyState from "@/components/EmptyState.vue"

const data = ref(null)
const loading = ref(true)
onMounted(async () => {
	try { data.value = await get("leave.overview", { lang: lang.value }) } finally { loading.value = false }
})
</script>

<template>
	<div class="pb-32">
		<PageHeader :title="t('mod.leave')" />
		<div class="px-4">
			<div v-if="loading" class="grid grid-cols-2 gap-3"><div v-for="i in 4" :key="i" class="skeleton h-[128px] rounded-2xl" /></div>
			<template v-else-if="data">
				<div v-if="data.balances.length" class="grid grid-cols-2 gap-3">
					<div v-for="b in data.balances" :key="b.leave_type" class="card flex flex-col items-center gap-3 p-4 text-center">
						<Ring :value="b.total ? b.remaining / b.total : 0" :size="76" :stroke="8" color="rgb(var(--brand-600))">
							<span class="tabular text-xl font-bold">{{ fmtNumber(b.remaining, 1) }}</span>
						</Ring>
						<div>
							<p class="line-clamp-1 font-bold">{{ b.label }}</p>
							<p class="tabular mt-0.5 text-xs text-muted">{{ t("leave.used_of", { used: fmtNumber(b.used, 1), total: fmtNumber(b.total, 1) }) }}</p>
							<p v-if="b.pending" class="mt-1 text-xs font-semibold text-warn">{{ t("leave.pending_days", { n: daysLabel(b.pending) }) }}</p>
						</div>
					</div>
				</div>
				<p v-else class="card p-5 text-center text-sm text-muted">{{ t("leave.no_alloc") }}</p>

				<router-link v-if="data.can_create" to="/leave/new" class="btn btn-primary btn-lg mt-4 w-full">
					<CalendarPlus :size="20" /> {{ t("leave.apply") }}
				</router-link>

				<h2 class="section-title mb-3 mt-7">{{ t("leave.history") }}</h2>
				<EmptyState v-if="!data.history.length" icon="tree-palm" :title="t('leave.none')" :text="t('leave.none_hint')" />
				<div v-else class="card divide-line">
					<router-link v-for="h in data.history" :key="h.name" :to="docRoute('Leave Application', h.name)" class="row active:bg-surface-2">
						<div class="min-w-0 flex-1">
							<p class="truncate font-semibold">{{ h.label }}</p>
							<p class="tabular truncate text-[13px] text-muted">
								{{ h.to_date !== h.from_date ? range(fmtDateShort(h.from_date), fmtDateShort(h.to_date)) : fmtDateShort(h.from_date) }}
								· {{ daysLabel(h.total_leave_days) }}
							</p>
						</div>
						<StatusChip :value="h.status" />
						<ChevronRight :size="18" class="text-muted rtl:rotate-180" />
					</router-link>
				</div>
			</template>
		</div>
	</div>
</template>
