<script setup>
import { computed } from "vue"
import { useRoute } from "vue-router"
import { House, CalendarCheck, LayoutGrid, Inbox, User } from "lucide-vue-next"
import { app, hasBuiltin } from "@/lib/store"
import { t } from "@/lib/i18n"

const route = useRoute()
const tabs = computed(() =>
	[
		{ to: "/", label: t("tab.home"), icon: House, exact: true },
		hasBuiltin("attendance") && { to: "/attendance", label: t("tab.attendance"), icon: CalendarCheck },
		{ to: "/services", label: t("tab.services"), icon: LayoutGrid },
		{ to: "/inbox", label: t("tab.inbox"), icon: Inbox, badge: app.approvals + app.unread },
		{ to: "/profile", label: t("tab.me"), icon: User },
	].filter(Boolean),
)
const active = (tab) => (tab.exact ? route.path === tab.to : route.path.startsWith(tab.to))
</script>

<template>
	<!-- docked bar: the standard, calm pattern for a work app (the active tab gets a brand indicator on top) -->
	<nav class="fixed inset-x-0 bottom-0 z-40 mx-auto max-w-[520px] border-t border-line bg-surface/95 backdrop-blur-xl safe-bottom" aria-label="Main">
		<div class="flex items-stretch justify-around">
			<router-link
				v-for="tab in tabs"
				:key="tab.to"
				:to="tab.to"
				class="relative flex h-[58px] min-w-[58px] flex-1 flex-col items-center justify-center gap-1 transition"
				:class="active(tab) ? 'text-brand-700 dark:text-brand-300' : 'text-muted'"
				:aria-current="active(tab) ? 'page' : undefined"
			>
				<span v-if="active(tab)" class="absolute inset-x-5 top-0 h-[3px] rounded-b-full bg-brand-600" />
				<span class="relative">
					<component :is="tab.icon" :size="22" :stroke-width="active(tab) ? 2.4 : 1.9" />
					<span
						v-if="tab.badge"
						class="absolute -end-2.5 -top-1.5 grid h-4 min-w-4 place-items-center rounded-full bg-bad px-1 text-[10px] font-bold text-white"
						>{{ tab.badge > 9 ? "9+" : tab.badge }}</span
					>
				</span>
				<span class="text-[11px] font-semibold leading-none">{{ tab.label }}</span>
			</router-link>
		</div>
	</nav>
</template>
