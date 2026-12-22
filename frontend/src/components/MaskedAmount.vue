<script setup>
import { ref } from "vue"
import { Eye, EyeOff } from "lucide-vue-next"
import { fmtMoney } from "@/lib/format"

const props = defineProps({ value: [Number, String], currency: String, masked: { type: Boolean, default: true }, bare: Boolean })
const hidden = ref(props.masked)
</script>

<template>
	<span class="inline-flex items-center gap-1.5 tabular" @click.stop="hidden = !hidden">
		<span>{{ hidden ? "••••••" : fmtMoney(value, currency) }}</span>
		<component v-if="!bare" :is="hidden ? Eye : EyeOff" :size="15" class="text-muted" />
	</span>
</template>
