<script setup>
import { icon as iconFor } from "@/lib/icons"
defineProps({ icon: { type: String, default: "file-text" }, title: String, text: String })
</script>

<template>
	<div class="flex flex-col items-center px-8 py-14 text-center">
		<span class="mb-4 grid h-16 w-16 place-items-center rounded-3xl bg-brand-500/10 text-brand-600">
			<component :is="iconFor(icon)" :size="28" />
		</span>
		<p class="text-base font-bold">{{ title }}</p>
		<p v-if="text" class="mt-1 max-w-[260px] text-sm text-muted">{{ text }}</p>
		<div class="mt-4"><slot /></div>
	</div>
</template>
