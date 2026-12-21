import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, getdate, today

from ksa_leave_tickets.tickets.entitlements import (
	ENTITLEMENT,
	age_on,
	eligible_dependents,
	fare_for,
	refresh_status,
)
from ksa_leave_tickets.tickets.leave import check_leave, find_leave, get_leave


class KSATicketRequest(Document):
	def validate(self):
		if not self.posting_date:
			self.posting_date = today()
		if not self.entitlement:
			# the mobile app doesn't run desk scripts: pick the oldest open entitlement here
			self.entitlement = self.first_available_entitlement()
		self.load_entitlement()
		self.validate_entitlement()
		self.validate_leave()
		self.set_defaults()
		self.validate_settlement()
		self.validate_dates()
		if not self.travellers:
			self.fill_travellers()
		self.validate_travellers()
		self.set_fares()
		if not self.uses_workflow() and self.docstatus == 0:
			self.status = "Draft"

	def load_entitlement(self):
		self.entitlement_doc = frappe.get_doc(ENTITLEMENT, self.entitlement)
		self.policy = frappe.get_cached_doc("KSA Ticket Policy", self.entitlement_doc.ticket_policy)
		self.ticket_policy = self.policy.name

	def uses_workflow(self):
		return bool(frappe.get_meta(self.doctype).get_workflow())

	def first_available_entitlement(self):
		if not self.employee:
			frappe.throw(_("Select the Employee"))
		rows = frappe.get_all(
			ENTITLEMENT,
			filters={
				"employee": self.employee,
				"status": "Available",
				"expiry_date": (">=", getdate(self.posting_date)),
			},
			pluck="name",
			order_by="due_date",
			limit=1,
			ignore_permissions=True,  # the employee's own entitlements; ownership is checked below
		)
		if not rows:
			frappe.throw(_("There is no available ticket entitlement for {0}").format(self.employee))
		return rows[0]

	# ------------------------------------------------------------------ checks

	def validate_entitlement(self):
		ent = self.entitlement_doc
		if ent.employee != self.employee:
			frappe.throw(_("Entitlement {0} belongs to another employee").format(ent.name))
		if self.status == "Rejected":
			return
		if cint(ent.cancelled):
			frappe.throw(_("Entitlement {0} was cancelled by HR").format(ent.name))
		other = frappe.get_all(
			self.doctype,
			filters={
				"entitlement": ent.name,
				"name": ("!=", self.name),
				"docstatus": ("<", 2),
				"status": ("!=", "Rejected"),
			},
			pluck="name",
		)
		if other:
			frappe.throw(_("Entitlement {0} is already used by request {1}").format(ent.name, other[0]))
		if self.is_new() and getdate(self.posting_date) > getdate(ent.expiry_date):
			frappe.throw(_("Entitlement {0} expired on {1}").format(ent.name, frappe.format(ent.expiry_date, "Date")))

	def validate_leave(self):
		"""Proof of leave: the ticket goes with an annual leave (see tickets/leave.py)."""
		if self.status == "Rejected":
			return
		if cint(self.leave_exception) and not (self.exception_reason or "").strip():
			frappe.throw(_("Write the reason for the leave exception"))
		if not self.leave_application:
			if cint(self.leave_exception) or not cint(self.policy.requires_leave):
				self.leave_from_date = self.leave_to_date = None
				return
			self.leave_application = find_leave(self)
		leave = get_leave(self.leave_application)
		self.leave_from_date, self.leave_to_date = leave.from_date, leave.to_date
		if cint(self.leave_exception):
			if leave.employee != self.employee:
				frappe.throw(_("Leave Application {0} belongs to another employee").format(leave.name))
			return
		if self.settlement == "Company Booking":
			self.travel_date = self.travel_date or leave.from_date
			self.return_date = self.return_date or leave.to_date
		# a request can wait for the leave's approval, but can't be approved before it
		check_leave(self, leave, approved=self.docstatus == 1)

	def set_defaults(self):
		if not self.destination:
			self.destination = self.entitlement_doc.destination
		if not self.destination:
			frappe.throw(_("Select the Destination"))
		self.travel_class = self.policy.travel_class or "Economy"
		if not self.company:
			self.company = frappe.db.get_value("Employee", self.employee, "company")
		self.currency = frappe.get_cached_value("Company", self.company, "default_currency")
		if self.settlement == "Cash in Lieu" and not self.payroll_date:
			self.payroll_date = self.posting_date

	def validate_settlement(self):
		if self.settlement != "Cash in Lieu":
			return
		if not self.policy.allow_cash_in_lieu:
			frappe.throw(_("Ticket Policy {0} doesn't allow cash in lieu").format(self.policy.name))
		if not self.policy.cash_component:
			frappe.throw(_("Set the Salary Component for cash in lieu on Ticket Policy {0}").format(self.policy.name))

	def validate_dates(self):
		if self.travel_date and self.return_date and getdate(self.return_date) < getdate(self.travel_date):
			frappe.throw(_("Return Date can't be before the Departure Date"))

	def trip_date(self):
		return getdate(self.travel_date or self.payroll_date or self.posting_date)

	def fill_travellers(self):
		self.append(
			"travellers",
			{
				"traveller_type": "Employee",
				"traveller_name": frappe.db.get_value("Employee", self.employee, "employee_name"),
			},
		)
		for dep in eligible_dependents(self.employee, self.policy, self.trip_date()):
			self.append("travellers", dep)

	def validate_travellers(self):
		on = self.trip_date()
		counts = {"Employee": 0, "Spouse": 0, "Child": 0}
		allowed = {
			d["traveller_name"].strip().lower()
			for d in eligible_dependents(self.employee, self.policy, on)
		}
		for row in self.travellers:
			counts[row.traveller_type] += 1
			if row.traveller_type == "Employee":
				continue
			if (row.traveller_name or "").strip().lower() not in allowed:
				frappe.throw(
					_(
						"Row {0}: {1} is not an eligible dependent of this employee under policy {2}. Add them on the employee record (KSA Travel Tickets section) first."
					).format(row.idx, frappe.bold(row.traveller_name), self.policy.name)
				)
			age = age_on(row.date_of_birth, on)
			if (
				row.traveller_type == "Child"
				and age is not None
				and cint(self.policy.child_max_age)
				and age >= cint(self.policy.child_max_age)
			):
				frappe.throw(_("Row {0}: {1} is {2} years old on the trip date").format(row.idx, row.traveller_name, age))
		if counts["Employee"] != 1:
			frappe.throw(_("The employee must be listed exactly once among the travellers"))
		max_spouses = cint(self.policy.max_spouses) if self.policy.covers_spouse else 0
		max_children = cint(self.policy.max_children) if self.policy.covers_children else 0
		if counts["Spouse"] > max_spouses:
			frappe.throw(_("Policy {0} covers {1} spouse(s)").format(self.policy.name, max_spouses))
		if counts["Child"] > max_children:
			frappe.throw(_("Policy {0} covers {1} child(ren)").format(self.policy.name, max_children))

	def set_fares(self):
		total = 0.0
		for row in self.travellers:
			fare = fare_for(self.policy, self.destination, row.traveller_type)
			if fare is None:
				frappe.throw(
					_("Policy {0} has no {1} fare for {2} to {3}").format(
						self.policy.name, self.travel_class, _(row.traveller_type), self.destination
					)
				)
			row.fare = fare
			row.currency = self.currency
			total += fare
		self.total_amount = flt(total, self.precision("total_amount"))

	# ------------------------------------------------------------------ events

	def on_update(self):
		refresh_status(self.entitlement)

	def on_submit(self):
		if not self.uses_workflow():
			self.db_set("status", "Approved")
		if self.settlement == "Cash in Lieu":
			self.make_additional_salary()
		refresh_status(self.entitlement)

	def before_update_after_submit(self):
		# HR may link another leave after approval (the leave was cancelled and not amended)
		before = self.get_doc_before_save()
		if before and before.leave_application == self.leave_application:
			return
		self.load_entitlement()
		if not self.leave_application:
			if cint(self.policy.requires_leave) and not cint(self.leave_exception):
				frappe.throw(_("Ticket Policy {0} requires an annual leave").format(self.policy.name))
			self.leave_from_date = self.leave_to_date = None
			return
		leave = get_leave(self.leave_application)
		self.leave_from_date, self.leave_to_date = leave.from_date, leave.to_date
		check_leave(self, leave, approved=True)

	def on_update_after_submit(self):
		if self.settlement == "Company Booking" and self.ticket_number and self.status == "Approved" and not self.uses_workflow():
			self.db_set("status", "Issued")
		refresh_status(self.entitlement)

	def on_cancel(self):
		# cancel the payroll line first: Frappe refuses to cancel a document that a submitted one links to
		if self.additional_salary and frappe.db.get_value("Additional Salary", self.additional_salary, "docstatus") == 1:
			frappe.get_doc("Additional Salary", self.additional_salary).cancel()
		if self.status != "Cancelled":
			self.db_set("status", "Cancelled")
		refresh_status(self.entitlement)

	def on_trash(self):
		# the entitlement points back at its request; drop that link so a draft can be deleted
		frappe.db.set_value(
			ENTITLEMENT,
			{"name": self.entitlement, "ticket_request": self.name},
			{"ticket_request": None, "status": "Available"},
			update_modified=False,
		)

	def after_delete(self):
		if frappe.db.exists(ENTITLEMENT, self.entitlement):
			refresh_status(self.entitlement)

	def make_additional_salary(self):
		add = frappe.get_doc(
			{
				"doctype": "Additional Salary",
				"employee": self.employee,
				"company": self.company,
				"salary_component": self.policy.cash_component,
				"amount": self.total_amount,
				"currency": self.currency,
				"payroll_date": self.payroll_date,
				"overwrite_salary_structure_amount": 0,
				"ref_doctype": self.doctype,
				"ref_docname": self.name,
			}
		)
		add.flags.ignore_permissions = True
		add.insert()
		add.submit()
		self.db_set("additional_salary", add.name)


@frappe.whitelist()
def get_available_entitlements(employee):
	frappe.has_permission("Employee", "read", employee, throw=True)
	return frappe.get_all(
		ENTITLEMENT,
		filters={"employee": employee, "status": "Available"},
		fields=["name", "due_date", "expiry_date", "destination", "estimated_amount", "travellers_summary"],
		order_by="due_date",
	)
