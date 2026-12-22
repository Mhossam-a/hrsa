<script setup>
defineProps({ modelValue: [String, Number], options: Array }) // [{value, label, badge}]
defineEmits(["update:modelValue"])
</script>

<template>
	<div class="flex rounded-2xl bg-surface-2 p-1">
		<button
			v-for="o in options"
			:key="o.value"
			class="relative flex h-10 flex-1 items-center justify-center gap-1.5 rounded-xl text-sm font-semibold transition"
			:class="modelValue === o.value ? 'bg-surface text-ink shadow-card' : 'text-muted'"
			@click="$emit('update:modelValue', o.value)"
		>
			{{ o.label }}
			<span v-if="o.badge" class="grid h-5 min-w-5 place-items-center rounded-full bg-bad px-1 text-[11px] font-bold text-white">{{ o.badge }}</span>
		</button>
	</div>
</template>
