<script setup>
import { computed } from "vue"
import { initials } from "@/lib/format"

const props = defineProps({ name: String, src: String, size: { type: Number, default: 44 }, onDark: Boolean })
const style = computed(() => ({ width: props.size + "px", height: props.size + "px", fontSize: props.size * 0.38 + "px" }))
</script>

<template>
	<img v-if="src" :src="src" :style="style" class="shrink-0 rounded-full object-cover ring-2 ring-white/60" alt="" />
	<span
		v-else
		:style="style"
		class="grid shrink-0 place-items-center rounded-full font-bold"
		:class="onDark ? 'bg-white/20 text-white' : 'bg-brand-500/15 text-brand-700 dark:text-brand-200'"
	>
		{{ initials(name) }}
	</span>
</template>
