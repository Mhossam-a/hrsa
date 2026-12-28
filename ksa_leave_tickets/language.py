"""Texts in a language that is not the one of the user: the printed papers, the names of the leaves, an
alert to somebody else."""

from contextlib import contextmanager

import frappe
from frappe import _


@contextmanager
def speaking(language):
	"""Not ``_(text, lang=...)``: Frappe 15 loads a language once for everybody, with the names of the
	countries in the language of whoever asked for it first. The Arabic desk would then say Egypt."""
	mine, frappe.local.lang = frappe.local.lang, language
	try:
		yield
	finally:
		frappe.local.lang = mine


def translated(text, language) -> str:
	with speaking(language):
		return _(text)
