"""Small helpers shared by the reports: summary cards above the table and charts under it."""

from collections import OrderedDict

import frappe
from frappe.utils import flt

# Frappe chart colours that read well in light and dark mode
GREEN, BLUE, ORANGE, RED, GREY, PURPLE = "#2f9d58", "#2490ef", "#f39c12", "#e24c4c", "#8d99a6", "#7c5bd6"


def card(label, value, datatype="Float", indicator="Blue", currency=None):
	out = {"label": label, "value": value, "datatype": datatype, "indicator": indicator}
	if currency:
		out["currency"] = currency
	return out


def good_or_bad(value, good="Green", bad="Red"):
	"""Green when nothing needs attention, red otherwise."""
	return bad if flt(value) else good


def total(rows, field, precision=3):
	return flt(sum(flt(r.get(field)) for r in rows), precision)


def group(rows, key, field=None):
	"""Sum `field` (or count rows) per value of `key`, in sorted key order."""
	out = OrderedDict()
	for r in sorted(rows, key=lambda r: str(r.get(key) or "")):
		k = r.get(key) or ""
		out[k] = out.get(k, 0) + (flt(r.get(field)) if field else 1)
	return out


def chart(labels, datasets, kind="bar", fieldtype="Float", colors=None, **extra):
	"""datasets: [(name, values)]. Returns None when there is nothing to draw."""
	if not labels:
		return None
	data = {
		"data": {"labels": list(labels), "datasets": [{"name": n, "values": [flt(v, 3) for v in vals]} for n, vals in datasets]},
		"type": kind,
	}
	if kind != "donut":  # the desk writes the formatted value into the legend as HTML code
		data["fieldtype"] = fieldtype
	if colors:
		data["colors"] = colors
	data.update(extra)
	return data


def currency_of(rows, company=None):
	for r in rows:
		if r.get("currency"):
			return r["currency"]
	company = company or frappe.defaults.get_user_default("Company")
	return frappe.get_cached_value("Company", company, "default_currency") if company else None
