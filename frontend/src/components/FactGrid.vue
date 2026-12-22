<script setup>
import { computed } from "vue"

const props = defineProps({ facts: { type: Array, default: () => [] } })

// wide tiles take a whole row; a lone tile in the last row stretches so no empty cell shows
const tiles = computed(() => {
	let col = 0
	const out = props.facts.map((f) => {
		const span2 = f.wide
		if (span2) col = 0
		else col = (col + 1) % 2
		return { ...f, span2 }
	})
	const last = out[out.length - 1]
	if (last && !last.span2 && out.filter((x) => !x.span2).length % 2 === 1) last.span2 = true
	return out
})
</script>

<template>
	<dl v-if="tiles.length" class="grid grid-cols-2 gap-px border-t border-line bg-line">
		<div v-for="f in tiles" :key="f.key" class="min-w-0 bg-surface px-4 py-3" :class="f.span2 ? 'col-span-2' : ''">
			<dt class="text-[11.5px] font-medium text-muted">{{ f.label }}</dt>
			<dd class="tabular mt-0.5 break-words text-[15.5px] font-bold leading-snug">{{ f.value }}</dd>
		</div>
	</dl>
</template>
