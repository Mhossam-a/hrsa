"""The contribution of one employee for one month. Nothing here reads salaries or writes."""

import frappe
from frappe import _
from frappe.utils import cint, date_diff, flt, get_first_day, get_last_day, getdate

from ksa_leave_tickets.insurance import BY_DAYS, SAUDI, SAUDI_NEW

SETTINGS = "KSA HR Settings"
# what the calculation needs from the Employee
FIELDS = (
	"ksa_nationality_group",
	"ksa_id_number",
	"ksa_gosi_number",
	"ksa_gosi_new_system",
	"ksa_gosi_wage",
	"ksa_gosi_exception",
	"ksa_gosi_employee_rate",
	"ksa_gosi_employer_rate",
	"date_of_joining",
	"relieving_date",
)


def get_settings():
	return frappe.get_cached_doc(SETTINGS)


def components(settings=None) -> list[str]:
	return [r.salary_component for r in (settings or get_settings()).get("gosi_components") or [] if r.salary_component]


def group_of(emp) -> str:
	group = emp.get("ksa_nationality_group") or ""
	return SAUDI_NEW if group == SAUDI and cint(emp.get("ksa_gosi_new_system")) else group


def rate_on(group, on, rates=None):
	"""The rate row of ``group`` that counts on ``on``; before the first row, the first row."""
	rates = get_settings().gosi_rates if rates is None else rates
	rows = sorted((r for r in rates if r.nationality_group == group), key=lambda r: getdate(r.from_date))
	started = [r for r in rows if getdate(r.from_date) <= getdate(on)]
	return started[-1] if started else (rows[0] if rows else None)


def month_part(emp, month, partial_months=None) -> float:
	"""How much of the month is insured. GOSI takes the month of joining in full and nothing for the
	month of leaving, unless the employee leaves on its last day."""
	first, last = getdate(get_first_day(month)), getdate(get_last_day(month))
	joined = getdate(emp.get("date_of_joining")) if emp.get("date_of_joining") else first
	left = getdate(emp.get("relieving_date")) if emp.get("relieving_date") else None
	if joined > last or (left and left < first):
		return 0.0
	if (partial_months or get_settings().gosi_partial_months) == BY_DAYS:
		start, end = max(joined, first), min(left or last, last)
		return (date_diff(end, start) + 1) / last.day
	if left and left < last and joined < first:
		return 0.0
	return 1.0


def contribution(emp, wage, month, settings=None):
	"""``wage``: basic and housing of a full month. An amount registered at GOSI on the employee wins."""
	settings = settings or get_settings()
	group = group_of(emp)
	out = frappe._dict(
		group=group, wage=flt(wage), registered=0, employee_rate=0, employer_rate=0, employee_share=0, employer_share=0, problem=""
	)
	if flt(emp.get("ksa_gosi_wage")):
		out.wage, out.registered = flt(emp.get("ksa_gosi_wage")), 1
	rate = rate_on(group, get_last_day(month), settings.gosi_rates) if group else None
	if cint(emp.get("ksa_gosi_exception")):
		out.employee_rate, out.employer_rate = flt(emp.get("ksa_gosi_employee_rate")), flt(emp.get("ksa_gosi_employer_rate"))
	elif not group:
		out.problem = _("Choose the nationality group on the employee")
		return out
	elif not rate:
		out.problem = _("No rate for {0}: add it in the settings, or give the employee their own rates").format(_(group))
		return out
	else:
		out.employee_rate, out.employer_rate = flt(rate.employee_rate), flt(rate.employer_rate)
	if not (out.employee_rate or out.employer_rate):
		return out  # not insured at GOSI
	if out.wage <= 0:
		out.problem = _("No basic salary or housing found")
		return out
	if rate:
		out.wage = max(out.wage, flt(rate.min_wage))
		if flt(rate.max_wage):
			out.wage = min(out.wage, flt(rate.max_wage))
	part = month_part(emp, month, settings.gosi_partial_months)
	out.employee_share = flt(out.wage * out.employee_rate / 100 * part, 2)
	out.employer_share = flt(out.wage * out.employer_rate / 100 * part, 2)
	return out
