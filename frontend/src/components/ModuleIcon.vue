<script setup>
import { computed } from "vue"
import { icon } from "@/lib/icons"
import { app } from "@/lib/store"

// ``force`` keeps the given color even in the calm "Unified" tile style (leave types, color pickers ...)
const props = defineProps({ name: String, color: String, size: { type: Number, default: 44 }, force: Boolean })
const comp = computed(() => icon(props.name))
const unified = computed(() => !props.force && (app.branding.tile_style || "Unified") !== "Colorful")
const tile = computed(() => {
	const base = { width: props.size + "px", height: props.size + "px", borderRadius: props.size * 0.3 + "px" }
	if (unified.value || !props.color) return base
	return { ...base, background: `${props.color}22`, color: props.color }
})
</script>

<template>
	<span :style="tile" class="grid shrink-0 place-items-center" :class="unified || !color ? 'tile-brand' : ''">
		<component :is="comp" :size="size * 0.5" :stroke-width="2" />
	</span>
</template>
