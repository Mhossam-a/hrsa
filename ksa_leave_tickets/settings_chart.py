"""The flow chart on the first tab of KSA HR Settings: how the contract, the settings and the law lead to the
leave balance, the salary, the tickets and the end of service.

Every box carries the value that is set now, the field that sets it, and what is still missing, so the
drawing can never say something else than the settings. ``ksa_settings_chart.bundle.js`` draws it.

A path is a list of boxes. ``step`` does something, ``ask`` splits in two answers that meet again below it,
and ``end`` is the result."""

import frappe
from frappe import _, _lt
from frappe.utils import cint, flt, today

from ksa_leave_tickets import ksa_law, mail
from ksa_leave_tickets.accrual import calc
from ksa_leave_tickets.insurance import NON_SAUDI, SAUDI, SAUDI_NEW, monthly
from ksa_leave_tickets.insurance.calc import rate_on
from ksa_leave_tickets.ksa_end_of_service import award
from ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_leave_salary_advance import (
	ksa_leave_salary_advance as advance,
)
from ksa_leave_tickets.leaves import setup as leaves
from ksa_leave_tickets.leaves import sick

SETTINGS = "KSA HR Settings"
CONTRACT, POLICY = "KSA Employment Contract", "KSA Ticket Policy"
ADVANCE = {
	"By Hand": _lt("HR presses Pay Salary in Advance on the approved leave."),
	"When the Employee Asks": _lt("Made when the leave is approved, if the employee asked for it there."),
	"Every Annual Leave": _lt("Made when any annual leave is approved."),
}


@frappe.whitelist()
def get() -> dict:
	frappe.has_permission(SETTINGS, "read", throw=True)
	settings = frappe.get_cached_doc(SETTINGS)
	staff = frappe.get_all("Employee", filters={"status": "Active"}, fields=["name", "company"])
	paths = [
		path("leave", "leave", _("Annual Leave"), annual_leave(settings)),
		path("other", "sick", _("Sick and Other Leaves"), other_leaves(settings)),
		path("salary", "insurance", _("Salary and GOSI"), salary(settings, staff)),
		path("tickets", "tickets", _("Travel Tickets"), tickets()),
		path("leaving", "leaving", _("End of Service"), end_of_service(settings)),
		path("alerts", "residency", _("Alerts"), alerts(settings)),
	]
	return {"start": {"title": _(CONTRACT), "text": _("Every path starts here."), "route": ["List", CONTRACT]}, "paths": paths}


def path(name, topic, title, boxes) -> dict:
	"""``topic``: the page of the Settings Guide that explains this path, with its animation."""
	return {"name": name, "topic": topic, "title": title, "boxes": boxes, "missing": sum(len(b["missing"]) for b in boxes)}


def box(kind, title, text="", field=None, route=None, missing=(), **answers) -> dict:
	"""``field`` of the settings, or ``route``: what opens when the box is pressed."""
	return {"kind": kind, "title": title, "text": text, "field": field, "route": route, "missing": [m for m in missing if m], **answers}


def lacks(when, text, field=None, route=None):
	"""One thing that is still missing, and where to put it."""
	return {"text": text, "field": field, "route": route} if when else None


def some(names) -> str:
	"""Two names at most, and how many more there are."""
	names = sorted(names)
	text = sick.comma_list(names[:2])
	return _("{0} and {1} more").format(text, len(names) - 2) if len(names) > 2 else text


def number(value) -> str:
	return f"{flt(value):g}"


# ---------------------------------------------------------------------------------- the six paths


def annual_leave(settings) -> list:
	first, later = number(settings.days_before_threshold), number(settings.days_after_threshold)
	days = (
		_("{0} days every year").format(first)
		if first == later
		else _("{0} days, then {1} after {2} years").format(first, later, cint(settings.threshold_years))
	)
	categories = frappe.db.count("KSA Leave Category")
	if categories:
		days += "\n" + _("Categories with other days: {0}").format(categories)
	limit = number(settings.unpaid_threshold_days)
	unpaid = {
		calc.ARTICLE_116: _("The first {0} days of each leave still count. The days after them add nothing.").format(
			cint(settings.article_116_days)
		),
		calc.PROPORTIONAL: _("Every unpaid day takes its share off the days of the month."),
		calc.WHOLE_MONTH: _("Nothing is taken off, unless the whole month is unpaid."),
		calc.THRESHOLD: _("The first {0} unpaid days of the month change nothing. The days after them take their share off.").format(limit),
		calc.STOP_ABOVE: _("Up to {0} unpaid days change nothing. With more, the month adds nothing.").format(limit),
	}
	return [
		box(
			"step", _("Days per Year"), days, "days_before_threshold",
			missing=[lacks(not settings.annual_leave_type, _("Choose the annual leave type."), "annual_leave_type")],
		),
		box(
			"ask", _("Unpaid leave in the month?"), field="unpaid_method",
			yes=unpaid.get(settings.unpaid_method, ""), no=_("The month counts in full."),
		),
		box(
			"step", _("The Days Are Added"), _(settings.accrual_timing or calc.END_OF_MONTH), "accrual_timing",
			missing=[
				lacks(not settings.enabled, _("It is not enabled yet."), "enabled"),
				lacks(settings.enabled and settings.mode != "Live", _("The mode is Preview: the days are worked out, but not added to the balances."), "mode"),
			],
		),
		box("step", _("Leave Application"), _("An approved leave comes off the balance."), route=["List", "Leave Application"]),
		box("end", _("Leave Balance"), _("Today, or on any day ahead."), route=["query-report", "KSA Leave Balances"]),
	]  # fmt: skip


def other_leaves(settings) -> list:
	law = leaves.overview()
	policies = law["policies"]
	given = [
		f"{label}: {policies[who]}" for who, label in ((ksa_law.MEN, _("Men")), (ksa_law.WOMEN, _("Women"))) if policies.get(who)
	]
	return [
		box(
			"step", _("Leave Policy"), "\n".join(given), "leave_policy_men",
			missing=[
				lacks(law["missing"], _("Leaves of the law without a leave type: {0}").format(law["missing"]), "law_leaves_html"),
				lacks(len(given) < 2, _("Choose the policy of new contracts, for men and for women."), "leave_policy_men"),
			],
		),
		box("step", _(CONTRACT), _("Gives the policy to the employee. The balance is added again every year."), route=["List", CONTRACT]),
		box("ask", _("Is it a sick leave?"), field="sick_pay_steps", yes=sick.pay_text(sick.steps_of(settings)), no=_("Full pay")),
		box("end", _("Salary Slip"), _("Only the unpaid part of the sick days comes off."), route=["List", "Salary Slip"]),
	]  # fmt: skip


def salary(settings, staff) -> list:
	paid = set(frappe.get_all("Salary Structure Assignment", filters={"docstatus": 1}, pluck="employee", distinct=True))
	unpaid = sum(1 for e in staff if e.name not in paid)
	rate = {group: rate_on(group, today(), settings.gosi_rates) or frappe._dict() for group in (SAUDI, SAUDI_NEW, NON_SAUDI)}
	percent = {group: (number(row.employee_rate), number(row.employer_rate)) for group, row in rate.items()}
	others = _("{0}% of basic and housing comes off.").format(percent[NON_SAUDI][0]) if flt(rate[NON_SAUDI].employee_rate) else _("Nothing comes off a non-Saudi.")
	payday = cint(settings.payday)
	return [
		box(
			"step", _("The Salary in the Contract"), _("Submitting the contract makes the Salary Structure Assignment."), route=["List", CONTRACT],
			missing=[
				lacks(
					unpaid, _("Active employees without a salary: {0} of {1}").format(unpaid, len(staff)),
					route=["query-report", "Employee Salary Assignment Check"],
				)
			],
		),
		box(
			"step", _("Salary Slip"), _("Basic, housing and the allowances, without the unpaid days."), route=["List", "Salary Slip"],
		),
		box(
			"ask", _("Is the employee Saudi?"), field="insurance_html", missing=gosi_missing(settings),
			yes=_("GOSI: {0}% of basic and housing comes off, or {1}% in the new system.").format(percent[SAUDI][0], percent[SAUDI_NEW][0]),
			no=others,
		),
		box(
			"step", _("Net Pay"),
			_("The company pays its share of GOSI besides: {0}% for a Saudi, {1}% for the others.").format(percent[SAUDI][1], percent[NON_SAUDI][1]),
			route=["query-report", "KSA Social Insurance"],
		),
		box(
			"ask", _("Salary before the leave?"), field="advance_on_approval", missing=advance_missing(settings, staff),
			yes=str(ADVANCE[settings.advance_on_approval or "By Hand"]),
			no=_("On the payday, with everybody."),
		),
		box("end", _("The Salary Is Paid"), _("On day {0} of the month").format(payday) if payday else _("On the last day of the month"), "payday"),
	]  # fmt: skip


def gosi_missing(settings) -> list:
	x = monthly.readiness()
	component = x["component"]
	return [
		lacks(
			x["groups"].get(""), _("Employees without a nationality: {0}").format(x["groups"].get("")),
			route=["List", "Employee", {"status": "Active", "ksa_nationality_group": ["is", "not set"]}],
		),
		lacks(not x["components"], _("Choose the basic and housing components."), "gosi_components"),
		lacks(not component, _("Choose the salary component of the employee share."), "gosi_component"),
		lacks(
			component and not x["automatic"] and not x["structures"],
			_("{0} is in no active salary structure, so nothing is deducted.").format(_(component or "")), "gosi_deduct",
		),
		lacks(
			x["account_missing"], _("{0} has no account for: {1}").format(_(component or ""), some(x["account_missing"])),
			route=["Form", "Salary Component", component],
		),
	]  # fmt: skip


def advance_missing(settings, staff) -> list:
	"""What Pay Salary in Advance refuses to work without. Only the companies that have employees count, and the
	accounts of the salaries besides the ones of the companies."""
	companies = {e.company for e in staff if e.company}
	payable = "default_payroll_payable_account"
	accounts = {c.name: c[payable] for c in frappe.get_all("Company", filters={payable: ("is", "set")}, fields=["name", payable])}
	without = companies - set(accounts)
	used = {accounts[c] for c in companies - without} | advance.salary_accounts([e.name for e in staff])
	wrong = advance.wrong_payable_accounts(list(used))
	if wanted := advance.payable_account_type():
		wrong_type = _("Whole month: the {0} of {1} must be {2}.").format(_("Account Type"), some(wrong), _(wanted))
	else:
		wrong_type = _("Whole month: the {0} of {1} must be empty.").format(_("Account Type"), some(wrong))
	out = [
		lacks(
			without, _("Whole month: choose the Default Payroll Payable Account of {0}.").format(some(without)),
			route=["Form", "Company", min(without)] if without else None,
		),
		lacks(wrong, wrong_type, route=["Form", "Account", wrong[0]] if wrong else None),
	]  # fmt: skip
	for field in ("advance_earning_component", "advance_recovery_component"):
		component = settings.get(field)
		if not component:
			out.append(lacks(True, _("Leave days only: choose the two salary components."), field))
			break
		without = companies & set(monthly.companies_without_account(component))
		out.append(
			lacks(
				without, _("Leave days only: {0} has no account for {1}.").format(_(component), some(without)),
				route=["Form", "Salary Component", component],
			)
		)
	return out  # fmt: skip


def tickets() -> list:
	policies = frappe.get_all(
		POLICY,
		filters={"disabled": 0},
		fields=["name", "cycle_years", "validity_months", "requires_leave", "allow_cash_in_lieu"],
		order_by="name",
	)
	cycles = {(max(cint(p.cycle_years), 1), cint(p.validity_months)) for p in policies}
	when = _("As the policy says, one for each traveller.")
	if len(cycles) == 1:
		years, months = cycles.pop()
		when = (
			_("One a year for each traveller, valid for {0} months.").format(months)
			if years == 1
			else _("One every {0} years for each traveller, valid for {1} months.").format(years, months)
		)
	with_leave = {cint(p.requires_leave) for p in policies}
	request = _("Request Ticket, on an approved annual leave. HR approves the request.")
	if with_leave == {0}:
		request = _("Request Ticket, with or without a leave. HR approves the request.")
	elif len(with_leave) == 2:
		request = _("Request Ticket, on an annual leave when the policy asks for one. HR approves the request.")
	cash = any(p.allow_cash_in_lieu for p in policies)
	return [
		box(
			"step", _(POLICY), some(p.name for p in policies), "tickets_html",
			missing=[lacks(not policies, _("There is no ticket policy yet."), route=["List", POLICY])],
		),
		box("step", _("The Tickets Fall Due"), when, route=["List", "KSA Ticket Entitlement"]),
		box(
			"ask", _("Requested before the last day?"), route=["List", "KSA Ticket Request"],
			yes=request, no=_("The tickets expire."),
		),
		box(
			"step", _("Ticket or Cash") if cash else _("The Ticket Is Booked"),
			_("The company books it, or pays its price with the salary.") if cash else _("The company books it, and HR enters its price."),
			route=["List", "KSA Ticket Request"],
		),
		box("end", _("KSA Ticket Ledger"), _("Every movement, and what is left after it."), route=["query-report", "KSA Ticket Ledger"]),
	]  # fmt: skip


def end_of_service(settings) -> list:
	rule = ksa_law.award_row(settings)
	full = rule[0]["now"] if rule else _("The full award")
	by_reason = award.by_reason(settings)
	if by_reason and any(r.award == "No Award" for r in settings.leaving_reasons):
		full += "\n" + _("Dismissed for cause: nothing")
	return [
		box("step", _("Last Day of Work"), _("HR enters it on the employee, and the reason on the gratuity."), route=["List", "Employee"]),
		box(
			"ask", _("Did the employee resign?"), field="award_when_leaving",
			yes=award.steps_text(settings.award_steps).replace(" · ", "\n") if by_reason else _("The full award, whatever the reason for leaving"),
			no=full,
			missing=[lacks(not settings.gratuity_rule, _("Choose the gratuity rule, or create the Saudi one."), "gratuity_rule")],
		),
		box(
			"step", _("Unused Annual Leave"), _("The balance × the monthly wage ÷ {0} (Article 111)").format(cint(settings.wage_days_in_month) or 30),
			"leave_payout_component",
			missing=[lacks(not settings.leave_payout_component, _("Choose the salary component of the leave payout."), "leave_payout_component")],
		),
		box("step", _("Return Ticket"), _("For non-Saudis: who pays it follows the reason for leaving (Article 40)."), route=["List", "KSA Return Ticket Decision"]),
		box("step", _("The Employee's Balances"), _("The gratuity shows the advances, the custody and the rest of the account, and settles them with the award."), route=["List", "Gratuity"]),
		box("end", _("Final Pay"), _("The last salary, the award and the unused leave, less what the employee owes. By a Payment Entry, or with the salary slip.")),
	]  # fmt: skip


def alerts(settings) -> list:
	days = (
		(_("Contract"), settings.contract_alert_days), (_("Probation"), settings.probation_alert_days), (_("Iqama"), settings.iqama_alert_days),
		(_("Work Permit"), settings.work_permit_alert_days), (_("Medical Insurance"), settings.medical_alert_days), (_("Passport"), settings.passport_alert_days),
	)  # fmt: skip
	by_email = settings.contract_alert_email or settings.residency_alert_email
	return [
		box("step", _("Every Night"), _("The app reads the end dates of the contracts, the Iqamas and the other documents."), "contract_alert_days"),
		box(
			"ask", _("Does a date end soon?"), field="iqama_alert_days",
			yes=_("Days before the end: {0}").format("\n" + " · ".join(f"{label} {cint(n)}" for label, n in days if cint(n))),
			no=_("Nothing is sent."),
		),
		box(
			"step", _("An Alert to Every HR Manager"), _("Inside the system, and by email") if by_email else _("Inside the system"), "email_html",
			missing=[lacks(by_email and not mail.can_send(), _("No account sends email yet."), "alert_email_account")],
		),
		box("end", _("The Renewal"), _("Renew the contract or the document, and the alerts stop."), route=["List", "KSA Document Renewal"]),
	]  # fmt: skip
