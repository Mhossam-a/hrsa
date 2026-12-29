import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, getdate, today

from ksa_leave_tickets.residency import travel
from ksa_leave_tickets.tickets.entitlements import (
	ALONE,
	ENTITLEMENT,
	FAMILY,
	FAMILY_ONLY,
	age_on,
	eligible_dependents,
	fare_for,
	person_key,
	refresh_status,
	taken,
)
from ksa_leave_tickets.tickets.leave import check_leave, find_leave, get_leave


class KSATicketRequest(Document):
	def onload(self):
		if self.docstatus < 2 and self.entitlement and self.status not in ("Rejected", "Cancelled"):
			self.set_onload("left_out", left_out(self))

	def validate(self):
		if not self.posting_date:
			self.posting_date = today()
		if not self.entitlement:
			# the mobile app doesn't run desk scripts: pick the oldest open entitlement here
			self.entitlement = self.first_available_entitlement()
		self.load_entitlement()
		self.choose_who_travels()
		self.validate_entitlement()
		self.validate_leave()
		self.set_defaults()
		self.validate_settlement()
		self.validate_dates()
		self.set_travellers()
		self.validate_travellers()
		self.set_fares()
		travel.warn(self)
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
		if other and not cint(self.policy.family_separately):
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
			if cint(self.leave_exception) or not self.needs_leave():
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

	def needs_leave(self):
		"""The family can travel while the employee is at work; the employee, or cash, needs a leave."""
		family_trip = self.travelling == FAMILY_ONLY and self.settlement == "Company Booking"
		return bool(cint(self.policy.requires_leave)) and not family_trip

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

	def family_waiting(self):
		"""The family members the policy covers who are in no other request of this entitlement."""
		gone = self.already_taken()
		return [
			d
			for d in eligible_dependents(self.employee, self.policy, self.trip_date())
			if person_key(d["traveller_type"], d["traveller_name"]) not in gone
		]

	def already_taken(self):
		return taken(self.entitlement, exclude=self.name) if cint(self.policy.family_separately) else set()

	def choose_who_travels(self):
		if self.travelling == FAMILY_ONLY and not cint(self.policy.family_separately):
			frappe.throw(
				_("Ticket Policy {0} doesn't let the family travel separately. HR can allow it in the policy.").format(self.policy.name)
			)
		if self.travelling:
			return
		types = {row.traveller_type for row in self.travellers}
		if not types:
			types = {"Employee"} - {t for t, _name in self.already_taken()} | {d["traveller_type"] for d in self.family_waiting()}
		self.travelling = ALONE if types <= {"Employee"} else FAMILY if "Employee" in types else FAMILY_ONLY

	def set_travellers(self):
		"""The rows follow the choice. Rows HR removed by hand stay removed until the choice changes."""
		before = self.get_doc_before_save()
		is_family = lambda row: row.traveller_type != "Employee"  # noqa: E731
		rows = list(self.travellers)
		if self.travelling == ALONE:
			rows = [r for r in rows if not is_family(r)]
		elif self.travelling == FAMILY_ONLY:
			rows = [r for r in rows if is_family(r)]
		elif not (before and before.travelling == self.travelling) and not any(is_family(r) for r in rows):
			rows = []
		if len(rows) != len(self.travellers):
			self.set("travellers", rows)
			for i, row in enumerate(self.travellers, 1):
				row.idx = i
		if not self.travellers:
			self.fill_travellers()
			if self.travelling == FAMILY and not any(is_family(r) for r in self.travellers):
				self.travelling = ALONE  # nobody else to travel with

	def fill_travellers(self):
		if self.travelling != FAMILY_ONLY:
			name, passport, number = frappe.db.get_value("Employee", self.employee, ["employee_name", "passport_number", "ksa_id_number"])
			self.append("travellers", {"traveller_type": "Employee", "traveller_name": name, "id_number": passport or number})
		if self.travelling != ALONE:
			for dep in self.family_waiting():
				self.append("travellers", dep)
		if not self.travellers:
			frappe.throw(_("No family member is waiting for a ticket in entitlement {0}.").format(self.entitlement))

	def validate_travellers(self):
		on = self.trip_date()
		counts = {"Employee": 0, "Spouse": 0, "Child": 0}
		allowed = {
			d["traveller_name"].strip().lower()
			for d in eligible_dependents(self.employee, self.policy, on)
		}
		gone = self.already_taken()
		for row in self.travellers:
			counts[row.traveller_type] += 1
			if person_key(row.traveller_type, row.traveller_name) in gone:
				frappe.throw(
					_("Row {0}: {1} already has a ticket in another request of entitlement {2}").format(
						row.idx, frappe.bold(row.traveller_name), self.entitlement
					)
				)
			if row.traveller_type == "Employee":
				continue
			if (row.traveller_name or "").strip().lower() not in allowed:
				frappe.throw(
					_(
						"Row {0}: {1} is not an eligible dependent of this employee under policy {2}. Add them on the employee record first (Saudi HR tab, Family Members)."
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
		if counts["Employee"] != (self.travelling != FAMILY_ONLY):
			frappe.throw(_("The employee must be listed exactly once among the travellers"))
		if self.travelling == FAMILY and not counts["Spouse"] + counts["Child"]:
			self.travelling = ALONE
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
			if self.needs_leave() and not cint(self.leave_exception):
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


def left_out(doc):
	"""Who the tickets are also for and does not travel in this request, and what happens to their
	tickets: kept until a date, or lost."""
	policy = frappe.get_cached_doc("KSA Ticket Policy", doc.ticket_policy or frappe.db.get_value(ENTITLEMENT, doc.entitlement, "ticket_policy"))
	on = getdate(doc.travel_date or doc.payroll_date or doc.posting_date)
	here = {person_key(r.traveller_type, r.traveller_name) for r in doc.travellers}
	if cint(policy.family_separately):
		here |= taken(doc.entitlement, exclude=doc.name)
	names = [
		d["traveller_name"]
		for d in eligible_dependents(doc.employee, policy, on)
		if person_key(d["traveller_type"], d["traveller_name"]) not in here
	]
	if ("Employee", "") not in here:
		names.insert(0, doc.employee_name)
	expiry = frappe.db.get_value(ENTITLEMENT, doc.entitlement, "expiry_date")
	return {"names": names, "kept_until": str(expiry) if cint(policy.family_separately) else None} if names and doc.travellers else None


@frappe.whitelist()
def travellers_for(employee: str, entitlement: str | None = None, travelling: str | None = None, travel_date: str | None = None, name: str | None = None):
	"""The rows of the Travellers table for a choice, before the request is saved."""
	frappe.has_permission("KSA Ticket Request", "create", throw=True)
	doc = frappe.new_doc("KSA Ticket Request")
	doc.update({"employee": employee, "entitlement": entitlement, "travel_date": travel_date, "posting_date": today()})
	if not has_access(employee):
		raise frappe.PermissionError
	doc.name = name
	doc.entitlement = entitlement or doc.first_available_entitlement()
	doc.load_entitlement()
	if doc.entitlement_doc.employee != employee:
		raise frappe.PermissionError
	separately = bool(cint(doc.policy.family_separately))
	family = doc.family_waiting()
	choices = [c for c in (FAMILY, ALONE, FAMILY_ONLY) if c == ALONE or family and (c == FAMILY or separately)]
	if ("Employee", "") in doc.already_taken():
		choices = [FAMILY_ONLY] if family else []
	if not choices:
		return {"choices": [], "travelling": "", "rows": []}
	doc.travelling = travelling if travelling in choices else choices[0]
	doc.fill_travellers()
	keys = ("traveller_type", "traveller_name", "date_of_birth", "id_number")
	return {"choices": choices, "travelling": doc.travelling, "rows": [{k: r.get(k) for k in keys} for r in doc.travellers]}


@frappe.whitelist()
def documents_of(doc: str | dict):
	"""The box about the documents of the travellers, for the form with its unsaved changes."""
	doc = frappe.get_doc(frappe.parse_json(doc))
	if doc.doctype != "KSA Ticket Request":
		raise frappe.PermissionError
	if not has_access(doc.employee):  # an approver who may not open the employee: only what was saved
		if doc.get("__islocal"):
			return None
		doc = frappe.get_doc(doc.doctype, doc.name)
		doc.check_permission("read")
	return travel.before_trip(doc)


def has_access(employee):
	"""HR with access to the employee, or the employee themself."""
	return frappe.has_permission("Employee", "read", employee) or frappe.db.get_value("Employee", employee, "user_id") == frappe.session.user


@frappe.whitelist()
def get_available_entitlements(employee):
	frappe.has_permission("Employee", "read", employee, throw=True)
	return frappe.get_all(
		ENTITLEMENT,
		filters={"employee": employee, "status": "Available"},
		fields=["name", "due_date", "expiry_date", "destination", "estimated_amount", "travellers_summary"],
		order_by="due_date",
	)
