"""Salary paid in advance with the annual leave (decisions 8 to 10).

Submitting creates a draft Payroll Entry for this one employee and the exact calendar month.
HR then runs it like any payroll: Create Salary Slips, Submit Salary Slip, Make Bank Entry.
Nothing in HRMS payroll is changed; the guards below only stop the cases that would pay twice
or calculate wrong."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

from ksa_leave_tickets.accrual import calc

ACTIVE = ("Draft", "Payroll Entry Created", "Salary Slip Created", "Salary Slip Submitted")


class KSALeaveSalaryAdvance(Document):
	def validate(self):
		self.start_date = calc.month_start(getdate(self.payroll_month))
		self.end_date = calc.month_end(self.start_date)
		self.payroll_month = self.start_date
		self.currency = frappe.get_cached_value("Company", self.company, "default_currency")
		self.validate_leave()
		self.validate_employee()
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

	def validate_salary_structure(self):
		ssa = frappe.db.get_value(
			"Salary Structure Assignment",
			{"employee": self.employee, "docstatus": 1, "from_date": ("<=", self.start_date)},
			["name", "salary_structure", "payroll_payable_account", "currency"],
			order_by="from_date desc",
			as_dict=True,
		)
		if not ssa:
			frappe.throw(_("No Salary Structure Assignment for {0} on {1}").format(self.employee, self.start_date))
		frequency = frappe.db.get_value("Salary Structure", ssa.salary_structure, "payroll_frequency")
		if frequency != "Monthly":
			frappe.throw(
				_("Salary Structure {0} is paid {1}; an advance is made for a calendar month only").format(
					ssa.salary_structure, frequency or "-"
				)
			)
		self._ssa = ssa
		self.currency = ssa.currency or self.currency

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
				"payroll_payable_account": self._ssa.payroll_payable_account or company.default_payroll_payable_account,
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
		if self.payroll_entry and frappe.db.get_value("Payroll Entry", self.payroll_entry, "docstatus") == 1:
			frappe.throw(
				_("Cancel Payroll Entry {0} first; it has already created salary slips.").format(
					frappe.get_desk_link("Payroll Entry", self.payroll_entry)
				)
			)

	def on_cancel(self):
		if self.payroll_entry and frappe.db.get_value("Payroll Entry", self.payroll_entry, "docstatus") == 0:
			frappe.delete_doc("Payroll Entry", self.payroll_entry, ignore_permissions=True, force=True)
		self.db_set("status", "Cancelled")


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


@frappe.whitelist()
def create_from_leave(leave_application, month):
	"""Button on the Leave Application: make and submit the advance, return the Payroll Entry."""
	frappe.only_for(("HR Manager", "System Manager"))
	leave = frappe.get_doc("Leave Application", leave_application)
	doc = frappe.get_doc(
		{
			"doctype": "KSA Leave Salary Advance",
			"employee": leave.employee,
			"leave_application": leave.name,
			"payroll_month": month,
		}
	)
	doc.insert()
	doc.submit()
	return {"advance": doc.name, "payroll_entry": doc.payroll_entry}


@frappe.whitelist()
def get_for_leave(leave_application):
	frappe.has_permission("Leave Application", "read", leave_application, throw=True)
	return frappe.get_all(
		"KSA Leave Salary Advance",
		filters={"leave_application": leave_application, "docstatus": ("<", 2)},
		fields=["name", "start_date", "status", "payroll_entry", "salary_slip", "net_pay", "currency"],
		order_by="start_date",
	)
