"""An employee's contract: the one screen for the dates, salary, annual leave and the other leaves,
tickets for the family, shift and holidays. Submitting creates or updates the usual HRMS records;
cancelling undoes that. The work is in ``ksa_leave_tickets.contracts``."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, add_months, add_years, cint, get_first_day, getdate, today

from ksa_leave_tickets.accrual.engine import to_entitlement
from ksa_leave_tickets.contracts import (
	ALONE,
	CHANGE,
	FAMILY,
	FIXED,
	NEW,
	OPEN,
	RENEWAL,
	document,
	same_length_after,
)
from ksa_leave_tickets.contracts import current as now
from ksa_leave_tickets.contracts.apply import apply, undo
from ksa_leave_tickets.contracts.daily import refresh, status_of
from ksa_leave_tickets.contracts.plan import build, day, days_text, needs_tax_slab
from ksa_leave_tickets.contracts.salary import breakdown, rows_for
from ksa_leave_tickets.insurance import GCC, SAUDI
from ksa_leave_tickets.leaves import policy
from ksa_leave_tickets.offers.document import offer_of, to_contract
from ksa_leave_tickets.residency import IQAMA
from ksa_leave_tickets.residency.documents import check_dates

NEW_HIRE_DAYS = 90
AMOUNT_FIELDS = ("amount_field", "amount_name", "amount", "paid_as")


class KSAEmploymentContract(Document):
	def validate(self):
		if self.docstatus == 0:
			self.set_employee()
			self.follow_previous()
			self.effective_from = self.effective_from or self.start_date
			self.drop_unused()
		self.validate_dates()
		document.check_printed(self)
		self.status = status_of(self)

	def before_update_after_submit(self):
		document.check_printed(self)
		document.keep_the_signed_one(self)

	def before_submit(self):
		self.name_on_the_slip()  # the structure may be corrected after the draft was saved
		apply(self)
		if self.contract_action != NEW:
			frappe.msgprint(_("Contract {0} is replaced from {1}.").format(self.previous_contract, day(self.effective_from)), alert=True)

	def on_submit(self):
		if self.previous_contract:
			refresh(self.previous_contract)

	def before_cancel(self):
		after = now.next_contract(self.name)
		if after:
			frappe.throw(_("Contract {0} renews or changes this one. Cancel it first.").format(after.name))
		undo(self)
		self.status = "Cancelled"

	def on_cancel(self):
		if self.previous_contract:
			refresh(self.previous_contract)

	# ------------------------------------------------------------------------------------ checks

	def set_employee(self):
		"""Always from the employee, so an import or an old draft never carries another company."""
		emp = frappe.db.get_value(
			"Employee",
			self.employee,
			["employee_name", "company", "department", "designation", "date_of_joining", "ksa_nationality_group as nationality_group"],
			as_dict=True,
		)
		self.update(emp or {})

	def follow_previous(self):
		previous = now.latest_contract(self.employee, exclude=self.name)
		if self.contract_action != NEW:
			self.job_offer = None
		if self.contract_action == NEW or not previous:
			self.previous_contract = None
			self.first_contract_start = self.first_contract_start or self.start_date
			return
		self.previous_contract = previous.name
		self.first_contract_start = previous.first_contract_start or previous.start_date
		self.renewal_no = cint(previous.renewal_no) + (1 if self.contract_action == RENEWAL else 0)
		if self.contract_action == CHANGE:
			self.start_date = previous.start_date  # the same contract, with other terms from a date

	def drop_unused(self):
		"""Hidden fields must not keep a value the reader can't see, nor a copy what the original did."""
		self.changes = []
		self.waiting_from = self.end_alert_on = self.probation_alert_on = self.leaves_alert_on = None
		self.id_number = (self.id_number or "").strip() or None
		if self.nationality_group in (SAUDI, GCC) or (self.id_number or "").startswith("1"):
			self.iqama_expiry = None
		if self.contract_type == OPEN:
			self.end_date = None
		if self.tickets_for != FAMILY:
			self.family = []
		if self.tickets_for not in (FAMILY, ALONE):
			self.ticket_policy = self.ticket_destination = None
		if not self.shift_type:
			self.shift_location = None
		if self.salary_structure:
			self.currency = frappe.get_cached_value("Salary Structure", self.salary_structure, "currency")
			self.needs_tax_slab = cint(needs_tax_slab(self.salary_structure))
			self.list_amounts()
		else:
			self.salary_amounts = []
			self.base = self.variable = self.needs_tax_slab = 0
		if not self.needs_tax_slab:
			self.income_tax_slab = None

	def list_amounts(self):
		"""The rows this salary structure needs. The basic and the variable have fields of their own too,
		for the imports, the lists and the reports: what is typed in the table is written there."""
		amounts = now.amounts_in(self, now.assignment_on(self.employee, self.effective_from or today()))
		self.set("salary_amounts", rows_for(self.salary_structure, {"base": self.base, "variable": self.variable, **amounts}))

	def name_on_the_slip(self):
		values = {r.amount_field: r.amount for r in self.salary_amounts}
		names = {r["amount_field"]: r["paid_as"] for r in rows_for(self.salary_structure, values)}
		for row in self.salary_amounts:
			row.paid_as = names.get(row.amount_field, row.paid_as)

	def validate_dates(self):
		check_dates([(_(IQAMA), self.iqama_expiry)])
		self.probation_end = (
			add_days(self.start_date, cint(self.probation_days) - 1) if cint(self.probation_days) and self.start_date else None
		)
		if not self.start_date:
			return  # the field is mandatory; Frappe says so
		start, on = getdate(self.start_date), getdate(self.effective_from)
		if self.contract_type == FIXED:
			if not self.end_date:
				frappe.throw(_("Enter the end date of the contract, or choose Open-Ended."))
			if getdate(self.end_date) <= start:
				frappe.throw(_("The contract must end after it starts."))
			if on > getdate(self.end_date):
				frappe.throw(_("Apply From must be inside the contract."))
		if on < start:
			frappe.throw(_("Apply From must be inside the contract."))
		if self.first_contract_start and getdate(self.first_contract_start) > start:
			frappe.throw(_("First Contract Started On can't be after the start of this contract."))


# ------------------------------------------------------------------------------------- the form


def _can_prepare(employee):
	frappe.has_permission("KSA Employment Contract", "create", throw=True)
	frappe.has_permission("Employee", "read", employee, throw=True)


@frappe.whitelist()
def prefill(employee: str, contract_action: str | None = None):
	"""Values for a new contract: what the employee has now, with the dates of a new contract, a
	renewal or a change of terms."""
	_can_prepare(employee)
	emp = frappe.get_doc("Employee", employee)
	last = now.latest_contract(employee)
	on_today = getdate(today())
	has_salary = bool(now.assignment_on(employee, on_today))
	out = {
		"employee_name": emp.employee_name,
		"company": emp.company,
		"department": emp.department,
		"designation": emp.designation,
		"date_of_joining": emp.date_of_joining,
		"contract_action": NEW,
		"contract_type": FIXED,
		"previous_contract": None,
		"first_contract_start": emp.date_of_joining,
		"renewal_no": 0,
		"probation_days": 0,
		"notice_days": cint(emp.notice_number_of_days),
	}
	if last:
		action = contract_action if contract_action in (RENEWAL, CHANGE) else (RENEWAL if last.end_date else CHANGE)
		if action == RENEWAL and not last.end_date:
			action = CHANGE
		out.update(
			contract_action=action,
			previous_contract=last.name,
			contract_type=last.contract_type,
			first_contract_start=last.first_contract_start or last.start_date,
			renewal_no=cint(last.renewal_no) + (action == RENEWAL),
			notice_days=cint(last.notice_days) or cint(emp.notice_number_of_days),
		)
		if action == RENEWAL:
			start = getdate(add_days(last.end_date, 1))
			out.update(start_date=start, end_date=same_length_after(last.start_date, last.end_date, start), effective_from=start)
		else:
			# a new salary normally starts with a month
			next_month = getdate(add_months(get_first_day(on_today), 1))
			on = max(next_month, getdate(add_days(last.effective_from, 1)))
			if last.end_date:
				on = min(on, getdate(last.end_date))
			out.update(start_date=last.start_date, end_date=last.end_date, effective_from=on, probation_days=cint(last.probation_days))
	else:
		joined = getdate(emp.date_of_joining)
		if joined >= getdate(add_days(on_today, -NEW_HIRE_DAYS)):
			ends = getdate(emp.contract_end_date) if emp.contract_end_date else None
			out.update(
				start_date=joined,
				end_date=ends or getdate(add_days(add_years(joined, 1), -1)),
				effective_from=on_today if has_salary and joined < on_today else joined,
			)
		else:  # hired long ago: HR types the dates of the contract that is running
			out.update(start_date=None, end_date=emp.contract_end_date, effective_from=on_today)
	out.update(now.terms_on(employee, out["effective_from"]))
	out.update(document.starting_values(emp.company, last and last.name))
	out["job_offer"] = None
	if not last and (offer := offer_of(emp)):
		to_contract(offer, out, emp)
	# an employee who already has a salary is not changed back to the start of an old contract
	out["__keep_today"] = int(has_salary and not last)
	return out


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def holiday_lists(doctype, txt, searchfield, start, page_len, filters):
	"""Names only, for whoever prepares contracts without access to the holiday lists (ERPNext 15)."""
	frappe.has_permission("KSA Employment Contract", "create", throw=True)
	return frappe.get_all(
		"Holiday List",
		filters={"name": ("like", f"%{txt}%")},
		fields=["name", "from_date", "to_date"],
		order_by="from_date desc, name",
		limit_start=start,
		limit_page_length=page_len,
		as_list=True,
	)


def on_screen(values):
	"""The draft as it is on the screen, saved or not, with what saving it would fill."""
	values = frappe.parse_json(values)
	_can_prepare(values.get("employee"))
	doc = frappe.get_doc({**values, "doctype": "KSA Employment Contract"})
	doc.docstatus = 0
	if doc.employee and doc.start_date:
		doc.set_employee()
		doc.follow_previous()
		doc.effective_from = doc.effective_from or doc.start_date
		doc.drop_unused()
	return doc


@frappe.whitelist()
def preview(doc: str | dict):
	"""What the contract on the screen would change, before it is saved or submitted."""
	doc = on_screen(doc)
	if not doc.employee or not doc.start_date:
		return {"rows": [], "problems": [], "notes": [], "amounts": None, "salary": None}
	plan = build(doc)
	return {
		"rows": [
			{"item": r.item, "old": r.old, "new": r.new, "from_date": day(r.from_date), "action": r.action} for r in plan.rows
		],
		"problems": plan.problems,
		"notes": plan.notes,
		"amounts": [{f: r.get(f) for f in AMOUNT_FIELDS} for r in doc.salary_amounts],
		"salary": breakdown(doc) if doc.salary_structure else None,
	}


@frappe.whitelist()
def result(name: str):
	"""The changes a submitted or cancelled contract made, with where each document stands today."""
	doc = frappe.get_doc("KSA Employment Contract", name)
	doc.check_permission("read")
	rows = []
	for r in doc.changes:
		docstatus = None
		if r.reference_name and r.reference_doctype != "Employee":
			docstatus = frappe.db.get_value(r.reference_doctype, r.reference_name, "docstatus")
			docstatus = "deleted" if docstatus is None else docstatus
		rows.append(
			{
				"item": r.item,
				"old": r.old_text,
				"new": r.new_text,
				"from_date": day(r.from_date),
				"result": r.result,
				"reference_doctype": r.reference_doctype,
				"reference_name": r.reference_name,
				"docstatus": docstatus,
			}
		)
	after = now.next_contract(name)
	doc.name_on_the_slip()  # as the structure is today
	return {
		"rows": rows,
		"next": after and after.name,
		"amounts": [{f: r.get(f) for f in AMOUNT_FIELDS} for r in doc.salary_amounts],
		"salary": breakdown(doc) if doc.salary_structure else None,
	}


@frappe.whitelist()
def print_state(doc: str | dict):
	"""What the printed contract still needs, for the draft on the screen or for a submitted contract."""
	doc = _for_print(doc)
	return document.state(doc) if doc.employee and doc.start_date else None


@frappe.whitelist()
def fill_in(doc: str | dict, values: str | dict):
	"""From the dialog of what is missing: ``values`` by the DocType they belong to."""
	document.fill(_for_print(doc, "write"), frappe.parse_json(values))


def _for_print(values, ptype="read"):
	values = frappe.parse_json(values)
	if cint(values.get("docstatus")) == 0:
		return on_screen(values)
	doc = frappe.get_doc("KSA Employment Contract", values.get("name"))
	doc.check_permission(ptype)
	return doc


@frappe.whitelist()
def terms_to_add():
	"""The terms saved in the settings, for whoever prepares a contract."""
	frappe.has_permission("KSA Employment Contract", "create", throw=True)
	return [document.term(r) for r in document.saved_terms()]


@frappe.whitelist()
def leave_days(category: str):
	frappe.has_permission("KSA Leave Category", "read", category, throw=True)
	return days_text(to_entitlement(frappe.get_cached_doc("KSA Leave Category", category), today()))


@frappe.whitelist()
def leaves_in(leave_policy: str):
	"""What the policy on the screen gives: each leave, its days and its pay."""
	frappe.has_permission("KSA Employment Contract", "read", throw=True)
	return policy.describe(leave_policy)


@frappe.whitelist()
def open_for(employee: str):
	"""The Employee form's button: the contract of the employee, if there is one."""
	frappe.has_permission("KSA Employment Contract", "read", throw=True)
	draft = frappe.db.get_value("KSA Employment Contract", {"employee": employee, "docstatus": 0}, "name")
	last = now.latest_contract(employee)
	return draft or (last and last.name)
