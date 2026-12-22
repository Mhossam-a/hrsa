import { createRouter, createWebHistory } from "vue-router"
import { app } from "@/lib/store"
import Home from "@/views/Home.vue"
import Services from "@/views/Services.vue"
import Login from "@/views/Login.vue"

const lazy = (name) => () => import(`./views/${name}.vue`)

const routes = [
	{ path: "/", component: Home, meta: { tabs: true } },
	{ path: "/services", component: Services, meta: { tabs: true } },
	{ path: "/attendance", component: lazy("Attendance"), meta: { tabs: true } },
	{ path: "/inbox", component: lazy("Inbox"), meta: { tabs: true } },
	{ path: "/profile", component: lazy("Profile"), meta: { tabs: true } },
	{ path: "/leave", component: lazy("Leave") },
	{ path: "/leave/new", component: lazy("LeaveApply") },
	{ path: "/payslips", component: lazy("Payslips") },
	{ path: "/payslips/:name(.*)", component: lazy("PayslipDetail") },
	{ path: "/custody", component: lazy("Custody") },
	{ path: "/holidays", component: lazy("Holidays") },
	{ path: "/m/:doctype", name: "doc-list", component: lazy("DocList") },
	{ path: "/m/:doctype/new", name: "doc-new", component: lazy("DocForm") },
	{ path: "/m/:doctype/:name(.*)", name: "doc", component: lazy("DocForm") },
	{ path: "/admin", component: lazy("Admin") },
	{ path: "/login", component: Login, meta: { public: true } },
	{ path: "/:pathMatch(.*)*", redirect: "/" },
]

const router = createRouter({
	history: createWebHistory("/ess/"),
	routes,
	scrollBehavior: (to, from, saved) => saved || { top: 0 },
})

// when a new service worker took over, load the fresh build on the next navigation (no work is lost mid-form)
export const updateState = { ready: false }
router.beforeEach((to, from) => {
	if (updateState.ready && from.name !== undefined) {
		window.location.assign(router.resolve(to).href)
		return false
	}
	if (!app.loggedIn && !to.meta.public) return { path: "/login", query: to.fullPath !== "/" ? { redirect: to.fullPath } : {} }
	if (app.loggedIn && to.path === "/login") return "/"
	if (to.path === "/admin" && !app.isAdmin) return "/"
})

// a new build removes the old lazy chunks: reload once instead of leaving a blank screen
router.onError((err, to) => {
	if (!/dynamically imported module|Importing a module script|Failed to fetch dynamically|error loading dynamically/i.test(String(err?.message))) return
	try {
		if (sessionStorage.getItem("ess.reloaded") === to.fullPath) return
		sessionStorage.setItem("ess.reloaded", to.fullPath)
	} catch (e) { /* private mode */ }
	window.location.assign(router.resolve(to).href)
})

export default router
