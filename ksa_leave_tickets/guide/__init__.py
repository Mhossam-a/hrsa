"""Settings guide: one Markdown file per language, shown on the desk page ``ksa-settings-guide``
and readable on GitHub."""

import os

import frappe
from frappe.utils import md_to_html

GUIDE_DIR = os.path.dirname(__file__)
ROLES = ("HR User", "HR Manager", "System Manager")


def guide_lang(lang=None) -> str:
	return "ar" if (lang or frappe.local.lang or "").startswith("ar") else "en"


@frappe.whitelist()
def get_guide(lang=None) -> dict:
	frappe.only_for(ROLES)
	lang = guide_lang(lang)
	with open(os.path.join(GUIDE_DIR, f"settings_{lang}.md"), encoding="utf-8") as f:
		return {"lang": lang, "html": str(md_to_html(f.read()))}
