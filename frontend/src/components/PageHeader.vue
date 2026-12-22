<script setup>
import { useRouter } from "vue-router"
import { ArrowLeft } from "lucide-vue-next"
import { t } from "@/lib/i18n"

const props = defineProps({ title: String, subtitle: String, back: { type: [Boolean, String], default: true } })
const router = useRouter()
function goBack() {
	if (typeof props.back === "string") return router.push(props.back)
	window.history.length > 1 ? router.back() : router.push("/")
}
</script>

<template>
	<header class="sticky top-0 z-30 bg-bg/85 backdrop-blur-xl safe-top">
		<div class="flex h-14 items-center gap-2 px-3">
			<button
				v-if="back"
				class="grid h-10 w-10 shrink-0 place-items-center rounded-full text-ink active:bg-surface-2"
				:aria-label="t('back')"
				@click="goBack"
			>
				<ArrowLeft :size="22" class="rtl:rotate-180" />
			</button>
			<div class="min-w-0 flex-1 ps-1">
				<h1 class="truncate text-[19px] font-bold leading-tight">{{ title }}</h1>
				<p v-if="subtitle" class="truncate text-xs text-muted">{{ subtitle }}</p>
			</div>
			<slot name="actions" />
		</div>
	</header>
</template>
