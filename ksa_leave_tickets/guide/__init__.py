"""Settings guide: one Markdown file per topic and language, shown as tabs on the desk page
``ksa-settings-guide`` and readable on GitHub."""

import os
import re

import frappe
from frappe import _
from frappe.utils import escape_html, md_to_html

from ksa_leave_tickets.guide import demos

GUIDE_DIR = os.path.dirname(__file__)
ROLES = ("HR User", "HR Manager", "System Manager")
# topic -> icon, in the order of the tabs
TOPICS = {
	"start": "rocket",
	"leave": "tree-palm",
	"sick": "stethoscope",
	"tickets": "plane",
	"contract": "file-signature",
	"print": "printer",
	"salary": "banknote",
	"leaving": "hand-coins",
	"insurance": "shield",
	"residency": "id-card",
	"board": "trending-up",
	"pages": "smartphone",
	"help": "life-buoy",
}


def guide_lang(lang=None) -> str:
	return "ar" if (lang or frappe.local.lang or "").startswith("ar") else "en"


@frappe.whitelist()
def get_guide(lang=None) -> dict:
	frappe.only_for(ROLES)
	lang = guide_lang(lang)
	return {"lang": lang, "topics": [topic(name, lang) for name in TOPICS]}


def topic(name: str, lang: str) -> dict:
	with open(os.path.join(GUIDE_DIR, lang, f"{name}.md"), encoding="utf-8") as f:
		html = str(md_to_html(f.read()))
	title = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
	html = html.replace(title[0], "", 1)
	# a link to another topic is a link to its file on GitHub, and to its section here
	html = re.sub(r'href="[a-z]+\.md#', 'href="#', html)
	return {
		"name": name,
		"title": title[1],
		"icon": TOPICS[name],
		"html": as_on_the_screen(html),
		"demos": demos.for_topic(name, lang, screen_name),
	}


def screen_name(name: str) -> str:
	"""A field, button or choice as the desk of this user writes it."""
	return _(name) if (frappe.local.lang or "").startswith("ar") else name


def as_on_the_screen(html: str) -> str:
	"""The guide names fields and buttons in English. Whoever has the desk in Arabic reads them in
	Arabic, exactly as they are written on their screen, with the English name on hover."""
	if not (frappe.local.lang or "").startswith("ar"):
		return html

	def label(match):
		if (whole := _(match[1])) != match[1]:  # with a colon of its own, such as "Renew now:"
			return f'<strong title="{match[1]}">{whole}</strong>'
		names = match[1].rstrip(":").split(" / ")
		shown = [_(name) for name in names]
		if shown == names:
			return match[0]
		end = ":" if match[1].endswith(":") else ""
		return f'<strong title="{escape_html(" / ".join(names))}">{" / ".join(shown)}{end}</strong>'

	# "سياسة التذاكر (KSA Ticket Policy)" says the same name twice on an Arabic desk
	html = re.sub(r"(<h[23][^>]*>[^<]*?)\s*\([A-Z][^()<]*\)", r"\1", html)
	return re.sub(r"<strong>([A-Z][^<>]*)</strong>", label, html)
