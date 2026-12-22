"""The Saudi Labor Law numbers the app starts from, in one place.

They are defaults, not limits: every one of them is a field HR can change. KSA Leave Settings shows
how the current values compare with these, and can put them back in one click."""

import frappe
from frappe import _, _lt
from frappe.utils import cint, flt

ANNUAL_DAYS = 21  # Article 109
ANNUAL_DAYS_LONG = 30
LONG_SERVICE_YEARS = 5
UNPAID_ALLOWANCE = 20  # Article 116: days of each unpaid leave that don't suspend the contract
MONTH_DAYS = 30  # daily wage = monthly wage / 30

DEFAULTS = {
	"days_before_threshold": ANNUAL_DAYS,
	"days_after_threshold": ANNUAL_DAYS_LONG,
	"threshold_years": LONG_SERVICE_YEARS,
	"unpaid_method": "Article 116",
	"article_116_days": UNPAID_ALLOWANCE,
	"wage_days_in_month": MONTH_DAYS,
}

LAW, BETTER, LESS = "law", "better", "less"
STATE_LABELS = {
	LAW: _lt("As in the law"),
	BETTER: _lt("Better for the employee"),
	LESS: _lt("Less than the law"),
}


def yearly_days_state(before, after, years):
	"""Article 109 against 21 days, then 30 after 5 continuous years."""
	before, after, years = flt(before), flt(after), cint(years)
	at_five = after if years <= LONG_SERVICE_YEARS else before
	if before < ANNUAL_DAYS or at_five < ANNUAL_DAYS_LONG:
		return LESS
	if (before, after, years) == (ANNUAL_DAYS, ANNUAL_DAYS_LONG, LONG_SERVICE_YEARS):
		return LAW
	return BETTER


def unpaid_state(method, allowance):
	"""Article 116: an unpaid leave stops the accrual only from its 21st day."""
	if method != "Article 116":
		return LESS
	allowance = flt(allowance)
	return LAW if allowance == UNPAID_ALLOWANCE else (BETTER if allowance > UNPAID_ALLOWANCE else LESS)


def compare(settings):
	"""Rows for the settings screen: what is set now, what the law says, and which is better."""
	month = cint(settings.get("wage_days_in_month")) or MONTH_DAYS
	return [
		{
			"rule": _("Annual leave (Article 109)"),
			"now": _("{0} days, then {1} after {2} years").format(
				frappe.format(settings.days_before_threshold, "Int"),
				frappe.format(settings.days_after_threshold, "Int"),
				cint(settings.threshold_years),
			),
			"law": _("{0} days, then {1} after {2} years").format(ANNUAL_DAYS, ANNUAL_DAYS_LONG, LONG_SERVICE_YEARS),
			"state": yearly_days_state(
				settings.days_before_threshold, settings.days_after_threshold, settings.threshold_years
			),
		},
		{
			"rule": _("Unpaid leave (Article 116)"),
			"now": _("The first {0} days of each leave still count").format(cint(settings.article_116_days))
			if settings.unpaid_method == "Article 116"
			else _(settings.unpaid_method),
			"law": _("The first {0} days of each leave still count, unless agreed otherwise").format(UNPAID_ALLOWANCE),
			"state": unpaid_state(settings.unpaid_method, settings.article_116_days),
		},
		{
			"rule": _("Daily wage"),
			"now": _("Monthly wage ÷ {0}").format(month),
			"law": _("Monthly wage ÷ {0}").format(MONTH_DAYS),
			"state": LAW if month == MONTH_DAYS else (BETTER if month < MONTH_DAYS else LESS),
		},
	]


@frappe.whitelist()
def compare_settings():
	frappe.has_permission("KSA Leave Settings", "read", throw=True)
	rows = compare(frappe.get_single("KSA Leave Settings"))
	for row in rows:
		row["state_label"] = str(STATE_LABELS[row["state"]])
	return {"rows": rows, "defaults": DEFAULTS}
