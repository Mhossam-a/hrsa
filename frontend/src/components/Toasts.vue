<script setup>
import { CircleCheck, CircleAlert, Info } from "lucide-vue-next"
import { toasts } from "@/lib/toast"
const icons = { ok: CircleCheck, bad: CircleAlert, info: Info }
const tone = { ok: "text-ok", bad: "text-bad", info: "text-info" }
</script>

<template>
	<Teleport to="body">
		<div class="pointer-events-none fixed inset-x-0 top-0 z-[60] flex flex-col items-center gap-2 p-3 safe-top">
			<TransitionGroup name="fade">
				<div
					v-for="t in toasts"
					:key="t.id"
					class="pointer-events-auto flex w-full max-w-[420px] items-start gap-3 rounded-2xl border border-line bg-surface px-4 py-3 shadow-float"
				>
					<component :is="icons[t.type] || Info" :size="20" class="mt-0.5 shrink-0" :class="tone[t.type]" />
					<p class="whitespace-pre-line text-sm font-medium">{{ t.text }}</p>
				</div>
			</TransitionGroup>
		</div>
	</Teleport>
</template>
