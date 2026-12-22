// Settings guide: renders guide/settings_<lang>.md. Route: /app/ksa-settings-guide/<section-id>
frappe.pages["ksa-settings-guide"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Settings Guide"),
		single_column: true,
	});
	const guide = new KSASettingsGuide(page);
	wrapper.ksa_guide = guide;
	guide.load(frappe.boot.lang && frappe.boot.lang.startsWith("ar") ? "ar" : "en");
};

frappe.pages["ksa-settings-guide"].on_page_show = function (wrapper) {
	wrapper.ksa_guide && wrapper.ksa_guide.scroll_to_route();
};

class KSASettingsGuide {
	constructor(page) {
		this.page = page;
		this.$body = $(`<div class="ksa-guide frappe-card" style="padding: var(--padding-xl); max-width: 980px; margin: 0 auto;"></div>`)
			.appendTo(page.main);
		this.lang_button = page.set_secondary_action("", () => this.load(this.lang === "ar" ? "en" : "ar"));
		page.add_inner_button(__("KSA Leave Settings"), () => frappe.set_route("Form", "KSA Leave Settings"));
		page.add_inner_button(__("KSA Ticket Policy"), () => frappe.set_route("List", "KSA Ticket Policy"));
		// in-page links (#section) scroll here; Frappe's router would treat them as routes
		this.$body.on("click", "a[href^='#']", (e) => {
			e.preventDefault();
			e.stopPropagation();
			this.scroll_to(e.currentTarget.getAttribute("href").slice(1));
		});
		this.add_style();
	}

	load(lang) {
		frappe.call({
			method: "ksa_leave_tickets.guide.get_guide",
			args: { lang },
			freeze: true,
			callback: (r) => {
				this.lang = r.message.lang;
				const rtl = this.lang === "ar";
				this.$body.attr("dir", rtl ? "rtl" : "ltr").toggleClass("ksa-guide-rtl", rtl).html(r.message.html);
				this.$body.find("table").wrap(`<div class="table-responsive"></div>`);
				this.lang_button.text(rtl ? "English" : "العربية");
				this.scroll_to_route();
			},
		});
	}

	scroll_to_route() {
		const section = frappe.get_route()[1];
		if (section) setTimeout(() => this.scroll_to(section), 50);
	}

	scroll_to(id) {
		// v15 scrolls the window, v16 a panel inside it; the browser finds the right one
		const el = this.$body.find(`[id="${CSS.escape(id)}"]`)[0];
		if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
	}

	add_style() {
		if (document.getElementById("ksa-guide-style")) return;
		$(`<style id="ksa-guide-style">
			.ksa-guide { line-height: 1.7; text-align: start; }
			.ksa-guide a[id] { scroll-margin-top: 90px; }
			.ksa-guide th, .ksa-guide td { text-align: start; }
			.ksa-guide[dir="ltr"] ul, .ksa-guide[dir="ltr"] ol { padding-left: 1.5em; padding-right: 0; }
			.ksa-guide h1 { font-size: var(--text-2xl); margin-bottom: var(--margin-md); }
			.ksa-guide h2 { font-size: var(--text-xl); margin-top: var(--margin-2xl); padding-bottom: var(--padding-xs);
				border-bottom: 1px solid var(--border-color); }
			.ksa-guide h3 { font-size: var(--text-lg); margin-top: var(--margin-lg); }
			.ksa-guide table { font-size: var(--text-sm); margin-bottom: var(--margin-md); }
			.ksa-guide table th { background: var(--subtle-fg); }
			.ksa-guide pre { direction: ltr; text-align: left; background: var(--subtle-fg); padding: var(--padding-md);
				border-radius: var(--border-radius); font-size: var(--text-sm); }
			.ksa-guide blockquote { border-inline-start: 3px solid var(--yellow-500); padding: var(--padding-sm) var(--padding-md);
				background: var(--yellow-50, #fffbeb); color: var(--text-color); margin: var(--margin-md) 0; }
			.ksa-guide-rtl ul, .ksa-guide-rtl ol { padding-right: 1.5em; padding-left: 0; }
		</style>`).appendTo("head");
	}
}
