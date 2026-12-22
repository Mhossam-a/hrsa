<script setup>
import { ref, watch } from "vue"
import { Search, Check, LoaderCircle, X } from "lucide-vue-next"
import { get } from "@/lib/api"
import { t } from "@/lib/i18n"
import Sheet from "./Sheet.vue"

const props = defineProps({ modelValue: Boolean, doctype: String, filters: [Object, Array, String], selected: String, label: String, clearable: Boolean, referenceDoctype: String })
const emit = defineEmits(["update:modelValue", "pick"])

const q = ref("")
const rows = ref([])
const loading = ref(false)
let timer, seq = 0

async function search() {
	const mine = ++seq
	loading.value = true
	try {
		const res = await get("engine.link_search", {
			doctype: props.doctype,
			txt: q.value,
			filters: props.filters || undefined,
			reference_doctype: props.referenceDoctype || undefined,
		})
		if (mine === seq) rows.value = res
	} catch (e) { if (mine === seq) rows.value = [] } finally { if (mine === seq) loading.value = false }
}
watch(q, () => { clearTimeout(timer); timer = setTimeout(search, 250) })
watch(() => props.modelValue, (open) => { if (open) { q.value = ""; rows.value = []; search() } })
const pick = (r) => { emit("pick", r); emit("update:modelValue", false) }
</script>

<template>
	<Sheet :model-value="modelValue" :title="label" @update:model-value="emit('update:modelValue', $event)">
		<div class="relative mb-3">
			<Search :size="18" class="pointer-events-none absolute start-3.5 top-1/2 -translate-y-1/2 text-muted" />
			<input v-model="q" class="input ps-10" :placeholder="t('search')" autofocus />
			<LoaderCircle v-if="loading" :size="18" class="absolute end-3.5 top-1/2 -translate-y-1/2 animate-spin text-muted" />
		</div>
		<button v-if="clearable && selected" class="mb-2 flex w-full items-center gap-2 rounded-xl px-3 py-2.5 text-start text-bad active:bg-surface-2" @click="pick({ value: '', description: '' })">
			<X :size="17" /> {{ t("clear") }}
		</button>
		<div class="max-h-[50dvh] overflow-y-auto">
			<button v-for="r in rows" :key="r.value" class="flex w-full items-center gap-3 rounded-xl px-3 py-3 text-start active:bg-surface-2" @click="pick(r)">
				<div class="min-w-0 flex-1">
					<p class="truncate font-semibold">{{ r.value }}</p>
					<p v-if="r.description" class="truncate text-[13px] text-muted">{{ r.description }}</p>
				</div>
				<Check v-if="r.value === selected" :size="19" class="text-brand-600" />
			</button>
			<p v-if="!loading && !rows.length" class="py-8 text-center text-sm text-muted">{{ t("nothing_found") }}</p>
		</div>
	</Sheet>
</template>
