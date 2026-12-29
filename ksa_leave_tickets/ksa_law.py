"""The Saudi Labor Law numbers the app starts from, in one place.

They are defaults, not limits: every one of them is a field HR can change. KSA HR Settings shows
how the current values compare with these, and can put them back in one click."""

import frappe
from frappe import _, _lt
from frappe.utils import cint, flt

ANNUAL_DAYS = 21  # Article 109
ANNUAL_DAYS_LONG = 30
LONG_SERVICE_YEARS = 5
UNPAID_ALLOWANCE = 20  # Article 116: days of each unpaid leave that don't suspend the contract
MONTH_DAYS = 30  # daily wage = monthly wage / 30
# the contract: probation (53), when a fixed term becomes open-ended (55), notice (75)
PROBATION_DAYS = 180
FIXED_TERM_RENEWALS = 3
FIXED_TERM_YEARS = 4
NOTICE_BY_COMPANY, NOTICE_BY_EMPLOYEE = 60, 30
DAILY_HOURS = 8  # Article 98
# Article 117, sick leave: so many days at this share of the wage (%), then the next row, in a year
# that starts with the first sick day
SICK_PAY = ((30, 100), (60, 75), (30, 0))
HAJJ_SERVICE_YEARS = 2  # Article 114, and once in the whole service
MEN, WOMEN = "Male", "Female"
# The other leaves: name, days (0 = as long as it takes), article, who gets it ("" = everyone). All but
# the sick leave have full pay, and their days are for one event and not for one year.
LEAVES = (
	("Sick Leave", 120, 117, ""),
	("Marriage Leave", 5, 113, ""),
	("Bereavement Leave (Spouse, Ascendant or Descendant)", 5, 113, ""),
	("Bereavement Leave (Brother or Sister)", 3, 113, ""),
	("Paternity Leave", 3, 113, MEN),
	("Maternity Leave", 84, 151, WOMEN),
	("Maternity Leave for a Sick Newborn", 30, 151, WOMEN),
	("Iddah Leave", 130, 160, WOMEN),
	("Hajj Leave", 15, 114, ""),
	("Exam Leave", 0, 115, ""),
)
# Article 84: from year, to year (0 = no limit), months of wage for each year
ARTICLE_84 = ((0, 5, 0.5), (5, 0, 1))
# Article 85, resignation: service, years, share of the award (%)
ARTICLE_85 = (("At Least", 2, 33.33), ("More Than", 5, 66.67), ("At Least", 10, 100))
LEAVING_REASONS = (
	(_lt("End of contract, or ended by the company (Article 84)"), "Full Award"),
	(_lt("Resignation (Article 85)"), "By Years of Service"),
	(_lt("Left within 6 months of her marriage or 3 months of giving birth (Article 87)"), "Full Award"),
	(_lt("Force majeure (Article 87)"), "Full Award"),
	(_lt("Left because the company broke its obligations (Article 81)"), "Full Award"),
	(_lt("Retirement, disability or death"), "Full Award"),
	(_lt("Dismissed for cause (Article 80)"), "No Award"),
)

DEFAULTS = {
	"days_before_threshold": ANNUAL_DAYS,
	"days_after_threshold": ANNUAL_DAYS_LONG,
	"threshold_years": LONG_SERVICE_YEARS,
	"unpaid_method": "Article 116",
	"article_116_days": UNPAID_ALLOWANCE,
	"wage_days_in_month": MONTH_DAYS,
	"service_unpaid_days": "Labor Law Article 116",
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


def service_unpaid_state(method, allowance):
	"""Article 116 for the length of service: fewer days taken off are better for the employee."""
	if method == "Do Not Deduct":
		return BETTER
	return unpaid_state("Article 116", allowance) if method == "Labor Law Article 116" else LESS


def award_state(slabs, based_on, min_years):
	"""The months of wage a rule gives, against Article 84, at a few lengths of service."""
	from ksa_leave_tickets.ksa_end_of_service.calculation import AS_PER_RULE, SUM_OF_SLABS, get_weighted_days

	def months(years, slabs, based_on, min_years):
		rule = frappe._dict(
			slabs=[frappe._dict(from_year=a, to_year=b or 9999, fraction=f) for a, b, f in slabs],
			based_on=based_on,
			min_years=min_years,
		)
		return flt(get_weighted_days(years * 360, 360, years, rule, AS_PER_RULE)[0] / 360, 4)

	points = (0.5, 1, 3, 5, 7, 10, 25)
	mine = [months(y, slabs, based_on, min_years) for y in points]
	law = [months(y, ARTICLE_84, SUM_OF_SLABS, 0) for y in points]
	if any(a < b for a, b in zip(mine, law, strict=True)):
		return LESS
	return LAW if mine == law else BETTER


def award_row(settings):
	from ksa_leave_tickets.ksa_end_of_service.calculation import AS_PER_RULE, SUM_OF_SLABS

	if not settings.get("gratuity_rule"):
		return []
	rule = frappe.get_doc("Gratuity Rule", settings.gratuity_rule)
	slabs = [(flt(s.from_year), flt(s.to_year), flt(s.fraction_of_applicable_earnings)) for s in rule.gratuity_rule_slabs]
	if not slabs:
		return []
	as_rule = settings.slab_calculation == AS_PER_RULE
	based_on = (rule.calculate_gratuity_amount_based_on if as_rule else None) or SUM_OF_SLABS
	law = _("Half a month's wage for each of the first 5 years, then a month's wage")
	state = award_state(slabs, based_on, flt(rule.minimum_year_for_gratuity))
	now = " · ".join(
		(_("years {0} to {1}: {2} month").format(f"{a:g}", f"{b:g}", f"{f:g}") if b else _("after {0} years: {1} month").format(f"{a:g}", f"{f:g}"))
		for a, b, f in slabs
	)
	return [
		{"rule": _("End of service award (Article 84)"), "now": law if state == LAW else now, "law": law, "state": state, "in_rule": 1}
	]


def steps_state(steps):
	"""The share of the award on resignation, against Article 85, around every limit of both."""
	from ksa_leave_tickets.ksa_end_of_service.award import share_for

	law = [frappe._dict(condition=c, years=y, share=s) for c, y, s in ARTICLE_85]
	points = sorted({max(flt(x.years) + gap, 0) for x in [*steps, *law] for gap in (-0.01, 0, 0.01)})
	mine = [share_for(p, steps) for p in points]
	expected = [share_for(p, law) for p in points]
	if any(a < b for a, b in zip(mine, expected, strict=True)):
		return LESS
	return LAW if mine == expected else BETTER


def leaving_row(settings):
	from ksa_leave_tickets.ksa_end_of_service.award import BY_YEARS, by_reason, steps_text

	law = _("A third from 2 years, two thirds after 5, all of it from 10")
	row = {"rule": _("Award on resignation (Article 85)"), "now": law, "law": law, "state": LAW, "in_rule": 1}
	if not by_reason(settings) or not any(r.award == BY_YEARS for r in settings.leaving_reasons):
		return row | {"now": _("The full award, whatever the reason for leaving"), "state": BETTER}
	state = steps_state(settings.award_steps)
	return row if state == LAW else row | {"now": steps_text(settings.award_steps), "state": state}


def sick_state(steps):
	"""The pay of each sick day of the year, against Article 117."""
	from ksa_leave_tickets.leaves.sick import pay_share

	days = range(int(max(sum(d for d, _pay in steps), sum(d for d, _pay in SICK_PAY))) + 1)
	pairs = [(pay_share(n, 1, steps), pay_share(n, 1, SICK_PAY)) for n in days]
	if any(mine < law for mine, law in pairs):
		return LESS
	return LAW if all(mine == law for mine, law in pairs) else BETTER


def sick_row(settings):
	from ksa_leave_tickets.leaves.sick import pay_text, steps_of

	steps = steps_of(settings)
	return {
		"rule": _("Sick leave pay, in days (Article 117)"),
		"now": pay_text(steps),
		"law": pay_text(SICK_PAY),
		"state": sick_state(steps),
	}


def compare(settings):
	"""Rows for the settings screen: what is set now, what the law says, and which is better."""
	month = cint(settings.get("wage_days_in_month")) or MONTH_DAYS
	first_days = _("The first {0} days of each leave still count")
	service = settings.get("service_unpaid_days") or "Labor Law Article 116"
	rows = [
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
			"rule": _("Unpaid leave and the annual leave (Article 116)"),
			"now": first_days.format(cint(settings.article_116_days))
			if settings.unpaid_method == "Article 116"
			else _(settings.unpaid_method),
			"law": _("The first {0} days of each leave still count, unless agreed otherwise").format(UNPAID_ALLOWANCE),
			"state": unpaid_state(settings.unpaid_method, settings.article_116_days),
		},
		{
			"rule": _("Unpaid leave and the length of service (Article 116)"),
			"now": first_days.format(cint(settings.article_116_days))
			if service == "Labor Law Article 116"
			else _(service),
			"law": first_days.format(UNPAID_ALLOWANCE),
			"state": service_unpaid_state(service, settings.article_116_days),
		},
		{
			"rule": _("Daily wage"),
			"now": _("Monthly wage ÷ {0}").format(month),
			"law": _("Monthly wage ÷ {0}").format(MONTH_DAYS),
			"state": LAW if month == MONTH_DAYS else (BETTER if month < MONTH_DAYS else LESS),
		},
	]
	return [*rows, sick_row(settings), *award_row(settings), leaving_row(settings)]


@frappe.whitelist()
def compare_settings():
	frappe.has_permission("KSA HR Settings", "read", throw=True)
	rows = compare(frappe.get_single("KSA HR Settings"))
	for row in rows:
		row["state_label"] = str(STATE_LABELS[row["state"]])
	return {
		"rows": rows,
		"defaults": DEFAULTS,
		"sick_pay_steps": [{"days": days, "pay_percent": percent} for days, percent in SICK_PAY],
	}
