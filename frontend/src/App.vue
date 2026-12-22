<script setup>
import { computed, ref } from "vue"
import { useRoute, useRouter } from "vue-router"
import { WifiOff } from "lucide-vue-next"
import { app, loadSession } from "@/lib/store"
import { net } from "@/lib/api"
import { t } from "@/lib/i18n"
import TabBar from "@/components/TabBar.vue"
import Toasts from "@/components/Toasts.vue"

const route = useRoute()
const router = useRouter()
const retrying = ref(false)
async function retry() {
	retrying.value = true
	try {
		await loadSession()
		app.offlineBoot = false
		await router.replace(String(route.query.redirect || "/"))
	} catch (e) { /* still offline */ } finally { retrying.value = false }
}
const showTabs = computed(() => app.loggedIn && route.meta.tabs)
</script>

<template>
	<div class="flex min-h-dvh justify-center bg-bg">
		<div class="relative min-h-dvh w-full max-w-[520px] bg-bg sm:border-x sm:border-line">
			<div v-if="!net.online" class="sticky top-0 z-50 flex items-center justify-center gap-2 bg-warn px-3 py-1.5 text-xs font-semibold text-white safe-top">
				<WifiOff :size="14" /> {{ t("offline") }}
			</div>
			<div v-if="app.offlineBoot" class="grid min-h-dvh place-items-center px-8 text-center">
				<div>
					<span class="tile-brand mx-auto grid h-16 w-16 place-items-center rounded-2xl"><WifiOff :size="30" /></span>
					<h1 class="mt-5 text-xl font-bold">{{ t("offline.title") }}</h1>
					<p class="mt-1.5 text-muted">{{ t("offline.hint") }}</p>
					<button class="btn btn-primary btn-lg mt-6 min-w-[180px]" :disabled="retrying" @click="retry">{{ t("retry") }}</button>
				</div>
			</div>
			<router-view v-else v-slot="{ Component, route: r }">
				<Transition name="page" mode="out-in">
					<component :is="Component" :key="r.path" />
				</Transition>
			</router-view>
			<TabBar v-if="showTabs && !app.offlineBoot" />
		</div>
		<Toasts />
	</div>
</template>
