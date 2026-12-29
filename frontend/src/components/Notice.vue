<script setup>
import { computed } from "vue"
import { TriangleAlert, Info } from "lucide-vue-next"

/** What the server says about a request, besides its own fields: {color, title, lines}. */
const props = defineProps({ notice: Object })
const TONE = { red: "bg-bad/10 text-bad", orange: "bg-warn/10 text-warn", blue: "bg-info/10 text-info" }
const tone = computed(() => TONE[props.notice.color] || TONE.blue)
</script>

<template>
	<div class="flex items-start gap-2.5 rounded-xl px-3 py-2.5 text-sm leading-relaxed" :class="tone">
		<component :is="notice.color === 'blue' ? Info : TriangleAlert" :size="17" class="mt-[3px] shrink-0" />
		<div class="min-w-0 break-words">
			<p v-if="notice.title" class="font-bold">{{ notice.title }}</p>
			<p v-for="line in notice.lines" :key="line">{{ line }}</p>
		</div>
	</div>
</template>
