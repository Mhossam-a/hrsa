"""Salary paid in advance with the annual leave (decisions 8 to 10).

Two ways, chosen per month in "What to Pay Early":

* Whole Month: submitting creates a draft Payroll Entry for this one employee and the exact
  calendar month. HR then runs it like any payroll: Create Salary Slips, Submit Salary Slip, Make
  Bank Entry. The company's regular payroll for that month skips the employee.
* Leave Days Only (Labor Law Article 109: the leave is paid in advance): only the leave days of
  this month are paid early. Leave days × monthly wage ÷ days in a month (30) is added to the previous month's
  salary slip and taken back from this month's slip, both as standard Additional Salary. The
  regular payroll still pays this month, minus what was paid early.

Nothing in HRMS payroll is changed; the guards below only stop the cases that would pay twice
or calculate wrong."""

from urllib.parse import urlencode

import frappe
import hrms
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, get_link_to_form, getdate, today

from ksa_leave_tickets.accrual import calc
from ksa_leave_tickets.contracts.current import latest_contract
from ksa_leave_tickets.wages import days_in_month, default_basis, monthly_wage

ACTIVE = ("Draft", "Payroll Entry Created", "Salary Slip Created", "Salary Slip Submitted", "Additional Salary Created")
WHOLE_MONTH = "Whole Month"
LEAVE_DAYS = "Leave Days Only"
SETTINGS = "KSA HR Settings"


class KSALeaveSalaryAdvance(Document):
	def validate(self):
		self.start_date = calc.month_start(getdate(self.payroll_month))
		self.end_date = calc.month_end(self.start_date)
		self.payroll_month = self.start_date
		self.currency = frappe.get_cached_value("Company", self.company, "default_currency")
		self.advance_type = self.advance_type or WHOLE_MONTH
		self.validate_leave()
		self.validate_employee()
		self.validate_no_other_advance()
		if self.advance_type == LEAVE_DAYS:
			self.set_leave_days_amount()
			self.validate_leave_days()
		else:
			self.validate_not_paid()
			self.validate_salary_structure()
			self.validate_payroll_settings()
		if self.docstatus == 0:
			self.status = "Draft"

	def validate_leave(self):
		leave = frappe.db.get_value(
			"Leave Application",
			self.leave_application,
			["employee", "docstatus", "status", "leave_type", "from_date", "to_date"],
			as_dict=True,
		)
		self._leave = leave
		if not leave or leave.employee != self.employee:
			frappe.throw(_("Leave Application {0} belongs to another employee").format(self.leave_application))
		if leave.docstatus != 1 or leave.status != "Approved":
			frappe.throw(_("Leave Application {0} must be approved and submitted first").format(self.leave_application))
		if frappe.db.get_value("Leave Type", leave.leave_type, "is_lwp"):
			frappe.throw(_("{0} is unpaid leave; there is no salary to pay in advance").format(leave.leave_type))
		if not (getdate(leave.from_date) <= self.end_date and getdate(leave.to_date) >= self.start_date):
			frappe.throw(
				_("The leave ({0} to {1}) doesn't touch {2}. Choose a month the leave covers.").format(
					frappe.format(leave.from_date, "Date"),
					frappe.format(leave.to_date, "Date"),
					self.start_date.strftime("%Y-%m"),
				)
			)

	def validate_employee(self):
		emp = frappe.db.get_value("Employee", self.employee, ["status", "relieving_date"], as_dict=True)
		if emp.status != "Active":
			frappe.throw(_("Employee {0} is not active").format(self.employee))
		if emp.relieving_date and getdate(emp.relieving_date) < self.start_date:
			frappe.throw(_("Employee {0} leaves before this month").format(self.employee))

	def validate_not_paid(self):
		slip = frappe.db.get_value(
			"Salary Slip",
			{
				"employee": self.employee,
				"docstatus": ("!=", 2),
				"start_date": ("<=", self.end_date),
				"end_date": (">=", self.start_date),
				"name": ("!=", self.salary_slip or ""),
			},
			"name",
		)
		if slip:
			frappe.throw(_("Salary Slip {0} already covers this month for {1}").format(slip, self.employee))

	def validate_no_other_advance(self):
		other = frappe.db.get_value(
			self.doctype,
			{
				"employee": self.employee,
				"start_date": self.start_date,
				"docstatus": 1,
				"status": ("in", ACTIVE),
				"name": ("!=", self.name),
			},
			"name",
		)
		if other:
			frappe.throw(_("Salary for {0} is already advanced by {1}").format(self.start_date.strftime("%Y-%m"), other))

	# ------------------------------------------------------------------ leave days only

	def set_leave_days_amount(self):
		first = max(getdate(self._leave.from_date), self.start_date)
		last = min(getdate(self._leave.to_date), self.end_date)
		month = days_in_month()
		self.leave_days = min((last - first).days + 1, month)
		if not flt(self.monthly_wage):
			self.monthly_wage = monthly_wage(self.employee, self.start_date, default_basis())[0]
		self.daily_wage = flt(flt(self.monthly_wage) / month, 2)
		self.amount = flt(flt(self.monthly_wage) * flt(self.leave_days) / month, 2)
		self.paid_with_month = calc.add_months(self.start_date, -1)

	def validate_leave_days(self):
		if flt(self.amount) <= 0:
			if not self.salary_on(self.start_date):
				self.no_salary()
			frappe.throw(_("Monthly Wage is 0. Enter the employee's monthly wage."))
		joining = getdate(frappe.db.get_value("Employee", self.employee, "date_of_joining"))
		if joining > calc.month_end(self.paid_with_month):
			frappe.throw(
				_("{0} joined in {1}: there is no earlier salary to add the leave days to. Use Whole Month.").format(
					self.employee, self.start_date.strftime("%Y-%m")
				)
			)
		for month, label in ((self.paid_with_month, _("the leave days can't be added to it")), (self.start_date, _("they can't be taken back from it"))):
			slip = frappe.db.get_value(
				"Salary Slip",
				{
					"employee": self.employee,
					"docstatus": 1,
					"start_date": ("<=", calc.month_end(month)),
					"end_date": (">=", month),
				},
				"name",
			)
			if slip:
				frappe.throw(
					_("The salary of {0} is already paid (Salary Slip {1}), so {2}. Use Whole Month, or pay the days by hand.").format(
						month.strftime("%Y-%m"), slip, label
					)
				)
		for component, kind in self.components():
			if not component:
				frappe.throw(_("Set the Leave Days Only salary components in KSA HR Settings."))
			if frappe.db.get_value("Salary Component", component, "type") != kind:
				frappe.throw(_("Salary Component {0} must be of type {1}.").format(component, _(kind)))
			if not frappe.db.exists("Salary Component Account", {"parent": component, "company": self.company}):
				frappe.throw(
					_(
						"Salary Component {0} has no account for {1}. Open it and add one under Accounts: use the same asset account (for example Employee Advances) on both Leave Days Only components."
					).format(get_link_to_form("Salary Component", component, _(component)), self.company)
				)

	def components(self):
		settings = frappe.get_cached_doc(SETTINGS)
		return ((settings.advance_earning_component, "Earning"), (settings.advance_recovery_component, "Deduction"))

	def make_additional_salaries(self):
		joining = getdate(frappe.db.get_value("Employee", self.employee, "date_of_joining"))
		(earning, _e), (recovery, _r) = self.components()
		paid = self._additional_salary(earning, max(self.paid_with_month, joining))
		back = self._additional_salary(recovery, max(self.start_date, joining))
		self.db_set({"earning_salary": paid, "recovery_salary": back, "status": "Additional Salary Created"})
		refresh_draft_slips(self.employee, self.paid_with_month, self.end_date)

	def _additional_salary(self, component, payroll_date):
		doc = frappe.get_doc(
			{
				"doctype": "Additional Salary",
				"employee": self.employee,
				"company": self.company,
				"salary_component": component,
				"amount": self.amount,
				"payroll_date": payroll_date,
				"currency": self.currency,
				"overwrite_salary_structure_amount": 0,
				"ref_doctype": self.doctype,
				"ref_docname": self.name,
			}
		)
		doc.flags.ignore_permissions = True
		doc.insert()
		doc.submit()
		return doc.name

	def paid_in_slip(self):
		"""A submitted salary slip that already holds one of our Additional Salaries."""
		names = [n for n in (self.earning_salary, self.recovery_salary) if n]
		if not names:
			return None
		rows = frappe.db.sql(
			"""select sd.parent from `tabSalary Detail` sd join `tabSalary Slip` ss on ss.name = sd.parent
			where sd.additional_salary in %s and ss.docstatus = 1 limit 1""",
			(tuple(names),),
		)
		return rows[0][0] if rows else None

	def salary_on(self, day):
		return frappe.db.get_value(
			"Salary Structure Assignment",
			{"employee": self.employee, "docstatus": 1, "from_date": ("<=", day)},
			["name", "salary_structure", "payroll_payable_account", "currency"],
			order_by="from_date desc",
			as_dict=True,
		)

	def no_salary(self):
		"""Nothing can be paid to an employee whose salary was never entered: say so, and where to enter it."""
		contract = latest_contract(self.employee)
		if contract:
			how = _("Open {0}, press Change Terms and enter the salary.").format(
				frappe.get_desk_link("KSA Employment Contract", contract.name)
			)
		else:
			new = "/app/ksa-employment-contract/new?" + urlencode({"employee": self.employee})
			how = _("Enter it in {0}, or in a Salary Structure Assignment.").format(f'<a href="{new}"><b>{_("a new employment contract")}</b></a>')
		frappe.throw(
			"{} {}".format(
				_("No salary is entered for {0} on {1}, so there is nothing to pay.").format(
					frappe.db.get_value("Employee", self.employee, "employee_name"), frappe.format(self.start_date, "Date")
				),
				how,
			),
			title=_("The Salary Is Not Entered"),
		)

	def validate_salary_structure(self):
		ssa = self.salary_on(self.start_date)
		if not ssa:
			self.no_salary()
		frequency = frappe.db.get_value("Salary Structure", ssa.salary_structure, "payroll_frequency")
		if frequency != "Monthly":
			frappe.throw(
				_("Salary Structure {0} is paid {1}; an advance is made for a calendar month only").format(
					ssa.salary_structure, frequency or "-"
				)
			)
		account = ssa.payroll_payable_account or frappe.get_cached_value("Company", self.company, "default_payroll_payable_account")
		if not account:
			frappe.throw(
				_("Choose the {0} in {1}: the salaries of the month are booked there until they are paid.").format(
					_("Default Payroll Payable Account"), frappe.get_desk_link("Company", self.company)
				),
				title=_("An Account Is Missing"),
			)
		if wrong_payable_accounts([account]):
			self.wrong_account_type(account)
		self._payable_account = account
		self.currency = ssa.currency or self.currency

	def wrong_account_type(self, account):
		"""HRMS would say it only when the Payroll Entry is submitted, long after the advance was made."""
		field, link = _("Account Type"), get_link_to_form("Account", account)
		if wanted := payable_account_type():
			text = _("The {0} of {1} must be {2}, or the payroll can't be submitted. Open the account and change it.").format(field, link, _(wanted))
		else:
			text = _("The {0} of {1} must be empty, or the payroll can't be submitted. Open the account and clear this field.").format(field, link)
		frappe.throw(text, title=_("The Account Has the Wrong Type"))

	def validate_payroll_settings(self):
		based_on, unmarked = (
			frappe.db.get_single_value("Payroll Settings", "payroll_based_on"),
			frappe.db.get_single_value("Payroll Settings", "consider_unmarked_attendance_as"),
		)
		if based_on == "Attendance" and unmarked == "Absent":
			frappe.throw(
				_(
					"Payroll Settings: salary is based on Attendance and unmarked days count as Absent. A slip made before the month ends would deduct every day not marked yet. Mark the attendance for the month first, or set 'Consider Unmarked Attendance As' to Present."
				),
				title=_("Salary would be calculated wrong"),
			)

	# ------------------------------------------------------------------ events

	def on_submit(self):
		if self.advance_type == LEAVE_DAYS:
			self.make_additional_salaries()
			return
		entry = self.make_payroll_entry()
		self.db_set({"payroll_entry": entry.name, "status": "Payroll Entry Created"})

	def make_payroll_entry(self):
		company = frappe.get_cached_doc("Company", self.company)
		emp = frappe.db.get_value("Employee", self.employee, ["employee_name", "department", "designation"], as_dict=True)
		entry = frappe.get_doc(
			{
				"doctype": "Payroll Entry",
				"company": self.company,
				"posting_date": self.posting_date,
				"payroll_frequency": "Monthly",
				"start_date": self.start_date,
				"end_date": self.end_date,
				"currency": self.currency,
				"exchange_rate": 1,
				"payroll_payable_account": self._payable_account,
				"cost_center": company.cost_center,
				"payment_account": self.payment_account,
				"validate_attendance": 0,
				"employees": [
					{
						"employee": self.employee,
						"employee_name": emp.employee_name,
						"department": emp.department,
						"designation": emp.designation,
					}
				],
			}
		)
		entry.flags.ignore_permissions = True
		entry.flags.ksa_salary_advance = self.name  # not linked yet: tell the payroll guard it's ours
		entry.insert()
		entry.add_comment("Info", _("Salary paid in advance for leave {0} ({1})").format(self.leave_application, self.name))
		return entry

	def before_cancel(self):
		# checked before Frappe writes the cancelled state, so a refusal changes nothing
		slip = self.paid_in_slip()
		if slip:
			frappe.throw(
				_("Salary Slip {0} already paid part of this. Cancel that salary slip first.").format(
					frappe.get_desk_link("Salary Slip", slip)
				)
			)
		if self.payroll_entry and frappe.db.get_value("Payroll Entry", self.payroll_entry, "docstatus") == 1:
			frappe.throw(
				_("Cancel Payroll Entry {0} first; it has already created salary slips.").format(
					frappe.get_desk_link("Payroll Entry", self.payroll_entry)
				)
			)

	def on_cancel(self):
		if self.payroll_entry and frappe.db.get_value("Payroll Entry", self.payroll_entry, "docstatus") == 0:
			frappe.delete_doc("Payroll Entry", self.payroll_entry, ignore_permissions=True, force=True)
		ours = [n for n in (self.earning_salary, self.recovery_salary) if n]
		for name in ours:
			if frappe.db.get_value("Additional Salary", name, "docstatus") == 1:
				doc = frappe.get_doc("Additional Salary", name)
				doc.flags.ignore_permissions = True
				doc.ignore_linked_doctypes = ("KSA Leave Salary Advance", "Salary Slip")
				doc.cancel()
		if self.advance_type == LEAVE_DAYS:
			refresh_draft_slips(self.employee, self.paid_with_month, self.end_date, drop=ours)
		self.db_set("status", "Cancelled")


def payable_account_type() -> str:
	"""The Account Type HRMS asks of the payroll payable account when a Payroll Entry is submitted: Payable
	from 16 on, and none at all on 15 (``validate_payroll_payable_account`` of its Payroll Entry)."""
	return "Payable" if cint(hrms.__version__.split(".")[0]) >= 16 else ""


def salary_accounts(employees) -> set:
	"""The payroll payable accounts on the salaries these employees have today. Each Salary Structure Assignment
	keeps the account it was made with, whatever the company chooses later."""
	rows = frappe.get_all(
		"Salary Structure Assignment",
		filters={"docstatus": 1, "from_date": ("<=", today())},
		fields=["employee", "payroll_payable_account"],
		order_by="from_date asc",
	)
	now = {r.employee: r.payroll_payable_account for r in rows}  # the latest one stays
	return {now[e] for e in employees if now.get(e)}


def wrong_payable_accounts(accounts) -> list:
	"""The ones of ``accounts`` on which HRMS refuses to submit a payroll."""
	found = frappe.get_all("Account", filters={"name": ("in", accounts)}, fields=["name", "account_type"]) if accounts else []
	return sorted(a.name for a in found if (a.account_type or "") != payable_account_type())


def refresh_draft_slips(employee, from_date, to_date, drop=()):
	"""Draft salary slips read Additional Salary when they are saved: save them again.
	``drop``: cancelled Additional Salaries whose rows must leave the slip."""
	for name in frappe.get_all(
		"Salary Slip",
		filters={"employee": employee, "docstatus": 0, "start_date": ("<=", to_date), "end_date": (">=", from_date)},
		pluck="name",
	):
		slip = frappe.get_doc("Salary Slip", name)
		if drop:
			for table in ("earnings", "deductions"):
				slip.set(table, [r for r in slip.get(table) if r.additional_salary not in drop])
		slip.flags.ignore_permissions = True
		slip.save()


# --------------------------------------------------------------------------- HRMS events


def _advance_for_entry(payroll_entry):
	if not payroll_entry:
		return None
	return frappe.db.get_value(
		"KSA Leave Salary Advance", {"payroll_entry": payroll_entry, "docstatus": 1}, "name"
	)


def remove_advanced_employees(doc, method=None):
	"""Payroll Entry validate: the company's monthly payroll must not pay an employee whose salary
	for the same month was already advanced. HRMS would stop the whole payroll at submit with
	'Duplicate Entry', so the employee is taken out here, with a message."""
	if not doc.employees or not doc.start_date:
		return
	if doc.flags.ksa_salary_advance or (not doc.is_new() and _advance_for_entry(doc.name)):
		return  # the advance's own payroll entry
	advanced = {
		a.employee: a.name
		for a in frappe.get_all(
			"KSA Leave Salary Advance",
			filters={
				"docstatus": 1,
				"status": ("in", ACTIVE),
				"start_date": doc.start_date,
				"end_date": doc.end_date,
				"employee": ("in", [r.employee for r in doc.employees]),
				"advance_type": ("!=", LEAVE_DAYS),  # leave days only: the regular payroll pays the rest
			},
			fields=["employee", "name"],
		)
	}
	if not advanced:
		return
	doc.set("employees", [r for r in doc.employees if r.employee not in advanced])
	doc.number_of_employees = len(doc.employees)
	frappe.msgprint(
		_("Not included, their salary for this month was paid in advance: {0}").format(
			", ".join(f"{emp} ({adv})" for emp, adv in advanced.items())
		),
		title=_("Salary Paid in Advance"),
		indicator="orange",
	)


def allow_payroll_cancel(doc, method=None):
	"""Payroll Entry on_cancel: our advance links to it; let HRMS cancel and mark the advance."""
	doc.ignore_linked_doctypes = tuple(doc.get("ignore_linked_doctypes") or ()) + ("KSA Leave Salary Advance",)
	name = _advance_for_entry(doc.name)
	if name:
		frappe.db.set_value("KSA Leave Salary Advance", name, {"status": "Payroll Cancelled"}, update_modified=False)


def on_payroll_entry_trash(doc, method=None):
	name = _advance_for_entry(doc.name)
	if name:
		frappe.db.set_value(
			"KSA Leave Salary Advance",
			name,
			{"status": "Payroll Cancelled", "payroll_entry": None},
			update_modified=False,
		)


def sync_salary_slip(doc, method=None):
	"""Salary Slip events: keep the advance's slip, status and net pay current."""
	name = _advance_for_entry(doc.payroll_entry)
	if not name or frappe.db.get_value("KSA Leave Salary Advance", name, "employee") != doc.employee:
		return
	if method == "on_trash" or doc.docstatus == 2:
		values = {"salary_slip": None, "net_pay": 0, "status": "Payroll Entry Created"}
	else:
		values = {
			"salary_slip": doc.name,
			"net_pay": doc.net_pay,
			"status": "Salary Slip Submitted" if doc.docstatus == 1 else "Salary Slip Created",
		}
	frappe.db.set_value("KSA Leave Salary Advance", name, values, update_modified=False)


# --------------------------------------------------------------------------- from the Leave Application


def payday(month):
	"""The day salaries are paid in ``month`` (KSA HR Settings; 0 or a day past the end = last day)."""
	last = calc.month_end(month)
	day = cint(frappe.db.get_single_value(SETTINGS, "payday"))
	return last if day <= 0 or day >= last.day else last.replace(day=day)


def default_type(leave, month):
	"""Away on payday: the whole month. Back before it: only the leave days, unless the salary they
	would be added to is already paid."""
	if getdate(leave.from_date) <= payday(month) <= getdate(leave.to_date):
		return WHOLE_MONTH
	previous = calc.add_months(month, -1)
	paid = frappe.db.exists(
		"Salary Slip",
		{
			"employee": leave.employee,
			"docstatus": 1,
			"start_date": ("<=", calc.month_end(previous)),
			"end_date": (">=", previous),
		},
	)
	return WHOLE_MONTH if paid else LEAVE_DAYS


def default_plan(leave):
	"""[{month, advance_type}] for every month of the leave that has no advance yet."""
	taken = {
		getdate(d)
		for d in frappe.get_all(
			"KSA Leave Salary Advance",
			filters={"leave_application": leave.name, "docstatus": 1, "status": ("in", ACTIVE)},
			pluck="start_date",
		)
	}
	months = calc.iter_months(calc.month_start(getdate(leave.from_date)), calc.month_start(getdate(leave.to_date)))
	return [{"month": m, "advance_type": default_type(leave, m)} for m in months if m not in taken]


def new_advance(leave, month, advance_type):
	return frappe.get_doc(
		{
			"doctype": "KSA Leave Salary Advance",
			"employee": leave.employee,
			"leave_application": leave.name,
			"payroll_month": month,
			"advance_type": advance_type or WHOLE_MONTH,
		}
	)


def make_advance(leave, month, advance_type, by_rule=False):
	doc = new_advance(leave, month, advance_type)
	if by_rule:  # KSA HR Settings asked for it; the leave approver may have no payroll access
		doc.flags.ignore_permissions = True
	doc.insert()
	doc.submit()
	return {
		"advance": doc.name,
		"month": str(doc.start_date),
		"advance_type": doc.advance_type,
		"payroll_entry": doc.payroll_entry,
		"amount": doc.amount,
		"currency": doc.currency,
	}


def make_plan(leave, plan, by_rule=False):
	"""Every row in one go, earliest month first; if one fails, none is kept."""
	rows = [r for r in plan if r.get("advance_type") in (WHOLE_MONTH, LEAVE_DAYS)]
	rows.sort(key=lambda r: getdate(r["month"]))
	return [make_advance(leave, r["month"], r["advance_type"], by_rule) for r in rows]


BY_HAND = "By Hand"
ON_REQUEST = "When the Employee Asks"
EVERY_LEAVE = "Every Annual Leave"


def on_leave_approved(doc, method=None):
	"""Leave Application on_submit: make the advance without anyone pressing the button, when KSA
	Leave Settings says so. A problem never stops the approval; HR gets the reason and the button."""
	if doc.status != "Approved":
		return
	settings = frappe.get_cached_doc(SETTINGS)
	rule = settings.advance_on_approval or BY_HAND
	if rule == ON_REQUEST:
		wanted = cint(doc.get("ksa_pay_salary_in_advance"))
	elif rule == EVERY_LEAVE:
		wanted = cint(doc.get("ksa_pay_salary_in_advance")) or doc.leave_type == settings.annual_leave_type
	else:
		wanted = False
	days = (getdate(doc.to_date) - getdate(doc.from_date)).days + 1
	if not wanted or days < cint(settings.advance_min_leave_days):
		return
	if frappe.db.get_value("Leave Type", doc.leave_type, "is_lwp"):
		return
	messages = list(frappe.local.message_log)
	frappe.db.savepoint("ksa_advance")
	try:
		made = make_plan(doc, default_plan(doc), by_rule=True)
	except frappe.ValidationError as e:
		frappe.db.rollback(save_point="ksa_advance")
		reason = frappe.utils.strip_html(str(e)) or type(e).__name__
		frappe.local.message_log = messages  # the reason is shown below, not as a red error
		text = _("The salary in advance was not created: {0}").format(reason)
		doc.add_comment("Info", text)
		frappe.msgprint(text, title=_("Pay Salary in Advance"), indicator="orange")
		return
	if made:
		months = ", ".join("{} ({})".format(r["month"][:7], _(r.get("advance_type"))) for r in made)
		frappe.msgprint(
			_("Salary in advance created: {0}").format(months),
			indicator="green",
			alert=True,
		)


def refusal(leave, month, advance_type):
	"""Why this advance can't be made, or None. Asks the document itself, so the answer is the one the user
	would get after pressing Create."""
	doc = new_advance(leave, month, advance_type)
	doc.company = leave.company
	messages = list(frappe.local.message_log)
	try:
		doc.validate()
	except frappe.ValidationError as e:
		frappe.local.message_log = messages  # shown in the dialog, not as an error
		return str(e)
	return None


@frappe.whitelist()
def get_plan(leave_application):
	"""For the dialog: each month still open, what would normally be chosen, what Leave Days Only pays, and
	what stops each of the two ways."""
	frappe.only_for(("HR Manager", "System Manager"))
	leave = frappe.get_doc("Leave Application", leave_application)
	out = []
	for row in default_plan(leave):
		month, chosen = row["month"], row["advance_type"]
		doc = new_advance(leave, month, LEAVE_DAYS)
		doc.start_date, doc.end_date, doc._leave = month, calc.month_end(month), leave
		doc.set_leave_days_amount()
		stops = {kind: refusal(leave, month, kind) for kind in (WHOLE_MONTH, LEAVE_DAYS)}
		if getdate(today()) > payday(month):
			chosen = WHOLE_MONTH  # the salary before this one went out long ago, so nothing can be added to it
		other = LEAVE_DAYS if chosen == WHOLE_MONTH else WHOLE_MONTH
		if stops[chosen]:
			chosen = "" if stops[other] else other
		out.append(
			{
				"month": str(month),
				"advance_type": chosen,
				"payday": str(payday(month)),
				"days": doc.leave_days,
				"amount": doc.amount,
				"currency": frappe.get_cached_value("Company", leave.company, "default_currency"),
				"paid_with": str(doc.paid_with_month),
				"stops": stops,
			}
		)
	return out


@frappe.whitelist()
def create_from_leave(leave_application, month, advance_type=WHOLE_MONTH):
	"""One advance; returns the Payroll Entry (Whole Month) or the amount."""
	frappe.only_for(("HR Manager", "System Manager"))
	return make_advance(frappe.get_doc("Leave Application", leave_application), month, advance_type)


@frappe.whitelist()
def create_for_leave(leave_application, plan):
	"""Button on the Leave Application: ``plan`` is [{month, advance_type}], one row per month."""
	frappe.only_for(("HR Manager", "System Manager"))
	return make_plan(frappe.get_doc("Leave Application", leave_application), frappe.parse_json(plan) or [])


@frappe.whitelist()
def get_for_leave(leave_application):
	frappe.has_permission("Leave Application", "read", leave_application, throw=True)
	return frappe.get_all(
		"KSA Leave Salary Advance",
		filters={"leave_application": leave_application, "docstatus": ("<", 2)},
		fields=["name", "start_date", "status", "advance_type", "payroll_entry", "salary_slip", "net_pay", "amount", "currency"],
		order_by="start_date",
	)
