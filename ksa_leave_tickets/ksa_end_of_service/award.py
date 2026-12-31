"""The end-of-service award on the HRMS Gratuity form.

* A Gratuity Rule on the KSA Labor Law option: HRMS doesn't know the option and divides the calendar days
  by 360, so 5 years come out as 5.07. Here the service is counted as in the provision (30-day months, the
  last day included, unpaid days as in KSA HR Settings), so the two give the same amount.
* Award by the reason for leaving (Labor Law Articles 80, 85 and 87): only when KSA HR Settings says so. The
  reasons and the shares are tables HR edits. HR chooses the reason on the Gratuity, and an HR Manager can
  set another share for one employee, with a reason.
* What the employee owes the company, and what it owes them, settled with the award: see ``final_account``.
"""

import frappe
from dateutil.relativedelta import relativedelta
from frappe import _
from frappe.utils import add_days, flt, getdate
from hrms.payroll.doctype.gratuity.gratuity import Gratuity

from ksa_leave_tickets import ksa_law
from ksa_leave_tickets.accrual.usage import can_override
from ksa_leave_tickets.ksa_end_of_service import calculation as calc
from ksa_leave_tickets.ksa_end_of_service import final_account

BY_REASON = "By the Reason for Leaving"
FULL, BY_YEARS, NONE = "Full Award", "By Years of Service", "No Award"
MORE_THAN = "More Than"
THIRDS = {33.33: 1 / 3, 66.67: 2 / 3}


class KSAGratuity(Gratuity):
	def validate(self):
		super().validate()
		self.validate_leaving_reason()
		final_account.validate(self)

	def before_submit(self):
		final_account.before_submit(self)
		if flt(self.ksa_award_total) + flt(self.ksa_added) + flt(self.ksa_deducted) <= 0:
			frappe.throw(
				_("There is no award to pay: {0}").format(self.ksa_award_note or 0), title=_("No End of Service Award")
			)

	@frappe.whitelist()
	def calculate_work_experience_and_amount(self) -> dict:
		data = super().calculate_work_experience_and_amount()
		years = data["current_work_experience"]
		data["current_work_experience"] = flt(years, self.precision("current_work_experience"))
		self.ksa_award_due = self.apply_leaving_reason(data["amount"], years)
		data["amount"] = final_account.settle(self, flt(self.ksa_award_due, self.precision("amount")))
		return data

	# ``amount`` is what is left to pay, so the standard Payment Entry of HRMS pays exactly that. The cost is
	# the whole award.

	def on_submit(self):
		super().on_submit()
		if self.pay_via_salary_slip and final_account.settled(self):
			self.create_gl_entries()

	def on_cancel(self):
		if not self.pay_via_salary_slip:
			return super().on_cancel()
		final_account.cancel_additional_salaries(self)
		self.ignore_linked_doctypes = ["GL Entry", "Payment Ledger Entry", "Advance Payment Ledger Entry"]
		if final_account.settled(self):
			self.create_gl_entries(cancel=True)
		self.set_status(update=True)

	def create_additional_salary(self):
		final_account.make_additional_salaries(self)

	def create_gl_entries(self, cancel=False):
		# as payroll does: the account of a salary component has no party, whatever its type
		frappe.flags.party_not_required = bool(self.pay_via_salary_slip)
		try:
			super().create_gl_entries(cancel)
		finally:
			frappe.flags.party_not_required = False

	def get_gl_entries(self):
		settled = final_account.gl_entries(self)
		if self.pay_via_salary_slip:
			return settled
		lines = []
		if flt(self.ksa_award_total):
			lines.append(final_account.line(self, self.expense_account, "debit", self.ksa_award_total, self.payable_account))
		if flt(self.amount):
			lines.append(
				final_account.line(
					self,
					self.payable_account,
					"credit",
					self.amount,
					self.expense_account,
					party_type="Employee",
					party=self.employee,
					against_voucher_type=self.doctype,
					against_voucher=self.name,
				)
			)
		return lines + settled

	def set_status(self, update=False):
		super().set_status(update)
		on_the_slip = self.pay_via_salary_slip and flt(self.ksa_award_total) + flt(self.ksa_added)
		if self.docstatus == 1 and not flt(self.amount) and not on_the_slip and self.status != "Paid":
			self.status = "Paid"  # the balances took all of it: there is nothing left to pay
			if update:
				self.db_set("status", "Paid")

	def get_work_experience(self) -> float:
		if self.gratuity_settings.method != calc.KSA_METHOD:
			return super().get_work_experience()
		joined, left, off = self.service_dates()
		years = calc.get_service(joined, left, frappe._dict(method=calc.KSA_METHOD), off)[2]
		if years < flt(self.gratuity_settings.minimum_year_for_gratuity):
			frappe.throw(
				_("Employee: {0} have to complete minimum {1} years for gratuity").format(
					frappe.bold(self.employee), self.gratuity_settings.minimum_year_for_gratuity
				)
			)
		return years

	def service_dates(self):
		"""Joining date, relieving date, and the unpaid days taken off the service between them."""
		joined, left = frappe.db.get_value("Employee", self.employee, ["date_of_joining", "relieving_date"])
		if not left:
			frappe.throw(
				_("Please set Relieving Date for employee: {0}").format(
					frappe.bold(frappe.utils.get_link_to_form("Employee", self.employee))
				)
			)
		off = calc.get_days_off_service([self.employee], {self.employee: getdate(left)}, get_settings())
		return joined, left, off.get(self.employee, 0)

	def apply_leaving_reason(self, full, years):
		settings = get_settings()
		self.ksa_by_reason = int(by_reason(settings))
		self.ksa_full_award = full
		if not self.ksa_by_reason:
			self.ksa_award_share, self.ksa_share_by_hand, self.ksa_award_note = 100, 0, None
			return full

		if self.gratuity_settings.method == "Manual":
			text = _("{0} years").format(f"{flt(years):g}")
		else:
			years, text = calendar_service(*self.service_dates())
		reason = next((r for r in settings.leaving_reasons if r.reason == self.ksa_leaving_reason), None)
		if self.ksa_share_by_hand:
			share = flt(self.ksa_award_share)
		elif not reason:
			self.ksa_award_share, self.ksa_award_note = 100, _("Choose the reason for leaving")
			return full
		else:
			share = {FULL: 100, NONE: 0}.get(reason.award)
			if share is None:
				share = share_for(years, settings.award_steps)
		self.ksa_award_share = share
		self.ksa_award_note = " · ".join(
			x
			for x in (
				self.ksa_leaving_reason,
				_("Service: {0}").format(text),
				share_text(share),
				_("set by hand") if self.ksa_share_by_hand else None,
			)
			if x
		)
		return flt(full * share_fraction(share), self.precision("amount"))

	def validate_leaving_reason(self):
		if not self.ksa_by_reason:
			return
		if not self.ksa_leaving_reason:
			frappe.throw(_("Choose the reason for leaving"), title=_("Reason for Leaving"))
		if self.ksa_leaving_reason not in [r.reason for r in get_settings().leaving_reasons]:
			frappe.throw(
				_("{0} is not one of the reasons in KSA HR Settings").format(frappe.bold(self.ksa_leaving_reason)),
				title=_("Reason for Leaving"),
			)
		if not self.ksa_share_by_hand:
			self.ksa_exception_reason = None
			return
		if not 0 <= flt(self.ksa_award_share) <= 100:
			frappe.throw(_("The share of the award must be between 0 and 100"))
		if not (self.ksa_exception_reason or "").strip():
			frappe.throw(_("Write the reason for the exception"))
		before = self.get_doc_before_save()
		same = before and before.ksa_share_by_hand and flt(before.ksa_award_share, 2) == flt(self.ksa_award_share, 2)
		if not same and not can_override():
			frappe.throw(_("Only an HR Manager can set the share of the award by hand"), frappe.PermissionError)


def get_settings():
	return frappe.get_cached_doc(calc.SETTINGS)


def by_reason(settings):
	return settings.get("award_when_leaving") == BY_REASON


def calendar_service(joined, left, off=0):
	"""(years, text) by the calendar, the last day included. The amount is counted on 30-day months, where
	1 year, 11 months and 30 days make 2 years; the limits of Article 85 need the anniversary itself."""
	service = relativedelta(add_days(getdate(left), 1 - int(flt(off))), getdate(joined))
	part = min((service.months * 30 + service.days) / 360, 0.9999)
	text = _("{0} years {1} months {2} days").format(service.years, service.months, service.days)
	return max(service.years + part, 0), text


def share_for(years, steps):
	"""The share (%) of the last step that ``years`` reaches; nothing before the first one."""
	years, share = flt(years, 6), 0
	for step in sorted(steps, key=_order):
		if years > flt(step.years) or (years == flt(step.years) and step.condition != MORE_THAN):
			share = flt(step.share)
	return share


def _order(step):
	return flt(step.years), step.condition == MORE_THAN


def share_fraction(share):
	return THIRDS.get(flt(share, 2), flt(share) / 100)


def share_text(share):
	names = {0: _("no award"), 33.33: _("a third of the award"), 66.67: _("two thirds of the award"), 100: _("the full award")}
	return names.get(flt(share, 2)) or _("{0}% of the award").format(f"{flt(share, 2):g}")


def steps_text(steps):
	return " · ".join(
		(_("more than {0} years: {1}") if s.condition == MORE_THAN else _("from {0} years: {1}")).format(
			f"{flt(s.years):g}", share_text(s.share)
		)
		for s in sorted(steps, key=_order)
	)


def validate_rules(settings):
	"""KSA HR Settings: the two tables, checked only while they are in use."""
	if not by_reason(settings):
		return
	reasons = [(r.reason or "").strip() for r in settings.leaving_reasons]
	if not reasons:
		frappe.throw(_("Add the reasons for leaving, or use the button that fills in the Labor Law ones"))
	for row, reason in zip(settings.leaving_reasons, reasons, strict=True):
		row.reason = reason
		if reasons.count(reason) > 1:
			frappe.throw(_("Row {0}: the reason {1} is listed more than once").format(row.idx, frappe.bold(reason)))
	if any(r.award == BY_YEARS for r in settings.leaving_reasons) and not settings.award_steps:
		frappe.throw(_("Fill in Award by Years of Service, because a reason uses it"))
	seen = set()
	for row in settings.award_steps:
		if flt(row.years) < 0 or not 0 <= flt(row.share) <= 100:
			frappe.throw(_("Row {0}: years can't be negative, and the share must be between 0 and 100").format(row.idx))
		if _order(row) in seen:
			frappe.throw(_("Row {0}: the same years are listed more than once").format(row.idx))
		seen.add(_order(row))


@frappe.whitelist()
def law_rules():
	"""Labor Law Articles 80 to 87 for the two tables, in the user's language. Nothing is saved."""
	frappe.has_permission(calc.SETTINGS, "write", throw=True)
	return {
		"leaving_reasons": [{"reason": str(reason), "award": award} for reason, award in ksa_law.LEAVING_REASONS],
		"award_steps": [{"condition": c, "years": y, "share": s} for c, y, s in ksa_law.ARTICLE_85],
	}


@frappe.whitelist()
def leaving_rule(employee=None):
	"""For the Gratuity form: is the reason used, the reasons to choose from, and the resignation date."""
	frappe.has_permission("Gratuity", "read", throw=True)
	settings = get_settings()
	letter = None
	if employee and frappe.has_permission("Employee", "read", employee):
		letter = frappe.db.get_value("Employee", employee, "resignation_letter_date")
	return {
		"by_reason": by_reason(settings),
		"reasons": [r.reason for r in settings.leaving_reasons],
		"resignation_letter_date": letter,
	}
