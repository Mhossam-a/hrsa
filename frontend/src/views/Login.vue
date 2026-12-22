<script setup>
import { ref, computed } from "vue"
import { useRouter, useRoute } from "vue-router"
import { Eye, EyeOff, LogIn, LoaderCircle, Languages, ShieldCheck } from "lucide-vue-next"
import { login, errorText } from "@/lib/api"
import { app, loadSession } from "@/lib/store"
import { t, lang, setLang, pick } from "@/lib/i18n"

const router = useRouter()
const route = useRoute()
const usr = ref("")
const pwd = ref("")
const show = ref(false)
const busy = ref(false)
const error = ref("")

const title = computed(() => pick(app.branding.title, app.branding.title_ar))

async function submit() {
	if (!usr.value || !pwd.value) return
	busy.value = true
	error.value = ""
	try {
		const res = await login(usr.value.trim(), pwd.value)
		if (res && typeof res.message === "object") throw new Error(t("login.twofa"))
		await loadSession()
		router.replace(route.query.redirect || "/")
	} catch (e) {
		error.value = e.status === 401 ? t("login.invalid") : errorText(e) || t("err.offline")
	} finally { busy.value = false }
}
</script>

<template>
	<div class="relative min-h-dvh overflow-hidden">
		<div class="hero-brand absolute inset-x-0 top-0 h-[42dvh] rounded-b-[28px]">
			<svg class="absolute -start-16 -top-16 opacity-[.12]" width="320" height="320" viewBox="0 0 320 320" fill="none"><circle cx="160" cy="160" r="156" stroke="white" stroke-width="2" /><circle cx="160" cy="160" r="110" stroke="white" stroke-width="2" /><circle cx="160" cy="160" r="64" stroke="white" stroke-width="2" /></svg>
		</div>

		<button class="absolute end-4 top-4 z-10 flex h-10 items-center gap-1.5 rounded-full bg-white/15 px-3.5 text-sm font-semibold text-white backdrop-blur safe-top" @click="setLang(lang === 'ar' ? 'en' : 'ar')">
			<Languages :size="17" /> {{ lang === "ar" ? "English" : "العربية" }}
		</button>

		<div class="relative z-10 flex min-h-dvh flex-col px-5 pb-8 pt-[11dvh]">
			<div class="text-center text-white">
				<img v-if="app.branding.logo" :src="app.branding.logo" class="mx-auto mb-4 h-20 w-20 rounded-3xl bg-white object-contain p-2 shadow-float" alt="" />
				<span v-else class="mx-auto mb-4 grid h-20 w-20 place-items-center rounded-3xl bg-white/15 backdrop-blur"><ShieldCheck :size="38" /></span>
				<h1 class="text-[28px] font-bold leading-tight">{{ title }}</h1>
				<p class="mt-1 text-white/75">{{ t("login.sub") }}</p>
			</div>

			<form class="card mx-auto mt-9 w-full max-w-[420px] space-y-4 p-5 shadow-float" @submit.prevent="submit">
				<div>
					<label class="label">{{ t("login.user") }}</label>
					<input v-model="usr" class="input" autocomplete="username" autocapitalize="none" inputmode="email" :placeholder="t('login.user_ph')" />
				</div>
				<div>
					<label class="label">{{ t("login.password") }}</label>
					<div class="relative">
						<input v-model="pwd" :type="show ? 'text' : 'password'" class="input pe-12" autocomplete="current-password" />
						<button type="button" class="absolute end-1.5 top-1/2 grid h-9 w-9 -translate-y-1/2 place-items-center text-muted" @click="show = !show"><component :is="show ? EyeOff : Eye" :size="19" /></button>
					</div>
				</div>
				<p v-if="error" class="rounded-xl bg-bad/10 px-3 py-2.5 text-sm font-medium text-bad">{{ error }}</p>
				<button class="btn btn-primary btn-lg w-full" :disabled="busy || !usr || !pwd">
					<LoaderCircle v-if="busy" :size="20" class="animate-spin" /><LogIn v-else :size="19" class="rtl:-scale-x-100" /> {{ t("login.submit") }}
				</button>
			</form>

			<p class="mt-auto pt-8 text-center text-xs text-muted">{{ t("login.note") }}</p>
		</div>
	</div>
</template>
