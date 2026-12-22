<script setup>
import { ref, computed } from "vue"
import { Search, ChevronRight, Settings2 } from "lucide-vue-next"
import { app } from "@/lib/store"
import { t } from "@/lib/i18n"
import { moduleRoute, moduleLabel, GROUP_ORDER } from "@/lib/modules"
import ModuleIcon from "@/components/ModuleIcon.vue"
import EmptyState from "@/components/EmptyState.vue"

const q = ref("")
const groups = computed(() => {
	const needle = q.value.trim().toLowerCase()
	const by = {}
	for (const m of app.modules) {
		if (needle && !moduleLabel(m).toLowerCase().includes(needle)) continue
		;(by[m.group] ||= []).push(m)
	}
	return GROUP_ORDER.filter((g) => by[g]).map((g) => ({ name: g, items: by[g] }))
})
</script>

<template>
	<div class="px-4 pb-32 safe-top">
		<header class="flex items-center justify-between pb-3 pt-5">
			<h1 class="text-2xl font-bold">{{ t("tab.services") }}</h1>
			<router-link v-if="app.isAdmin" to="/admin" class="btn btn-soft h-10 px-3 text-sm"><Settings2 :size="17" /> {{ t("admin.title_short") }}</router-link>
		</header>

		<div class="relative mb-5">
			<Search :size="19" class="pointer-events-none absolute start-3.5 top-1/2 -translate-y-1/2 text-muted" />
			<input v-model="q" class="input ps-11" :placeholder="t('search')" />
		</div>

		<EmptyState v-if="!groups.length" icon="search" :title="t('nothing_found')" />

		<section v-for="g in groups" :key="g.name" class="mb-6">
			<h2 class="mb-2.5 px-1 text-[13px] font-bold uppercase tracking-wide text-muted">{{ t(`group.${g.name}`) }}</h2>
			<div class="grid grid-cols-2 gap-3">
				<router-link
					v-for="m in g.items"
					:key="m.id"
					:to="moduleRoute(m)"
					class="card flex flex-col gap-3 p-4 transition active:scale-[0.97]"
				>
					<div class="flex items-start justify-between">
						<ModuleIcon :name="m.icon" :color="m.color" :size="46" />
						<ChevronRight :size="18" class="mt-1 text-muted rtl:rotate-180" />
					</div>
					<p class="line-clamp-2 text-[15px] font-bold leading-snug">{{ moduleLabel(m) }}</p>
				</router-link>
			</div>
		</section>
	</div>
</template>
