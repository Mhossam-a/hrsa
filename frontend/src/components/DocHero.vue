<script setup>
import { computed } from "vue"
import { tone as toneOf } from "@/lib/status"
import { toneWash } from "@/lib/detail"
import { relative } from "@/lib/format"
import ModuleIcon from "./ModuleIcon.vue"
import StatusChip from "./StatusChip.vue"
import Avatar from "./Avatar.vue"
import FactGrid from "./FactGrid.vue"

const props = defineProps({
	title: String,
	kicker: String, // document name
	person: Object, // { name, job, isTitle }
	status: Object, // { value, label, style }
	icon: String,
	color: String,
	facts: { type: Array, default: () => [] },
	modified: String,
})

const tone = computed(() => (props.status?.value ? toneOf(props.status.value, props.status.style) : "brand"))
// the title already is the employee: show the job line under it, otherwise show who it belongs to
const subline = computed(() => (props.person ? (props.person.isTitle ? props.person.job : props.person.name) : ""))
</script>

<template>
	<section class="card overflow-hidden">
		<div class="px-4 pb-4 pt-4" :style="{ background: toneWash(tone) }">
			<div class="flex items-start gap-3.5">
				<Avatar v-if="person?.isTitle" :name="person.name" :size="48" />
				<ModuleIcon v-else :name="icon || 'file-text'" :color="color" :size="48" />
				<div class="min-w-0 flex-1">
					<h2 class="break-words text-[19px] font-bold leading-snug">{{ person?.isTitle ? person.name : title }}</h2>
					<p v-if="subline" class="mt-0.5 truncate text-[13px] text-muted">{{ subline }}</p>
				</div>
				<StatusChip v-if="status?.value" :value="status.value" :label="status.label" :style="status.style" class="shrink-0" />
			</div>
			<p class="mt-3 flex items-center justify-between gap-2 text-[12px] text-muted">
				<span class="tabular truncate">{{ kicker }}</span>
				<span v-if="modified" class="shrink-0">{{ relative(modified) }}</span>
			</p>
		</div>
		<FactGrid :facts="facts" />
	</section>
</template>
