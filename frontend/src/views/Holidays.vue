<script setup>
import { ref, computed, onMounted } from "vue"
import { PartyPopper, Moon } from "lucide-vue-next"
import { get } from "@/lib/api"
import { t } from "@/lib/i18n"
import { fmtDate, daysUntil } from "@/lib/format"
import PageHeader from "@/components/PageHeader.vue"
import EmptyState from "@/components/EmptyState.vue"

const data = ref(null)
const showOffs = ref(false)
onMounted(async () => { data.value = await get("attendance.holidays") })
const rows = computed(() => (data.value?.holidays || []).filter((h) => showOffs.value || !h.weekly_off))
const upcomingIdx = computed(() => rows.value.findIndex((h) => daysUntil(h.date) >= 0))
</script>

<template>
	<div class="pb-32">
		<PageHeader :title="t('mod.holidays')" :subtitle="data?.holiday_list" />
		<div class="space-y-3 px-4">
			<label class="card flex cursor-pointer items-center justify-between px-4 py-3">
				<span class="flex items-center gap-2 font-semibold"><Moon :size="18" class="text-muted" /> {{ t("hol.show_offs") }}</span>
				<input v-model="showOffs" type="checkbox" class="peer sr-only" />
				<span class="relative h-7 w-12 shrink-0 rounded-full bg-line transition peer-checked:bg-brand-600 after:absolute after:start-0.5 after:top-0.5 after:h-6 after:w-6 after:rounded-full after:bg-white after:shadow after:transition peer-checked:after:translate-x-5 rtl:peer-checked:after:-translate-x-5" />
			</label>
			<div v-if="!data" class="space-y-2"><div v-for="i in 5" :key="i" class="skeleton h-16 rounded-2xl" /></div>
			<EmptyState v-else-if="!rows.length" icon="party-popper" :title="t('hol.none')" />
			<div v-else class="card divide-line">
				<div v-for="(h, i) in rows" :key="h.date" class="row" :class="{ 'opacity-50': daysUntil(h.date) < 0 }">
					<span class="grid h-11 w-11 shrink-0 place-items-center rounded-xl text-center leading-none" :class="h.weekly_off ? 'bg-surface-2 text-muted' : 'tile-brand'">
						<span class="tabular text-base font-bold">{{ new Date(h.date + "T00:00").getDate() }}</span>
					</span>
					<div class="min-w-0 flex-1">
						<p class="truncate font-semibold">{{ h.description || t("hol.weekly_off") }}</p>
						<p class="text-[13px] text-muted">{{ fmtDate(h.date, { weekday: "long", month: "long" }) }}</p>
					</div>
					<span v-if="i === upcomingIdx" class="chip bg-brand-500/12 text-brand-700 dark:text-brand-200"><PartyPopper :size="13" /> {{ t("hol.next") }}</span>
				</div>
			</div>
		</div>
	</div>
</template>
