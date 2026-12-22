<script setup>
import { computed } from "vue"
import { tone, TONE_CLASS, statusLabel } from "@/lib/status"
import { t } from "@/lib/i18n"

const props = defineProps({ value: String, label: String, style: String, color: String })
const klass = computed(() => TONE_CLASS[tone(props.value, props.style, props.color)])
// the app's own wording for well-known statuses wins; custom workflow states keep the site's label
const text = computed(() => (t(`st.${props.value}`) !== `st.${props.value}` ? statusLabel(props.value) : props.label || props.value))
</script>

<template>
	<span v-if="value" class="chip" :class="klass">
		<span class="h-1.5 w-1.5 rounded-full bg-current" />
		{{ text }}
	</span>
</template>
