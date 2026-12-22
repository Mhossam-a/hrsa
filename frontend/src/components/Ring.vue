<script setup>
import { computed } from "vue"

const props = defineProps({
	value: { type: Number, default: 0 }, // 0..1
	size: { type: Number, default: 56 },
	stroke: { type: Number, default: 6 },
	color: { type: String, default: "rgb(var(--brand-500))" },
})
const r = computed(() => (props.size - props.stroke) / 2)
const c = computed(() => 2 * Math.PI * r.value)
const offset = computed(() => c.value * (1 - Math.min(1, Math.max(0, props.value))))
</script>

<template>
	<div class="relative grid place-items-center" :style="{ width: size + 'px', height: size + 'px' }">
		<svg :width="size" :height="size" class="-rotate-90 rtl:rotate-90 rtl:-scale-x-100">
			<circle :cx="size / 2" :cy="size / 2" :r="r" fill="none" style="stroke: rgb(var(--line))" :stroke-width="stroke" />
			<circle
				:cx="size / 2"
				:cy="size / 2"
				:r="r"
				fill="none"
				:stroke-width="stroke"
				stroke-linecap="round"
				:stroke-dasharray="c"
				:stroke-dashoffset="offset"
				:style="{ stroke: color, transition: 'stroke-dashoffset 0.8s cubic-bezier(0.2, 0.8, 0.2, 1)' }"
			/>
		</svg>
		<div class="absolute inset-0 grid place-items-center"><slot /></div>
	</div>
</template>
