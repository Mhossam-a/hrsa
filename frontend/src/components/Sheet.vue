<script setup>
import { watch, onBeforeUnmount } from "vue"
import { X } from "lucide-vue-next"
import { t } from "@/lib/i18n"

const props = defineProps({ modelValue: Boolean, title: String })
const emit = defineEmits(["update:modelValue"])
const close = () => emit("update:modelValue", false)

watch(
	() => props.modelValue,
	(open) => { document.body.style.overflow = open ? "hidden" : "" },
)
onBeforeUnmount(() => { document.body.style.overflow = "" })
</script>

<template>
	<Teleport to="body">
		<Transition name="sheet">
			<div v-if="modelValue" class="fixed inset-0 z-50 flex items-end justify-center" @keydown.esc="close">
				<div class="absolute inset-0 bg-black/50 backdrop-blur-[2px]" @click="close" />
				<div
					class="sheet-panel relative flex max-h-[90dvh] w-full max-w-[520px] flex-col rounded-t-[24px] bg-surface shadow-float safe-bottom"
					role="dialog"
					aria-modal="true"
				>
					<div class="flex justify-center pb-1 pt-2.5"><span class="h-1.5 w-10 rounded-full bg-line" /></div>
					<div v-if="title" class="flex items-center justify-between gap-3 px-5 pb-3 pt-1">
						<h3 class="text-lg font-bold">{{ title }}</h3>
						<button class="grid h-9 w-9 place-items-center rounded-full bg-surface-2 text-muted" :aria-label="t('close')" @click="close">
							<X :size="18" />
						</button>
					</div>
					<div class="overflow-y-auto px-5 pb-5"><slot /></div>
					<div v-if="$slots.footer" class="border-t border-line px-5 pb-5 pt-3"><slot name="footer" /></div>
				</div>
			</div>
		</Transition>
	</Teleport>
</template>
