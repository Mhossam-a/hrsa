<script setup>
import { computed } from "vue"
import { FilePlus2, Clock3 } from "lucide-vue-next"
import { t } from "@/lib/i18n"
import { tone as toneOf, statusLabel } from "@/lib/status"
import { toneColor, toneTint } from "@/lib/detail"
import { fmtDateTime } from "@/lib/format"

// events: [{ kind: created|status, state, label, by, at }] oldest first; pending: { label, by } for the step still to come
const props = defineProps({ events: { type: Array, default: () => [] }, pending: Object, styles: { type: Object, default: () => ({}) } })

const steps = computed(() =>
	props.events.map((e) => {
		if (e.kind === "created") return { key: `c${e.at}`, title: t("tl.created"), by: e.by, at: e.at, tone: "brand", icon: FilePlus2 }
		return { key: `${e.state}${e.at}`, title: t(`st.${e.state}`) !== `st.${e.state}` ? statusLabel(e.state) : e.label || e.state, by: e.by, at: e.at, tone: toneOf(e.state, props.styles[e.state]) }
	}),
)
</script>

<template>
	<ol class="relative space-y-4">
		<li v-for="(s, i) in steps" :key="s.key" class="relative flex gap-3.5">
			<span
				v-if="i < steps.length - 1 || pending"
				class="absolute start-[13px] top-7 -bottom-4 w-px bg-line"
			/>
			<span class="relative z-10 mt-0.5 grid h-[27px] w-[27px] shrink-0 place-items-center rounded-full" :style="{ background: toneTint(s.tone), color: toneColor(s.tone) }">
				<component :is="s.icon" v-if="s.icon" :size="14" :stroke-width="2.4" />
				<span v-else class="h-2.5 w-2.5 rounded-full bg-current" />
			</span>
			<div class="min-w-0 flex-1">
				<p class="text-[14.5px] font-semibold leading-snug">{{ s.title }}</p>
				<p class="mt-0.5 flex flex-wrap gap-x-2.5 text-[12.5px] text-muted">
					<span v-if="s.by">{{ s.by }}</span><span class="tabular">{{ fmtDateTime(s.at) }}</span>
				</p>
			</div>
		</li>
		<li v-if="pending" class="relative flex gap-3.5">
			<span class="relative z-10 mt-0.5 grid h-[27px] w-[27px] shrink-0 place-items-center rounded-full border-2 border-dashed border-warn/60 text-warn"><Clock3 :size="13" :stroke-width="2.4" /></span>
			<div class="min-w-0 flex-1">
				<p class="text-[14.5px] font-semibold leading-snug text-warn">{{ pending.label }}</p>
				<p v-if="pending.by" class="mt-0.5 text-[12.5px] text-muted">{{ pending.by }}</p>
			</div>
		</li>
	</ol>
</template>
