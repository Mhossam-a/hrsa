# Copyright (c) 2026
# For license information, please see license.txt
"""
EOSB Provision Balance
Per employee at a given date:
  - amount due now (end of service + leave), calculated like EOSB Provision
  - booked in the last submitted provision (including the opening one)      [Show Booked Amounts]
  - not booked yet = due - booked                                           [Show Booked Amounts]
  - balance of the provision accounts in the GL, per employee and in total  [Show GL]
Employees who left or have a Relieving Date appear with their booked balance only (waiting for the settlement).
Both accounting parts can be switched off for a pure calculation report.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

from ksa_leave_tickets.ksa_end_of_service import calculation as calc


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.company:
		frappe.throw(_("Select a company"))
	as_of = getdate(filters.as_of_date or nowdate())

	settings = calc.get_settings()
	rule = calc.load_rule(settings.gratuity_rule, settings)
	live_rows, skipped, rule, settings = calc.compute_employees(
		filters.company, as_of, filters.department, filters.employee, settings, rule, with_accounts=False
	)
	live = {r.employee: r for r in live_rows}

	# Frappe does not send an unticked (0) filter to the server, so the filters are "Hide ..." (default off):
	# a missing value means show.
	show_booked = not cint(filters.get("hide_booked"))  # booked amounts from the provisions
	show_gl = not cint(filters.get("hide_gl"))  # GL balances and the reconciliation block
	reasons = dict(frappe.flags.get("eosb_skipped_reasons") or {})

	eosb_booked, leave_booked, gl, gl_accounts, booked_total = {}, {}, {}, {}, 0
	if show_booked or show_gl:  # the GL reconciliation compares against the booked total
		booked, leave_booked = calc.get_booked(filters.company, as_of)
		for (emp, _comp), b in booked.items():
			eosb_booked[emp] = eosb_booked.get(emp, 0) + flt(b.required_amount)
		booked_total = flt(
			sum(eosb_booked.values()) + sum(flt(b.get("amount")) for b in leave_booked.values()), 2
		)
	if show_gl:
		provision_accounts = calc.get_provision_accounts(filters.company, settings)
		gl = calc.get_gl_balances(filters.company, as_of, provision_accounts)
		gl_accounts = calc.get_gl_account_balances(filters.company, as_of, provision_accounts)

	# employees outside the live calculation that still have a booked or GL balance (left / Relieving Date / no salary)
	others = set(gl)
	if show_booked:
		others |= set(eosb_booked) | set(leave_booked)
	else:
		others |= set(skipped)  # employees that could not be calculated, shown with the reason
	others = [e for e in others if e not in live]
	emp_info = {}
	if others or live:
		for e in frappe.get_all(
			"Employee",
			filters={"name": ("in", list(others) + list(live))},
			fields=["name", "employee_name", "department", "status", "date_of_joining", "relieving_date"],
		):
			emp_info[e.name] = e

	data = []
	show = filters.show or "All"
	for emp in list(live) + sorted(others):
		info = emp_info.get(emp) or frappe._dict()
		if filters.department and info.department != filters.department:
			continue
		if filters.employee and emp != filters.employee:
			continue
		r = live.get(emp)
		in_calc = r is not None
		if show == "In Provision" and not in_calc:
			continue
		if show == "Not in Provision" and in_calc:
			continue

		eb = flt(eosb_booked.get(emp), 2) if show_booked else 0
		lb = flt((leave_booked.get(emp) or frappe._dict()).get("amount"), 2) if show_booked else 0
		if in_calc:
			note = ""
		elif not show_booked:
			note = reasons.get(emp) or _("Not calculated")
		elif info.status == "Left" or info.relieving_date:
			note = _("Left / has a Relieving Date: the balance is waiting for the actual settlement")
		elif emp in skipped:
			note = _("No Salary Slip: the balance is unchanged")
		else:
			note = _("Not Active")

		eosb_live = flt(r.allocated_amount, 2) if in_calc else 0
		leave_live = flt(r.total_leave_amount, 2) if in_calc else 0
		data.append(
			{
				"employee": emp,
				"employee_name": info.employee_name,
				"department": info.department,
				"status": info.status,
				"date_of_joining": info.date_of_joining,
				"relieving_date": info.relieving_date,
				"service_text": r.service_text if in_calc else "",
				"number_of_years": r.number_of_years if in_calc else None,
				"last_salary": r.last_salary if in_calc else None,
				"earnings_from": (r.salary_structure_assignment or r.salary_slip) if in_calc else None,
				"eosb_live": eosb_live,
				"eosb_booked": eb,
				"eosb_unbooked": flt(eosb_live - eb, 2) if in_calc else 0,
				"leave_balance": r.leave_balance if in_calc else None,
				"leave_live": leave_live,
				"leave_booked": lb,
				"leave_unbooked": flt(leave_live - lb, 2) if in_calc else 0,
				"total_booked": flt(eb + lb, 2),
				"gl_balance": flt(gl.get(emp), 2),
				"note": note,
			}
		)

	columns = get_columns(show_booked, show_gl)
	gl_total = flt(sum(gl_accounts.values()), 2)
	summary = get_summary(data, gl_total, booked_total, show_booked, show_gl)
	chart = get_chart(data, show_booked)
	message = get_reconciliation(gl_accounts, gl_total, booked_total) if show_gl else None
	return columns, data, message, chart, summary


BOOKED_COLUMNS = (
	"eosb_booked",
	"eosb_unbooked",
	"leave_booked",
	"leave_unbooked",
	"total_booked",
)
GL_COLUMNS = ("gl_balance",)


def get_columns(show_booked=True, show_gl=True):
	c = lambda fieldname, label, fieldtype="Data", options=None, width=120: {  # noqa: E731
		"fieldname": fieldname, "label": label, "fieldtype": fieldtype, "options": options, "width": width
	}
	columns = [
		c("employee", _("Employee"), "Link", "Employee", 120),
		c("employee_name", _("Employee Name"), "Data", None, 170),
		c("department", _("Department"), "Link", "Department", 150),
		c("status", _("Status"), "Data", None, 80),
		c("date_of_joining", _("Date of Joining"), "Date", None, 105),
		c("relieving_date", _("Relieving Date"), "Date", None, 105),
		c("service_text", _("Service Period"), "Data", None, 160),
		c("number_of_years", _("Years"), "Float", None, 80),
		c("last_salary", _("Salary"), "Currency", None, 110),
		c("earnings_from", _("Salary From"), "Data", None, 170),
		c("eosb_live", _("EOSB Due"), "Currency", None, 120),
		c("eosb_booked", _("EOSB Booked"), "Currency", None, 120),
		c("eosb_unbooked", _("EOSB Not Booked Yet"), "Currency", None, 130),
		c("leave_balance", _("Leave Days"), "Float", None, 90),
		c("leave_live", _("Leave Due"), "Currency", None, 110),
		c("leave_booked", _("Leave Booked"), "Currency", None, 110),
		c("leave_unbooked", _("Leave Not Booked Yet"), "Currency", None, 130),
		c("total_booked", _("Total Booked"), "Currency", None, 120),
		c("gl_balance", _("GL Balance (Employee)"), "Currency", None, 140),
		c("note", _("Note"), "Data", None, 260),
	]
	hidden = (() if show_booked else BOOKED_COLUMNS) + (() if show_gl else GL_COLUMNS)
	return [x for x in columns if x["fieldname"] not in hidden]


def get_reconciliation(gl_accounts, gl_total, booked_total):
	"""Account-level check: balance of the provision accounts in the GL (old grouped balance + the app's
	movements) against what the app has booked for all employees (whole company, whatever the filters)."""
	diff = flt(gl_total - booked_total, 2)
	rows = "".join(
		f"<tr><td>{frappe.utils.escape_html(acc)}</td><td style='text-align:end'>{bal:,.2f}</td></tr>"
		for acc, bal in sorted(gl_accounts.items())
	)
	color = "green" if not diff else "orange"
	return (
		"<div style='margin-bottom:12px'>"
		f"<b>{_('Reconciliation with the GL (account level, whole company)')}</b>"
		f"<table class='table table-bordered' style='max-width:720px;margin:6px 0'>{rows}"
		f"<tr><td><b>{_('Total GL balance')}</b></td><td style='text-align:end'><b>{gl_total:,.2f}</b></td></tr>"
		f"<tr><td><b>{_('Total booked in the app')}</b></td><td style='text-align:end'><b>{booked_total:,.2f}</b></td></tr>"
		f"<tr><td><b>{_('Difference (GL − booked)')}</b></td>"
		f"<td style='text-align:end;color:{color}'><b>{diff:,.2f}</b></td></tr></table>"
		f"<span class='text-muted'>{_('If the difference has been constant since the opening provision, it is the opening difference (old balance − sum of employee opening amounts) and can be closed with one adjustment entry.')}</span>"
		"</div>"
	)


def get_summary(data, gl_total=0, booked_total=0, show_booked=True, show_gl=True):
	s = lambda f: flt(sum(flt(d.get(f)) for d in data), 2)  # noqa: E731
	card = lambda value, label, indicator: {  # noqa: E731
		"value": value, "label": label, "datatype": "Currency", "indicator": indicator
	}
	cards = [card(s("eosb_live") + s("leave_live"), _("Liability due (end of service + leave)"), "Blue")]
	if show_booked:
		cards.append(card(s("total_booked"), _("Booked in provisions"), "Green"))
		cards.append(card(s("eosb_unbooked") + s("leave_unbooked"), _("Not booked yet"), "Orange"))
	if show_gl:
		diff = flt(gl_total - booked_total, 2)
		cards.append(card(gl_total, _("GL balance (provision accounts)"), "Gray"))
		cards.append(card(diff, _("GL difference from booked"), "Red" if diff else "Green"))
	if not show_booked and not show_gl:
		cards.append(card(s("eosb_live"), _("EOSB Due"), "Gray"))
		cards.append(card(s("leave_live"), _("Leave Due"), "Gray"))
	return cards


def get_chart(data, show_booked=True):
	by_dept = {}
	for d in data:
		k = d.get("department") or _("No department")
		value = d.get("total_booked") if show_booked else flt(d.get("eosb_live")) + flt(d.get("leave_live"))
		by_dept[k] = by_dept.get(k, 0) + flt(value)
	labels = sorted(by_dept)
	name = _("Total Booked") if show_booked else _("Liability due (end of service + leave)")
	return {
		"data": {"labels": labels, "datasets": [{"name": name, "values": [flt(by_dept[k], 2) for k in labels]}]},
		"type": "bar",
	}
