"""Final return ticket at the end of service (Labor Law Article 40).

Article 40: the employer pays the employee's return ticket when the relationship ends. The employee
pays it only when found unfit for the work, or when they leave without a legitimate reason. The law
doesn't define a legitimate reason, so HR records the reason and a note in every decision.

The decision doesn't use an annual entitlement and doesn't need a leave: it is a separate right."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, getdate, today

from ksa_leave_tickets.tickets.entitlements import eligible_dependents, fare_for

REASON = "KSA Ticket Leaving Reason"
SAUDI, GCC = "Saudi", "GCC Citizen"
ON_HOLD = "On Hold"


def who_pays(initiated_by, legitimate, unfit, leaves_kingdom, nationality="Non-Saudi"):
	"""(paid_by, basis) for the facts of one case."""
	if nationality == SAUDI:
		return "No Ticket", _("Article 40 covers non-Saudi workers only: a Saudi employee gets no return ticket.")
	if not cint(leaves_kingdom):
		return "No Ticket", _("The employee stays in the Kingdom, so no return ticket is needed.")
	if nationality == GCC:  # the rule for them is not agreed yet, so nobody is told to pay
		return ON_HOLD, _("The return ticket rule for GCC citizens is not decided yet.")
	if cint(unfit):
		return "Employee", _("Article 40: the employee pays the return when found unfit for the work.")
	if initiated_by == "Employee" and not cint(legitimate):
		return "Employee", _(
			"Article 40: the employee pays the return when leaving without a legitimate reason."
		)
	if initiated_by == "Employee":
		return "Company", _(
			"Article 40: the employee left for a legitimate reason, so the employer pays the return."
		)
	return "Company", _("Article 40: the employer pays the return when the relationship ends.")


class KSAReturnTicketDecision(Document):
	def validate(self):
		self.posting_date = self.posting_date or today()
		self.load_employee()
		self.load_reason()
		self.validate_duplicate()
		if not (self.hr_note or "").strip():
			frappe.throw(_("Write the HR note: why this decision"))
		self.paid_by, self.basis = who_pays(
			self.initiated_by,
			self.is_legitimate_reason == "Yes",
			self.unfit_for_work,
			self.leaves_kingdom,
			self.nationality_group,
		)
		if self.paid_by == "Company":
			self.set_ticket()
		else:
			self.travellers = []
			self.total_amount = 0
		if self.docstatus == 0:
			self.status = "Draft"

	def load_employee(self):
		emp = frappe.db.get_value(
			"Employee",
			self.employee,
			["employee_name", "company", "department", "relieving_date", "ksa_nationality_group"],
			as_dict=True,
		)
		if not emp.relieving_date:
			frappe.throw(
				_("Set the Relieving Date on employee {0} first.").format(self.employee),
				title=_("Relieving Date Missing"),
			)
		if not emp.ksa_nationality_group:
			frappe.throw(
				_("Set the Nationality Group on employee {0} first (Article 40 depends on it).").format(self.employee),
				title=_("Nationality Missing"),
			)
		self.nationality_group = emp.ksa_nationality_group
		self.employee_name, self.company, self.department = emp.employee_name, emp.company, emp.department
		self.relieving_date = emp.relieving_date

	def load_reason(self):
		reason = frappe.db.get_value(
			REASON, self.leaving_reason, ["initiated_by", "legitimate", "disabled"], as_dict=True
		)
		if not reason:
			frappe.throw(_("Leaving Reason {0} not found").format(self.leaving_reason))
		if cint(reason.disabled) and self.is_new():
			frappe.throw(_("Leaving Reason {0} is disabled").format(self.leaving_reason))
		self.initiated_by = reason.initiated_by
		if self.initiated_by != "Employee":
			# Article 40 asks about a legitimate reason only when the employee leaves
			self.is_legitimate_reason = ""
			return
		before = self.get_doc_before_save()
		if not self.is_legitimate_reason or (before and before.leaving_reason != self.leaving_reason):
			# empty, or a new reason: the reason's default (HR can still change it afterwards)
			self.is_legitimate_reason = "Yes" if cint(reason.legitimate) else "No"

	def validate_duplicate(self):
		other = frappe.get_all(
			self.doctype,
			filters={"employee": self.employee, "docstatus": ("<", 2), "name": ("!=", self.name)},
			pluck="name",
			limit=1,
		)
		if other:
			frappe.throw(
				_("Employee {0} already has return ticket decision {1}").format(self.employee, other[0])
			)

	def set_ticket(self):
		if not self.ticket_policy:
			frappe.throw(_("Select the Ticket Policy: it gives the fares"))
		if not self.destination:
			frappe.throw(_("Select the Destination"))
		policy = frappe.get_cached_doc("KSA Ticket Policy", self.ticket_policy)
		self.travel_class = policy.travel_class or "Economy"
		self.currency = frappe.get_cached_value("Company", self.company, "default_currency")
		on = getdate(self.travel_date or self.relieving_date)
		self.travellers = []
		self.append("travellers", {"traveller_type": "Employee", "traveller_name": self.employee_name})
		if cint(self.include_dependents):
			for dep in eligible_dependents(self.employee, policy, on):
				self.append("travellers", dep)
		total = 0.0
		for row in self.travellers:
			fare = fare_for(policy, self.destination, row.traveller_type)
			if fare is None:
				frappe.throw(
					_("Policy {0} has no {1} fare for {2} to {3}").format(
						policy.name, self.travel_class, _(row.traveller_type), self.destination
					)
				)
			row.fare, row.currency = fare, self.currency
			total += fare
		self.total_amount = flt(total, self.precision("total_amount"))

	# ------------------------------------------------------------------ events

	def before_submit(self):
		if self.paid_by == ON_HOLD:
			frappe.throw(
				_("The return ticket rule for GCC citizens is not decided yet. Keep this decision as a draft."),
				title=_("On Hold"),
			)

	def on_submit(self):
		self.db_set(
			"status",
			"Issued" if self.paid_by == "Company" and self.ticket_number else self.status_for_paid_by(),
		)

	def before_update_after_submit(self):
		if self.paid_by != "Company" and (self.ticket_number or flt(self.actual_cost)):
			frappe.throw(_("The company doesn't pay this ticket, so it has no booking to record"))

	def on_update_after_submit(self):
		if self.paid_by == "Company":
			self.db_set("status", "Issued" if self.ticket_number else "Company Pays")

	def on_cancel(self):
		self.db_set("status", "Cancelled")

	def status_for_paid_by(self):
		return {"Company": "Company Pays", "Employee": "Employee Pays", "No Ticket": "No Ticket"}[
			self.paid_by
		]


@frappe.whitelist()
def reason_default(leaving_reason):
	"""The reason's defaults for the form (initiated by, legitimate)."""
	return frappe.db.get_value(REASON, leaving_reason, ["initiated_by", "legitimate"], as_dict=True)
