"""Serves the PWA under ``/ess`` through Frappe's ``page_renderer`` hook.

* ``/ess`` and ``/ess/<anything>``  -> the single-page app shell (``index.html``)
* ``/ess/manifest.webmanifest``      -> dynamic web app manifest (title / colors from settings)
* ``/ess/sw.js``                     -> the service worker, served from the ``/ess`` scope

Using a renderer instead of ``www/`` files means the build output is plain static
assets in ``public/mobile`` and no template has to be regenerated after a build.
"""

import json
import os
from html import escape

import frappe
from frappe.website.page_renderers.base_renderer import BaseRenderer
from werkzeug.wrappers import Response

from ksa_leave_tickets import __version__
from ksa_leave_tickets.ksa_mobile_app.utils import branding

BASE = "ess"
ASSETS = "/assets/ksa_leave_tickets/mobile"

# Requests for files must never be answered with the SPA shell (and must not touch the session).
STATIC_EXTENSIONS = (
	".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".webp", ".js", ".mjs", ".css",
	".map", ".json", ".woff", ".woff2", ".ttf", ".txt",
)  # fmt: skip


def frontend_dir() -> str:
	return os.path.join(frappe.get_app_path("ksa_leave_tickets"), "public", "mobile")


def _js_json(data) -> str:
	# safe to embed inside <script>
	return (
		json.dumps(data, default=str, ensure_ascii=False)
		.replace("<", "\\u003c")
		.replace(">", "\\u003e")
		.replace("&", "\\u0026")
		.replace(" ", "\\u2028")
		.replace(" ", "\\u2029")
	)


def _stateless(response: Response) -> Response:
	"""Manifest and service-worker fetches are made by the browser on its own schedule.
	If they were answered with Set-Cookie (Guest) they could overwrite a session that was
	created by a login happening at the same moment."""
	cookies = getattr(frappe.local, "cookie_manager", None)
	if cookies:
		cookies.cookies.clear()
		cookies.to_delete.clear()
	return response


def get_boot() -> dict:
	user = frappe.session.user
	logged_in = user != "Guest"
	csrf_token = None
	if logged_in:
		csrf_token = frappe.sessions.get_csrf_token()
		frappe.db.commit()  # persist the token created on this GET request

	return {
		"site": frappe.local.site,
		"logged_in": logged_in,
		"csrf_token": csrf_token,
		"lang": frappe.local.lang,
		"branding": branding(),
		"version": __version__,
	}


class ESSPageRenderer(BaseRenderer):
	def can_render(self):
		if self.path != BASE and not self.path.startswith(BASE + "/"):
			return False
		sub = self.path[len(BASE) :].strip("/")
		if sub in ("sw.js", "manifest.webmanifest"):
			return True
		return not sub.lower().endswith(STATIC_EXTENSIONS)

	def render(self):
		sub = self.path[len(BASE) :].strip("/")
		if sub == "sw.js":
			return self._service_worker()
		if sub == "manifest.webmanifest":
			return self._manifest()
		return self._shell()

	# ------------------------------------------------------------------ shell
	def _shell(self):
		index = os.path.join(frontend_dir(), "index.html")
		if not os.path.exists(index):
			return Response(
				"Mobile App: the frontend is not built. Run `npm install && npm run build` in apps/ksa_leave_tickets/frontend.",
				status=503,
				mimetype="text/plain",
			)

		with open(index, encoding="utf-8") as f:
			html = f.read()

		boot = get_boot()
		b = boot["branding"]
		html = (
			html.replace("__ESS_BOOT__", _js_json(boot))
			.replace("__ESS_THEME_COLOR__", escape(b["primary"]))
			.replace("__ESS_TITLE__", escape(b["title"]))
		)

		response = Response(html, mimetype="text/html")
		response.headers["Cache-Control"] = "no-store"
		return response

	# --------------------------------------------------------------- manifest
	def _manifest(self):
		b = branding()
		arabic = b["language"] == "ar"
		name = (b["title_ar"] if arabic and b["title_ar"] else b["title"]) or "ESS Hub"

		manifest = {
			"id": f"/{BASE}",
			"name": name,
			"short_name": name[:14],
			"description": "الموظف في جيبك: حضور، إجازات، رواتب، عهد وموافقات"
			if arabic
			else "Attendance, leave, payslips, custody and approvals in your pocket",
			"start_url": f"/{BASE}",
			"scope": f"/{BASE}",
			"display": "standalone",
			"orientation": "portrait",
			"background_color": "#ffffff",
			"theme_color": b["primary"],
			"lang": "ar" if arabic else "en",
			"dir": "rtl" if arabic else "ltr",
			"icons": [
				{"src": f"{ASSETS}/icons/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
				{"src": f"{ASSETS}/icons/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
				{
					"src": f"{ASSETS}/icons/maskable-512.png",
					"sizes": "512x512",
					"type": "image/png",
					"purpose": "maskable",
				},
			],
			"shortcuts": [
				{
					"name": "تسجيل حضور / انصراف" if arabic else "Check in / out",
					"url": f"/{BASE}/?checkin=1",
				},
				{"name": "الإجازات" if arabic else "Leaves", "url": f"/{BASE}/leave"},
				{"name": "كشوف الرواتب" if arabic else "Payslips", "url": f"/{BASE}/payslips"},
			],
		}
		response = Response(json.dumps(manifest, ensure_ascii=False), mimetype="application/manifest+json")
		response.headers["Cache-Control"] = "no-cache"
		return _stateless(response)

	# ---------------------------------------------------------- service worker
	def _service_worker(self):
		path = os.path.join(frontend_dir(), "sw.js")
		if not os.path.exists(path):
			return Response("// Mobile App: service worker not built", status=404, mimetype="text/javascript")
		with open(path, encoding="utf-8") as f:
			js = f.read()
		response = Response(js, mimetype="text/javascript")
		response.headers["Service-Worker-Allowed"] = f"/{BASE}"
		response.headers["Cache-Control"] = "no-cache"
		return _stateless(response)
