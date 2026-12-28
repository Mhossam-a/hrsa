"""A month of social insurance for every employee: the report, the board and the accounting entry."""

import frappe
from frappe import _
from frappe.utils import add_days, flt, get_first_day, get_last_day, getdate, today

from ksa_leave_tickets.insurance import AUTOMATIC, BASIC_WORDS, DUE_DAY, GROUPS, HOUSING_WORDS
from ksa_leave_tickets.insurance.calc import FIELDS, components, contribution, get_settings, rate_on
from ksa_leave_tickets.insurance.slip import SLIP, deducted, full_month_wage


def staff(month, company=None, department=None, employee=None):
	"""Employees insured at least a part of the month, the ones who left since then included."""
	first, last = getdate(get_first_day(month)), getdate(get_last_day(month))
	conditions = {"status": ("!=", "Inactive"), "date_of_joining": ("<=", last)}
	for key, value in (("company", company), ("department", department), ("name", employee)):
		if value:
			conditions[key] = value
	rows = frappe.get_list(
		"Employee",
		filters=conditions,
		fields=["name", "employee_name", "company", "department", "status", *FIELDS],
		limit_page_length=0,
		order_by="employee_name",
	)
	return [r for r in rows if (getdate(r.relieving_date) >= first if r.relieving_date else r.status != "Left")]


def wages(rows, month, wanted):
	"""{employee: (basic + housing of a full month, where it was read)}: the salary slip of the month,
	or the salary structure when there is no slip yet."""
	names = [r.name for r in rows if not flt(r.ksa_gosi_wage)]
	if not names or not wanted:
		return {}
	first, last = getdate(get_first_day(month)), getdate(get_last_day(month))
	slips = frappe.get_all(
		SLIP,
		filters={"employee": ("in", names), "docstatus": ("<", 2), "end_date": ("between", [first, last])},
		fields=["name", "employee"],
		order_by="end_date",
	)
	found, lines = {}, {}
	if slips:
		for line in frappe.get_all(
			"Salary Detail",
			filters={"parenttype": SLIP, "parentfield": "earnings", "parent": ("in", [s.name for s in slips]), "salary_component": ("in", wanted)},
			fields=["parent", "salary_component", "amount", "default_amount", "additional_salary"],
		):
			lines.setdefault(line.parent, []).append(line)
	for slip in slips:
		amount = full_month_wage(lines.get(slip.name, []), wanted)
		if amount:
			found[slip.employee] = (amount, slip.name)

	from ksa_leave_tickets.ksa_end_of_service import calculation as eosb

	by_company = {}
	for r in rows:
		if r.name in names and r.name not in found:
			by_company.setdefault(r.company, []).append(r.name)
	for company, employees in by_company.items():
		got, _errors = eosb.get_earnings(employees, {e: last for e in employees}, wanted, company, last)
		for employee, wage in got.items():
			found[employee] = (sum(wage["components"].values()), wage["ref"])
	return found


def month_rows(month, company=None, department=None, employee=None):
	settings = get_settings()
	month = getdate(get_first_day(month))
	rows = staff(month, company, department, employee)
	wanted = components(settings)
	found = wages(rows, month, wanted)
	taken = deducted(settings.gosi_component, month, [r.name for r in rows])
	with_slip = set(
		frappe.get_all(
			SLIP,
			filters={
				"employee": ("in", [r.name for r in rows] or [""]),
				"docstatus": ("<", 2),
				"end_date": ("between", [month, get_last_day(month)]),
			},
			pluck="employee",
		)
	)
	out = []
	for r in rows:
		wage, source = found.get(r.name, (0, None))
		c = contribution(r, wage, month, settings)
		problem = c.problem
		if problem and not wanted and not flt(r.ksa_gosi_wage) and r.ksa_nationality_group:
			problem = _("Choose the basic and housing components in the settings")
		row = frappe._dict(
			employee=r.name,
			employee_name=r.employee_name,
			company=r.company,
			department=r.department,
			group=c.group,
			gosi_number=r.ksa_gosi_number,
			wage=0 if problem else c.wage,
			wage_source=_("Registered wage") if c.registered else source,
			employee_rate=c.employee_rate,
			employer_rate=c.employer_rate,
			employee_share=c.employee_share,
			employer_share=c.employer_share,
			total=flt(c.employee_share + c.employer_share, 2),
			has_slip=int(r.name in with_slip),
			deducted=flt(taken.get(r.name), 2),
			problem=problem,
			blocked=int(bool(problem)),
		)
		row.difference = flt(row.deducted - row.employee_share, 2) if row.has_slip and settings.gosi_component else 0
		if not problem and abs(row.difference) >= 0.05:
			row.problem = _("The salary slip deducts {0}").format(frappe.format(row.deducted, "Currency"))
		out.append(row)
	return out


def due_date(month):
	return getdate(add_days(get_last_day(month), DUE_DAY))


def not_ready(rows):
	"""Employees whose contribution can't be calculated."""
	return [r for r in rows if r.blocked]


@frappe.whitelist()
def readiness():
	"""For the settings screen: what the calculation is still missing."""
	frappe.has_permission("KSA HR Settings", "read", throw=True)
	settings = get_settings()
	groups = {}
	for group in frappe.get_all("Employee", filters={"status": "Active"}, pluck="ksa_nationality_group"):
		groups[group or ""] = groups.get(group or "", 0) + 1
	component = settings.gosi_component
	automatic = settings.gosi_deduct == AUTOMATIC
	structures = []
	if component:
		structures = frappe.get_all(
			"Salary Detail",
			filters={"parenttype": "Salary Structure", "salary_component": component, "docstatus": 1},
			pluck="parent",
			distinct=True,
		)
	rates = []
	for group in GROUPS:
		row = rate_on(group, today(), settings.gosi_rates)
		if row:
			rates.append({"label": _(group), "employee": flt(row.employee_rate), "employer": flt(row.employer_rate), "from_date": str(row.from_date)})
	return {
		"employees": sum(groups.values()),
		"groups": groups,
		"components": components(settings),
		"component": component,
		"structures": structures,
		"automatic": automatic,
		"rates": rates,
		"account_missing": companies_without_account(component) if component and automatic else [],
	}


def companies_without_account(component):
	have = set(frappe.get_all("Salary Component Account", filters={"parent": component, "account": ("is", "set")}, pluck="company"))
	return [c for c in frappe.get_all("Company", pluck="name") if c not in have]


@frappe.whitelist()
def guess_components():
	"""Earnings whose name says basic or housing, for one click in the settings."""
	frappe.has_permission("KSA HR Settings", "write", throw=True)
	words = (*BASIC_WORDS, *HOUSING_WORDS)
	names = frappe.get_all("Salary Component", filters={"type": "Earning", "disabled": 0}, pluck="name", order_by="name")
	return [n for n in names if any(w in n.casefold() for w in words)]
