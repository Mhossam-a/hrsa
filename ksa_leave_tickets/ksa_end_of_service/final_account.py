"""The employee's account with the company, settled with the end-of-service award.

The balances come from the ledger: every entry that names the employee as its party. So an advance or a
custody booked with a Journal Entry counts, and not only the Employee Advance documents. HR sees each one on
the Gratuity, and decides how much of it to settle. The Gratuity books it with the award:

* Payment Entry: what the employee owes comes off the award, what the company owes is added, and the rest is
  the amount to pay.
* Salary Slip: the award, the debts and the credits are lines of the last salary slip, so a debt can also be
  taken from the last salary. Two pass-through components carry the balances, and the entry of the Gratuity
  moves each amount from the account of its component to the employee's own balance.

Labor Law Article 88: the employer may take a debt that is due because of the work from what it pays.
"""

import frappe
from frappe import _
from frappe.permissions import update_permission_property
from frappe.query_builder.functions import Sum
from frappe.utils import cint, flt, fmt_money, get_link_to_form

SETTINGS = "KSA HR Settings"
BY_EMPLOYEE, TO_EMPLOYEE = "By the Employee", "To the Employee"
PAYMENT_ENTRY, SALARY_SLIP = "Payment Entry", "Salary Slip"
DEBTS, CREDITS = "debts_component", "credits_component"


# ------------------------------------------------------------------------------------ the balances


def balances(employee, company) -> list:
	"""One row for each Employee Advance still open, and one for what is left on each account."""
	currency = frappe.get_cached_value("Company", company, "default_currency")
	advances, foreign = open_advances(employee, company, currency)
	loans = loan_accounts(employee, company)
	rows = []
	for acc in ledger(employee, company):
		left = flt(acc.balance, 2)
		why = None
		if acc.account_currency != currency or acc.account in foreign:
			why = _("It is in another currency. Settle it with its own payment.")
		elif acc.account in loans:
			why = _("A loan is paid back on the loan itself.")
		elif left < 0 and acc.account_type == "Payable":
			why = _("Pay it from its own document, so that it isn't paid twice.")
		if not why:
			for advance, amount in advances.get(acc.account, ()):
				part = min(amount, left)
				if part > 0:
					rows.append(row(acc, part, why, advance))
					left = flt(left - part, 2)
		if left:
			rows.append(row(acc, left, why))
	return rows


def row(acc, balance, why, advance=None):
	return frappe._dict(
		account=acc.account,
		employee_advance=advance,
		side=BY_EMPLOYEE if balance > 0 else TO_EMPLOYEE,
		balance=abs(balance),
		settle=0,
		not_here=why,
		by_hand=0,
		# filled in for HR: money the employee holds. A debit on a payable account is usually a salary paid
		# before its slip, and paying out a credit is for HR to decide.
		usual=balance > 0 and not why and acc.account_type == "Receivable",
	)


def ledger(employee, company) -> list:
	gl, account = frappe.qb.DocType("GL Entry"), frappe.qb.DocType("Account")
	return (
		frappe.qb.from_(gl)
		.join(account)
		.on(account.name == gl.account)
		.select(gl.account, account.account_type, account.account_currency, Sum(gl.debit - gl.credit).as_("balance"))
		.where((gl.party_type == "Employee") & (gl.party == employee) & (gl.company == company) & (gl.is_cancelled == 0))
		.groupby(gl.account, account.account_type, account.account_currency)
		.orderby(gl.account)
	).run(as_dict=True)


def open_advances(employee, company, currency):
	"""{account: [(advance, what is not claimed or returned yet)]}, and the accounts of advances in another currency."""
	found, foreign = {}, set()
	for a in frappe.get_all(
		"Employee Advance",
		filters={"employee": employee, "company": company, "docstatus": 1},
		fields=["name", "advance_account", "currency", "paid_amount", "claimed_amount", "return_amount"],
		order_by="posting_date, name",
	):
		left = flt(flt(a.paid_amount) - flt(a.claimed_amount) - flt(a.return_amount), 2)
		if left <= 0:
			continue
		if a.currency != currency:
			foreign.add(a.advance_account)
		found.setdefault(a.advance_account, []).append((a.name, left))
	return found, foreign


def loan_accounts(employee, company) -> set:
	if not frappe.db.exists("DocType", "Loan"):
		return set()
	filters = {"applicant_type": "Employee", "applicant": employee, "company": company, "docstatus": 1}
	return set(frappe.get_all("Loan", filters=filters, pluck="loan_account"))


def fill(rows, award, written=None) -> list:
	"""How much of each balance to settle: what HR wrote, and the usual debts up to what there is to pay."""
	written = written or {}
	for r in rows:
		if _key(r) in written and not r.not_here:
			r.settle, r.by_hand = flt(written[_key(r)], 2), 1
	added, deducted, _owed = totals(rows)
	left = flt(award) + added - deducted
	for r in rows:
		if r.pop("usual") and not r.by_hand:
			r.settle = max(min(r.balance, flt(left, 2)), 0)
			left -= r.settle
	return rows


def totals(rows):
	"""(added to the award, deducted from it, what the employee still owes after it)"""
	added = sum(flt(r.settle) for r in rows if r.side == TO_EMPLOYEE)
	deducted = sum(flt(r.settle) for r in rows if r.side == BY_EMPLOYEE)
	owed = sum(flt(r.balance) - flt(r.settle) for r in rows if r.side == BY_EMPLOYEE)
	return flt(added, 2), flt(deducted, 2), flt(owed, 2)


def _key(r):
	return r.account, r.employee_advance or None, r.side


# ------------------------------------------------------------------------------------ on the Gratuity


def settle(doc, award):
	"""Reads the balances again, keeps what HR wrote, and returns the amount to pay."""
	written = {_key(r): r.settle for r in doc.ksa_account_rows if cint(r.by_hand)}
	rows = fill(balances(doc.employee, doc.company), award, written)
	doc.set("ksa_account_rows", rows)
	added, deducted, owed = totals(rows)
	net = flt(award + added - deducted, 2)
	doc.ksa_award_total, doc.ksa_added, doc.ksa_deducted, doc.ksa_still_owed = award, added, deducted, owed
	doc.ksa_net_pay, doc.ksa_from_salary = max(net, 0), max(-net, 0)
	doc.ksa_pay_by = SALARY_SLIP if doc.pay_via_salary_slip else PAYMENT_ENTRY
	if doc.pay_via_salary_slip and not doc.payroll_date:
		doc.payroll_date = frappe.db.get_value("Employee", doc.employee, "relieving_date")
	return doc.ksa_net_pay


def validate(doc):
	for r in doc.ksa_account_rows:
		if flt(r.settle) < 0 or flt(r.settle, 2) > flt(r.balance, 2):
			frappe.throw(
				_("{0}: the balance is {1}, so {2} can't be settled.").format(
					frappe.bold(r.employee_advance or r.account), money(r.balance), money(r.settle)
				),
				title=_("More Than the Balance"),
			)
	if doc.ksa_from_salary and not doc.pay_via_salary_slip:
		frappe.throw(
			_(
				"{0} is deducted, and there is only {1} to pay. Lower the amounts in Settle Now, or choose the Salary Slip to take the rest from the last salary."
			).format(money(doc.ksa_deducted), money(flt(doc.ksa_award_total) + flt(doc.ksa_added))),
			title=_("More Than the Award"),
		)


def before_submit(doc):
	"""What is submitted is what HR saw. The ledger may have moved since the last save."""
	seen = doc.get_doc_before_save()
	if seen and any(flt(seen.get(f), 2) != flt(doc.get(f), 2) for f in ("ksa_added", "ksa_deducted")):
		frappe.throw(
			_("The employee's balances are not what they were when this was saved. Save it, look at them, and submit again."),
			title=_("The Balances Have Changed"),
		)


def settled(doc) -> list:
	return [r for r in doc.ksa_account_rows if flt(r.settle)]


def gl_entries(doc) -> list:
	"""The settled balances, each on the employee's own name."""
	lines = []
	if doc.pay_via_salary_slip:
		for field, amount, side in ((DEBTS, doc.ksa_deducted, "debit"), (CREDITS, doc.ksa_added, "credit")):
			if flt(amount):
				lines.append(line(doc, component_account(doc, field), side, amount, against=doc.employee))
	for r in settled(doc):
		side = "credit" if r.side == BY_EMPLOYEE else "debit"
		against = doc.employee if doc.pay_via_salary_slip else doc.payable_account
		extra = {"party_type": "Employee", "party": doc.employee}
		if r.employee_advance:  # the advance itself is marked as returned
			extra.update(advance_voucher_type="Employee Advance", advance_voucher_no=r.employee_advance)
		lines.append(line(doc, r.account, side, r.settle, against, **extra))
	return lines


def line(doc, account, side, amount, against, **extra):
	return doc.get_gl_dict(
		{
			"account": account,
			side: flt(amount),
			f"{side}_in_account_currency": flt(amount),
			"against": against,
			"cost_center": doc.cost_center or frappe.get_cached_value("Company", doc.company, "cost_center"),
			"remarks": _("The employee's balance, settled with the end-of-service award {0}").format(doc.name),
			**extra,
		},
		item=doc,
	)


# ------------------------------------------------------------------------------------ the salary slip


def component(field):
	name = frappe.db.get_single_value(SETTINGS, field)
	if not name:
		frappe.throw(
			_("Choose {0} in KSA HR Settings, End of Service tab.").format(
				frappe.bold(_(frappe.get_meta(SETTINGS).get_label(field)))
			)
		)
	return name


def component_account(doc, field):
	"""The amount only passes through this account: payroll books one side and the Gratuity the other. So a
	component without an account gets the one the balance is on."""
	name = component(field)
	found = frappe.db.get_value("Salary Component Account", {"parent": name, "company": doc.company}, "account")
	side = BY_EMPLOYEE if field == DEBTS else TO_EMPLOYEE
	account = found or next(r.account for r in settled(doc) if r.side == side)
	kind = frappe.get_cached_value("Account", account, "account_type")
	if kind in ("Receivable", "Payable") and cint(
		frappe.db.get_single_value("Payroll Settings", "process_payroll_accounting_entry_based_on_employee")
	):
		frappe.throw(
			_(
				"Payroll books the salaries employee by employee here, and then it can't use the {0} account {1}. Open {2} and give it an account without a type, such as a clearing account."
			).format(_(kind), frappe.bold(account), get_link_to_form("Salary Component", name, _(name))),
			title=_("Account of the Salary Component"),
		)
	if not found:
		master = frappe.get_doc("Salary Component", name)
		master.append("accounts", {"company": doc.company, "account": account})
		master.save(ignore_permissions=True)
	return account


def make_additional_salaries(doc):
	parts = [(doc.salary_component, doc.ksa_award_total)]
	parts += [(component(field), amount) for field, amount in ((DEBTS, doc.ksa_deducted), (CREDITS, doc.ksa_added)) if flt(amount)]
	for name, amount in parts:
		if not flt(amount):
			continue
		salary = frappe.get_doc(
			{
				"doctype": "Additional Salary",
				"employee": doc.employee,
				"company": doc.company,
				"salary_component": name,
				"amount": amount,
				"currency": frappe.get_cached_value("Company", doc.company, "default_currency"),
				"payroll_date": doc.payroll_date,
				"overwrite_salary_structure_amount": 0,
				"ref_doctype": doc.doctype,
				"ref_docname": doc.name,
			}
		)
		salary.flags.ignore_permissions = True
		salary.insert()
		salary.submit()


def cancel_additional_salaries(doc):
	filters = {"ref_doctype": doc.doctype, "ref_docname": doc.name, "docstatus": 1}
	for name in frappe.get_all("Additional Salary", filters=filters, pluck="name"):
		salary = frappe.get_doc("Additional Salary", name)
		salary.flags.ignore_permissions = True
		salary.cancel()


def money(value):
	return fmt_money(flt(value), 2, frappe.db.get_default("currency"))


# ------------------------------------------------------------------------------------ the screen


@frappe.whitelist()
def get(employee: str, award: float = 0) -> dict:
	"""For the Gratuity form, as soon as the employee is chosen: the balances, and what is left to do."""
	frappe.has_permission("Gratuity", "write", throw=True)
	frappe.has_permission("Employee", "read", employee, throw=True)
	company = frappe.db.get_value("Employee", employee, "company")
	return {"rows": fill(balances(employee, company), flt(award)), "checks": checks(employee)}


def checks(employee) -> list:
	"""What else ends the service: is it done, and where to do it."""
	emp = frappe.db.get_value("Employee", employee, ["relieving_date", "ksa_nationality_group"], as_dict=True)
	on_employee = ["Form", "Employee", employee]
	found = [
		check(
			emp.relieving_date,
			_("Last day of work: {0}").format(frappe.format(emp.relieving_date, "Date")),
			_("The Relieving Date is not on the employee yet, so the award can't be calculated."),
			on_employee,
			needed=True,
		)
	]
	slip = frappe.db.get_value("Salary Slip", {"employee": employee, "docstatus": 1}, "name", order_by="end_date desc")
	found.append(
		check(
			slip,
			_("The wage is read from the last salary slip: {0}").format(slip),
			_("There is no submitted salary slip. The wage of the award is read from the last one."),
			["Form", "Salary Slip", slip] if slip else ["List", "Salary Slip"],
			needed=True,
		)
	)
	found.append(document(employee, "KSA Leave Settlement", _("The unused leave is settled: {0}"), _("The unused annual leave is not settled yet.")))
	if emp.ksa_nationality_group != "Saudi":
		found.append(document(employee, "KSA Return Ticket Decision", _("The return ticket is decided: {0}"), _("The return ticket is not decided yet.")))
	if not any(cint(p.submit) for p in frappe.get_meta("Gratuity").permissions):
		found.append(
			check(0, "", _("No role may submit the gratuity yet: HRMS leaves it closed. Press here to open it for the HR Manager."), ["Allow"])
		)
	assets = frappe.get_all("Asset", filters={"custodian": employee, "docstatus": 1, "status": ("not in", ("Sold", "Scrapped"))}, pluck="name")
	if assets:
		found.append(
			check(0, "", _("Assets still with the employee: {0}").format(len(assets)), ["List", "Asset", {"custodian": employee}])
		)
	return found


@frappe.whitelist(methods=["POST"])
def allow_submit():
	"""HRMS gives no role Submit on the Gratuity, so an award could be written and never finished."""
	frappe.only_for("System Manager")
	for right in ("submit", "cancel"):
		update_permission_property("Gratuity", "HR Manager", 0, right, 1)


def document(employee, doctype, done, missing):
	name = frappe.db.get_value(doctype, {"employee": employee, "docstatus": 1}, "name")
	draft = name or frappe.db.get_value(doctype, {"employee": employee, "docstatus": 0}, "name")
	route = ["Form", doctype, draft] if draft else ["New", doctype, {"employee": employee}]
	return check(name, done.format(name), missing, route)


def check(done, yes, no, route, needed=False):
	"""``needed``: the award can't be calculated without it."""
	return {"done": bool(done), "text": yes if done else no, "route": route, "needed": needed}
