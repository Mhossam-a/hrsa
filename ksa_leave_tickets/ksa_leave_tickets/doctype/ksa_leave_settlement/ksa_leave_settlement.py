"""End-of-service leave settlement (Labor Law Article 111).

When the service ends, the unused annual leave (with the share of the last year) is paid in cash
at the daily wage (monthly wage / 30). Submitting creates and submits an Additional Salary, so the
amount is paid with the last salary slip; cancelling cancels it.

Days to pay = HRMS balance on the relieving date + Saudi accrual up to that date that the monthly
run has not posted yet. Nothing is posted here: the monthly run still posts the last month later,
which keeps the accrual log complete. After submission the employee can't take more annual leave
(it would be paid twice) and the Leave Liability report leaves the employee out.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, get_link_to_form, getdate, today

from ksa_leave_tickets.accrual import calc
from ksa_leave_tickets.accrual.engine import MIN_DELTA, get_settings, get_timeline, get_unpaid_days, posted_totals
from ksa_leave_tickets.wages import ASSIGNMENT, DAYS_IN_MONTH, MANUAL, monthly_wage


class KSALeaveSettlement(Document):
	def validate(self):
		settings = get_settings()
		emp = self.load_employee()
		self.leave_type = settings.annual_leave_type or self.leave_type
		if not self.leave_type:
			frappe.throw(_("Set the Annual Leave Type in KSA Leave Settings first"))
		self.salary_component = self.salary_component or settings.leave_payout_component
		self.wage_basis = self.wage_basis or settings.settlement_wage_basis or ASSIGNMENT
		self.payroll_date = self.payroll_date or self.relieving_date
		self.currency = frappe.get_cached_value("Company", self.company, "default_currency")
		if self.docstatus == 0:
			self.additional_salary = None  # an amended copy must not keep the cancelled one

		self.validate_unique()
		self.validate_payroll_date()
		self.calculate_days(emp, settings)
		self.calculate_amount()
		self.warn_submitted_slip()

	def before_submit(self):
		if flt(self.days_to_pay) <= 0:
			frappe.throw(
				_("Nothing to pay: the balance on the relieving date is {0} days.").format(flt(self.days_to_pay, 3))
			)
		if flt(self.amount) <= 0:
			frappe.throw(_("The amount is zero. Check the monthly wage."))
		if not self.salary_component:
			frappe.throw(_("Choose the Salary Component (or set it in KSA Leave Settings)"))

	def on_submit(self):
		self.db_set("additional_salary", self.make_additional_salary())

	def on_cancel(self):
		# cancel it first, so the link check below doesn't stop the cancellation
		if self.additional_salary:
			doc = frappe.get_doc("Additional Salary", self.additional_salary)
			if doc.docstatus == 1:
				doc.flags.ignore_permissions = True
				doc.cancel()

	# ----------------------------------------------------------------------------------- checks

	def load_employee(self):
		emp = frappe.db.get_value(
			"Employee",
			self.employee,
			[
				"name",
				"employee_name",
				"company",
				"department",
				"date_of_joining",
				"relieving_date",
				"ksa_service_start_date",
				"ksa_exclude_from_accrual",
			],
			as_dict=True,
		)
		if not emp.relieving_date:
			frappe.throw(
				_("Set the Relieving Date on employee {0} first. The settlement counts the days up to that date.").format(
					get_link_to_form("Employee", self.employee)
				),
				title=_("Relieving Date Missing"),
			)
		# always from the employee record, so a changed relieving date is never missed
		self.employee_name, self.company, self.department = emp.employee_name, emp.company, emp.department
		self.date_of_joining, self.relieving_date = emp.date_of_joining, emp.relieving_date
		return emp

	def validate_unique(self):
		other = frappe.db.get_value(
			self.doctype,
			{"employee": self.employee, "docstatus": ("<", 2), "name": ("!=", self.name or "")},
			"name",
		)
		if other:
			frappe.throw(
				_("Employee {0} already has settlement {1}. Cancel it first.").format(
					self.employee, get_link_to_form(self.doctype, other)
				)
			)

	def validate_payroll_date(self):
		payroll, joining, relieving = getdate(self.payroll_date), getdate(self.date_of_joining), getdate(self.relieving_date)
		if payroll > relieving or payroll < joining:
			frappe.throw(
				_("Payout Payroll Date must be between the date of joining ({0}) and the relieving date ({1})").format(
					frappe.format(joining, "Date"), frappe.format(relieving, "Date")
				)
			)

	def warn_submitted_slip(self):
		if self.docstatus != 0:
			return
		slip = frappe.db.get_value(
			"Salary Slip",
			{
				"employee": self.employee,
				"docstatus": 1,
				"start_date": ("<=", self.payroll_date),
				"end_date": (">=", self.payroll_date),
			},
			"name",
		)
		if slip:
			frappe.msgprint(
				_(
					"Salary Slip {0} for the payout payroll date is already submitted, so it won't include the payout. Choose another date inside the employment, or cancel that slip and create it again after submitting this settlement."
				).format(get_link_to_form("Salary Slip", slip)),
				indicator="orange",
				title=_("Salary Slip Already Submitted"),
			)

	# ------------------------------------------------------------------------------ calculation

	def calculate_days(self, emp, settings):
		relieving = getdate(self.relieving_date)
		balance, balance_date, note = balance_on(self.employee, self.leave_type, relieving)
		pending, lines = unposted_accrual(emp, settings, self.leave_type)
		self.posted_balance = balance
		self.pending_days = pending
		self.days_to_pay = flt(balance + pending, 3)

		text = [_("Balance on {0}: {1} days").format(frappe.format(balance_date, "Date"), flt(balance, 3))]
		if note:
			text.append(note)
		if lines:
			text.append(_("Accrual not yet posted:"))
			text.extend(lines)
		elif not is_live_for(emp, settings, self.leave_type):
			text.append(_("The KSA accrual is not live for this employee, so only the HRMS balance is used."))
		if relieving > getdate(today()):
			text.append(
				_(
					"The relieving date is still ahead: leaves or unpaid days before it change the result. Cancel and amend this settlement if they do."
				)
			)
		self.breakdown = "\n".join(text)

	def calculate_amount(self):
		if self.wage_basis == MANUAL:
			self.wage_source = _("Entered manually")
		else:
			amount, _currency, source = monthly_wage(self.employee, self.relieving_date, self.wage_basis)
			self.monthly_wage, self.wage_source = amount, source
		self.daily_wage = flt(flt(self.monthly_wage) / DAYS_IN_MONTH, 2)
		self.amount = flt(max(flt(self.days_to_pay), 0) * self.daily_wage, 2)

	def make_additional_salary(self):
		doc = frappe.get_doc(
			{
				"doctype": "Additional Salary",
				"employee": self.employee,
				"company": self.company,
				"salary_component": self.salary_component,
				"amount": self.amount,
				"currency": self.currency,
				"payroll_date": self.payroll_date,
				"overwrite_salary_structure_amount": 0,
				"ref_doctype": self.doctype,
				"ref_docname": self.name,
			}
		)
		doc.flags.ignore_permissions = True
		doc.insert()
		doc.submit()
		return doc.name


def balance_on(employee, leave_type, on):
	"""(balance, date used, note): HRMS balance on ``on``. If no allocation covers that date yet (for
	example a relieving date early next year), the balance at the end of the last allocation."""
	from hrms.hr.doctype.leave_application.leave_application import get_leave_balance_on

	base = {"employee": employee, "leave_type": leave_type, "docstatus": 1}
	if frappe.db.exists("Leave Allocation", {**base, "from_date": ("<=", on), "to_date": (">=", on)}):
		return flt(get_leave_balance_on(employee, leave_type, on), 3), on, None
	last = frappe.get_all(
		"Leave Allocation", filters={**base, "to_date": ("<", on)}, pluck="to_date", order_by="to_date desc", limit=1
	)
	if not last:
		return 0.0, on, _("No submitted Leave Allocation for {0} before {1}.").format(leave_type, frappe.format(on, "Date"))
	balance = flt(get_leave_balance_on(employee, leave_type, last[0]), 3)
	return balance, getdate(last[0]), _("No allocation covers the relieving date, so the balance on {0} (end of the last allocation) is used.").format(
		frappe.format(last[0], "Date")
	)


def is_live_for(emp, settings, leave_type):
	return bool(
		settings.enabled
		and settings.mode == "Live"
		and settings.start_month
		and settings.annual_leave_type == leave_type
		and not emp.ksa_exclude_from_accrual
		and (not settings.company or settings.company == emp.company)
	)


def unposted_accrual(emp, settings, leave_type):
	"""(days, lines): accrual up to the relieving date minus what the log has posted."""
	if not is_live_for(emp, settings, leave_type):
		return 0.0, []
	joining = getdate(emp.date_of_joining)
	relieving = getdate(emp.relieving_date)
	first = max(settings.start_month, calc.month_start(joining))
	last = calc.month_start(relieving)
	if first > last:
		return 0.0, []
	excused = {}
	unpaid = get_unpaid_days([emp.name], first, calc.month_end(last), settings, excused=excused).get(emp.name, {})
	posted = posted_totals(emp.name, leave_type)
	timeline = get_timeline(emp.name)
	total, lines = 0.0, []
	for month in calc.iter_months(first, last):
		res = calc.accrue_month(
			month,
			joining_date=joining,
			service_start=getdate(emp.ksa_service_start_date) if emp.ksa_service_start_date else joining,
			relieving_date=relieving,
			unpaid=unpaid,
			rules=settings.rules,
			excused=excused.get(emp.name),
			timeline=timeline,
		)
		done = posted[month].total if month in posted else 0
		delta = flt(res.accrued - done, calc.PRECISION)
		if abs(delta) < MIN_DELTA:
			continue
		total += delta
		lines.append(f"{month:%Y-%m}: {delta:+g} ({res.breakdown})")
	return flt(total, calc.PRECISION), lines
