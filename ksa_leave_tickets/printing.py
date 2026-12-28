"""What the printed contract and the printed job offer share: the font, the two languages, and the
amounts in words. The papers are in Arabic and English side by side, whatever language HR works in."""

import base64
import re
from functools import lru_cache

import frappe
from babel import Locale
from frappe import _
from frappe.utils import add_days, add_months, cint, flt, getdate
from frappe.utils.caching import redis_cache
from markupsafe import Markup, escape
from num2words import num2words

from ksa_leave_tickets.language import translated

FONTS = (("Regular", 400), ("SemiBold", 700))
# how an Arabic paper writes them: a man, a woman
PERSONAL = {
	"Male": ("ذكر", "ذكر"),
	"Female": ("أنثى", "أنثى"),
	"Single": ("أعزب", "عزباء"),
	"Married": ("متزوج", "متزوجة"),
	"Divorced": ("مطلق", "مطلقة"),
	"Widowed": ("أرمل", "أرملة"),
}
COUNTRIES = {"PS": ("فلسطين", "Palestine")}  # the list of the languages has a longer name
# Monday first, as Python counts the days of the week
WEEK = (
	("الاثنين", "Monday"),
	("الثلاثاء", "Tuesday"),
	("الأربعاء", "Wednesday"),
	("الخميس", "Thursday"),
	("الجمعة", "Friday"),
	("السبت", "Saturday"),
	("الأحد", "Sunday"),
)


def ksa_print_font():
	"""The Arabic font, inside the page itself: most servers have none, and the PDF would show empty
	squares. In one WOFF file for both alphabets, because wkhtmltopdf reads neither WOFF2 nor
	``unicode-range``."""
	return Markup(font_faces())


@lru_cache(maxsize=1)
def font_faces() -> str:
	# the empty comment before url: Frappe adds "!important" after a "src:url(...)" when it makes a
	# PDF, and the browser then drops the font
	faces = []
	for name, weight in FONTS:
		with open(frappe.get_app_path("ksa_leave_tickets", "public", "fonts", f"IBMPlexSansArabic-{name}.woff"), "rb") as f:
			data = base64.b64encode(f.read()).decode()
		faces.append(
			f"@font-face{{font-family:'KSA Print';font-weight:{weight};font-style:normal;"
			f"src:/**/url(data:font/woff;base64,{data}) format('woff')}}"
		)
	return "".join(faces)


def ksa_print_page(right, center, left=""):
	"""The Print button prints from the browser, where Frappe gives the footer once, at the end, and no page
	numbers. Here every page gets its own line in the margin. ``center`` has {page} and {pages}. Firefox and
	Safari don't know these margins yet, so there the line at the end stays."""
	request = getattr(frappe.local, "request", None)
	if not request or request.path.startswith("/api/"):  # a PDF is made in a call or in the background
		return ""
	middle = css_text(center).replace("{page}", '" counter(page) "').replace("{pages}", '" counter(pages) "')
	boxes = (("right", "38%", css_text(right)), ("center", "24%", middle), ("left", "38%", css_text(left)))
	return Markup(
		"<style>@page{margin:11mm 12mm 15mm;"
		+ "".join(
			f"@bottom-{side}{{content:{text};width:{width};text-align:{side};direction:rtl;vertical-align:top;"
			"margin-top:3mm;padding-top:3pt;border-top:0.8pt solid #0f4c5c;"
			"font:7.6pt/1.5 'KSA Print',Tahoma,Arial,sans-serif;color:#41545d}"
			for side, width, text in boxes
		)
		+ "}@media print{.ksa-margins .ksa-paper.foot{display:none}}</style>"
		"<script>if(window.CSSMarginRule)document.documentElement.classList.add('ksa-margins')</script>"
	)


def css_text(text) -> str:
	"""Text for the ``content`` of CSS: what is not a letter, a digit or simple punctuation is written as its code."""
	return '"' + re.sub(r"[^\w \-./{}]", lambda m: f"\\{ord(m[0]):x} ", str(text or "")) + '"'


def pdf_notes(doctype) -> list:
	"""Frappe asks for a wkhtmltopdf "with patched Qt". Ubuntu has one of the same name without it, which
	cuts the page and prints the Arabic over itself. Frappe says so on its print screen, when somebody
	opens the PDF; nobody says so before the paper goes out by email."""
	if pdf_program(doctype) != "wkhtmltopdf" or right_wkhtmltopdf():
		return []
	return [
		_("A PDF made on this server comes out cut, and so does the one sent by email: its PDF program is not the one Frappe needs. Ask whoever runs the server to install {0}. Until then, print from the browser.").format(
			"wkhtmltopdf 0.12.6 (with patched qt)"
		)
	]


def pdf_program(doctype) -> str:
	"""What makes the PDF of the paper that opens by itself."""
	name = frappe.get_meta(doctype).default_print_format
	print_format = frappe.get_cached_doc("Print Format", name) if name and frappe.db.exists("Print Format", name) else None
	try:
		from frappe.utils.print_utils import resolve_pdf_generator
	except ImportError:  # Frappe 15
		return (print_format and print_format.get("pdf_generator")) or "wkhtmltopdf"
	return resolve_pdf_generator(print_format)


@redis_cache(ttl=600)
def right_wkhtmltopdf() -> bool:
	from frappe.utils.pdf import is_wkhtmltopdf_valid

	return is_wkhtmltopdf_valid()


def is_arabic(text) -> bool:
	return bool(re.search(r"[\u0600-\u06ff]", str(text or "")))


def shown(value, tag="span") -> str:
	"""A value inside Arabic or English text, as HTML. Dates, numbers and Latin names keep their own
	order, and a date or a number is not cut at the end of a line."""
	text = str(value)
	side = "" if is_arabic(text) else ' dir="ltr"'
	whole = "" if re.search(r"\s", text) else ' class="whole"'
	return f"<{tag}{side}{whole}>{escape(text)}</{tag}>"


def both(name):
	"""A name of the system (a component, a job title) as an Arabic and an English reader see it."""
	return (translated(name, "ar"), translated(name, "en")) if name else (None, None)


def country(name):
	if not name:
		return None, None
	code = (frappe.get_cached_value("Country", name, "code") or "").upper()
	named = [Locale(language).territories.get(code) or translated(name, language) for language in ("ar", "en")]
	return COUNTRIES.get(code) or tuple(named)


def sides(*names):
	"""The same name written in two languages, each on its side: the Arabic one, then the other."""
	names = [n for n in names if n]
	arabic = next((n for n in names if is_arabic(n)), None)
	return arabic or (names[0] if names else None), next((n for n in names if not is_arabic(n)), None) or arabic


def day(value):
	return getdate(value).strftime("%d-%m-%Y") if value else None


def number(value) -> str:
	"""8, 7.5"""
	return f"{flt(value, 2):g}"


def money(amount) -> str:
	return f"{flt(amount, 2):,.2f}"


def months_between(start, end):
	"""Whole months from ``start`` to ``end``, both included; None when a part of a month is left."""
	start, after = getdate(start), getdate(add_days(end, 1))
	months = (after.year - start.year) * 12 + after.month - start.month
	return months if months > 0 and getdate(add_months(start, months)) == after else None


def length(start, end):
	"""How long a term is, in the two languages: years, months or days."""
	months = months_between(start, end)
	if not months:
		days = (getdate(end) - getdate(start)).days + 1
		return f"({days}) يوماً", f"({days}) days"
	if months % 12:
		return counted(months, "شهر واحد", "شهرين", "أشهر", "شهراً"), "one month" if months == 1 else f"({months}) months"
	years = months // 12
	return counted(years, "سنة واحدة", "سنتين", "سنوات", "سنة"), "one year" if years == 1 else f"({years}) years"


def counted(n, one, two, few, many) -> str:
	"""Arabic names a thing by how many there are of it."""
	if n in (1, 2):
		return one if n == 1 else two
	return f"({n}) {few_or_many(n, few, many)}"


def few_or_many(n, few, many) -> str:
	"""«8 ساعات», «12 ساعة», «7.5 ساعة»"""
	return few if n == int(n) and 3 <= n % 100 <= 10 else many


def in_words(amount, currency="SAR"):
	"""An amount in Arabic and in English words."""
	amount = flt(amount, 2)
	whole, part = cint(amount), cint(round((amount - cint(amount)) * 100))
	english = num2words(whole, lang="en").replace(",", "")
	if currency != "SAR":
		arabic = num2words(whole, lang="ar").replace(" و ", " و")
		tail = f" {part}/100" if part else ""
		return f"{arabic} {currency}{tail}", capital(f"{english} {currency}{tail}")
	arabic = num2words(amount if part else whole, lang="ar", to="currency", currency="SR").replace(" و ", " و")
	# 105,000 and 101,000: the library says «خمسة ألف» and «ألف ألف»
	arabic = re.sub(r"(ثلاثة|أربعة|خمسة|ستة|سبعة|ثمانية|تسعة|عشرة) ألف(?:اً)?(?= )", r"\1 آلاف", arabic).replace("وألف ألف", "وواحد ألف")
	english += " Saudi Riyals" + (f" and {num2words(part, lang='en')} Halalas" if part else "")
	return f"{arabic} لا غير", capital(f"{english} only")


def capital(text) -> str:
	return text[:1].upper() + text[1:]
