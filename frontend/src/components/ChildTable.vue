<script setup>
import { ref, computed } from "vue"
import { Plus, Trash2, ChevronRight } from "lucide-vue-next"
import { t } from "@/lib/i18n"
import { displayValue, fieldState } from "@/lib/doctype"
import Sheet from "./Sheet.vue"
import DynamicField from "./DynamicField.vue"

const props = defineProps({ field: Object, rows: Array, readOnly: Boolean, parentDoc: Object })
const emit = defineEmits(["update:rows"])

const cols = computed(() => {
	const all = props.field.child_fields || []
	const listed = all.filter((c) => c.in_list_view)
	return (listed.length ? listed : all).slice(0, 3)
})
const editIndex = ref(-1)
const draft = ref({})
const open = computed({ get: () => editIndex.value >= 0, set: (v) => { if (!v) editIndex.value = -1 } })

function edit(i) {
	draft.value = JSON.parse(JSON.stringify(props.rows[i]))
	editIndex.value = i
}
function add() {
	const base = {}
	for (const c of props.field.child_fields || []) if (c.default && !["Today", "Now"].includes(c.default)) base[c.fieldname] = c.default
	emit("update:rows", [...props.rows, base])
	edit(props.rows.length)
}
function done() {
	const next = [...props.rows]
	next[editIndex.value] = draft.value
	emit("update:rows", next)
	editIndex.value = -1
}
function remove() {
	emit("update:rows", props.rows.filter((_, i) => i !== editIndex.value))
	editIndex.value = -1
}
const editable = computed(() => !props.readOnly)
</script>

<template>
	<div class="space-y-2">
		<button
			v-for="(r, i) in rows"
			:key="i"
			type="button"
			class="flex w-full items-center gap-3 rounded-2xl border border-line bg-surface-2/60 p-3.5 text-start active:scale-[0.99]"
			@click="edit(i)"
		>
			<span class="grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-brand-500/10 text-xs font-bold text-brand-700 dark:text-brand-200">{{ i + 1 }}</span>
			<div class="min-w-0 flex-1 space-y-0.5">
				<p v-for="c in cols" :key="c.fieldname" class="truncate text-sm"><span class="text-muted">{{ c.label }}:</span> <span class="font-semibold">{{ displayValue(c, r[c.fieldname], { doc: { ...(parentDoc || {}), ...r } }) || "—" }}</span></p>
			</div>
			<ChevronRight :size="17" class="text-muted rtl:rotate-180" />
		</button>
		<p v-if="!rows.length" class="rounded-2xl border border-dashed border-line py-5 text-center text-sm text-muted">{{ t("table.empty") }}</p>
		<button v-if="editable" type="button" class="btn btn-soft w-full" @click="add"><Plus :size="18" /> {{ t("table.add") }}</button>

		<Sheet v-model="open" :title="`${field.label} #${editIndex + 1}`">
			<div class="space-y-4">
				<template v-for="c in field.child_fields" :key="c.fieldname">
					<DynamicField
						v-if="fieldState(c, draft).visible"
						v-model="draft[c.fieldname]"
						:field="c"
						:doc="{ ...(parentDoc || {}), ...draft }"
						:read-only="!editable || fieldState(c, draft).readOnly"
						:required="fieldState(c, draft).required"
					/>
				</template>
			</div>
			<template #footer>
				<div class="flex gap-2">
					<button v-if="editable" class="btn btn-ghost text-bad" @click="remove"><Trash2 :size="18" /></button>
					<button class="btn btn-primary flex-1" @click="editable ? done() : (open = false)">{{ editable ? t("done") : t("close") }}</button>
				</div>
			</template>
		</Sheet>
	</div>
</template>
