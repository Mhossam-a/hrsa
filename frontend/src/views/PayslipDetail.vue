<script setup>
import { ref, computed, onMounted } from "vue"
import { useRoute } from "vue-router"
import { FileDown, Eye, EyeOff, TrendingUp, TrendingDown } from "lucide-vue-next"
import { get } from "@/lib/api"
import { app } from "@/lib/store"
import { t, lang } from "@/lib/i18n"
import { fmtMonth, fmtDate, fmtMoney, fmtNumber, range } from "@/lib/format"
import PageHeader from "@/components/PageHeader.vue"

const route = useRoute()
const slip = ref(null)
const hidden = ref(true)
const failed = ref(false)
onMounted(async () => {
	try {
		const [s, list] = await Promise.all([
			get("payroll.slip", { name: route.params.name }),
			get("payroll.slips").catch(() => null),
		])
		slip.value = s
		hidden.value = list ? list.mask : true
	} catch (e) { failed.value = true }
})
const cur = computed(() => slip.value?.currency || app.currency)
const money = (v) => (hidden.value ? "••••••" : fmtMoney(v, cur.value))
const pdf = computed(
	() =>
		`/api/method/frappe.utils.print_format.download_pdf?doctype=Salary%20Slip&name=${encodeURIComponent(route.params.name)}&no_letterhead=0&_lang=${lang.value}`,
)
</script>

<template>
	<div class="pb-32">
		<PageHeader :title="slip ? fmtMonth(slip.end_date) : t('mod.payslips')" :subtitle="slip?.name" back="/payslips">
			<template #actions>
				<button class="grid h-10 w-10 place-items-center rounded-full active:bg-surface-2" @click="hidden = !hidden"><component :is="hidden ? Eye : EyeOff" :size="20" /></button>
			</template>
		</PageHeader>

		<div v-if="failed" class="px-4"><p class="card p-6 text-center text-muted">{{ t("err.load") }}</p></div>
		<div v-else-if="!slip" class="space-y-3 px-4"><div class="skeleton h-40 rounded-3xl" /><div class="skeleton h-48 rounded-2xl" /></div>

		<div v-else class="space-y-4 px-4">
			<section class="rounded-[22px] p-6 text-center hero-brand shadow-float">
				<p class="text-sm text-white/75">{{ t("pay.net") }}</p>
				<p class="tabular mt-2 text-[34px] font-bold leading-none" @click="hidden = !hidden">{{ money(slip.net_pay) }}</p>
				<p class="mt-3 text-sm text-white/70">{{ range(fmtDate(slip.start_date), fmtDate(slip.end_date)) }}</p>
			</section>

			<section v-if="slip.earnings.length" class="card overflow-hidden">
				<div class="flex items-center justify-between bg-ok/[.07] px-4 py-3">
					<span class="flex items-center gap-2 font-bold text-ok"><TrendingUp :size="18" /> {{ t("pay.earnings") }}</span>
					<span class="tabular font-bold text-ok">{{ money(slip.gross_pay) }}</span>
				</div>
				<div class="divide-line">
					<div v-for="r in slip.earnings" :key="r.component" class="flex items-center justify-between px-4 py-3">
						<span>{{ r.component }}<small v-if="r.outside" class="block text-muted">{{ t("pay.outside") }}</small></span><span class="tabular" :class="r.outside ? 'text-muted' : 'font-semibold'">{{ money(r.amount) }}</span>
					</div>
				</div>
			</section>

			<section v-if="slip.deductions.length" class="card overflow-hidden">
				<div class="flex items-center justify-between bg-bad/[.07] px-4 py-3">
					<span class="flex items-center gap-2 font-bold text-bad"><TrendingDown :size="18" /> {{ t("pay.deductions") }}</span>
					<span class="tabular font-bold text-bad">{{ money(slip.total_deduction) }}</span>
				</div>
				<div class="divide-line">
					<div v-for="r in slip.deductions" :key="r.component" class="flex items-center justify-between px-4 py-3">
						<span>{{ r.component }}<small v-if="r.outside" class="block text-muted">{{ t("pay.outside") }}</small></span><span class="tabular" :class="r.outside ? 'text-muted' : 'font-semibold'">{{ money(r.amount) }}</span>
					</div>
				</div>
			</section>

			<section class="card divide-line">
				<div v-if="slip.payment_days != null" class="flex justify-between px-4 py-3"><span class="text-muted">{{ t("pay.payment_days") }}</span><span class="tabular font-semibold">{{ fmtNumber(slip.payment_days, 1) }} / {{ fmtNumber(slip.total_working_days, 1) }}</span></div>
				<div v-if="slip.leave_without_pay" class="flex justify-between px-4 py-3"><span class="text-muted">{{ t("pay.lwp") }}</span><span class="tabular font-semibold">{{ fmtNumber(slip.leave_without_pay, 1) }}</span></div>
				<div v-if="slip.salary_structure" class="flex justify-between px-4 py-3"><span class="text-muted">{{ t("pay.structure") }}</span><span class="font-semibold">{{ slip.salary_structure }}</span></div>
				<div class="flex justify-between px-4 py-3"><span class="text-muted">{{ t("pay.posting") }}</span><span class="font-semibold">{{ fmtDate(slip.posting_date) }}</span></div>
			</section>

			<a :href="pdf" target="_blank" rel="noopener" class="btn btn-primary btn-lg w-full"><FileDown :size="20" /> {{ t("pay.download") }}</a>
		</div>
	</div>
</template>
