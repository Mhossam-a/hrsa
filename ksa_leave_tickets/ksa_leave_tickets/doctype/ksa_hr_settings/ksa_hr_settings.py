import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, getdate, today

from ksa_leave_tickets.accrual import calc
from ksa_leave_tickets.contracts import company
from ksa_leave_tickets.insurance import setup as insurance
from ksa_leave_tickets.ksa_end_of_service import award
from ksa_leave_tickets.ksa_end_of_service import calculation as eosb
from ksa_leave_tickets.ksa_mobile_app import settings as mobile
from ksa_leave_tickets.leaves import setup as leaves

ACCOUNT_FIELDS = (
	"default_expense_account",
	"default_provision_account",
	"leave_expense_account",
	"leave_provision_account",
	"opening_counter_account",
)


class KSAHRSettings(Document):
	def validate(self):
		mobile.validate(self)
		if not self.flags.mobile_only:
			self.validate_hr_rules()

	def on_update(self):
		frappe.local.ess_hub_layouts = {}  # per-request cache of the mobile forms

	def validate_hr_rules(self):
		if self.start_month:
			self.start_month = calc.month_start(getdate(self.start_month))
		elif self.enabled:
			# default: accrual starts with the month after activation
			self.start_month = calc.add_months(getdate(today()), 1)

		if flt(self.days_before_threshold) <= 0 or flt(self.days_after_threshold) <= 0:
			frappe.throw(_("Days per year must be more than zero"))
		if flt(self.days_before_threshold) > 366 or flt(self.days_after_threshold) > 366:
			frappe.throw(_("Days per year can't be more than 366"))
		if cint(self.threshold_years) < 0:
			frappe.throw(_("Threshold years can't be negative"))
		if not 0 <= cint(self.recheck_months) <= 24:
			frappe.throw(_("Recheck Last N Months must be between 0 and 24"))
		if self.unpaid_method in (calc.THRESHOLD, calc.STOP_ABOVE) and flt(self.unpaid_threshold_days) < 0:
			frappe.throw(_("Unpaid days threshold can't be negative"))
		uses_116 = self.unpaid_method == calc.ARTICLE_116 or self.service_unpaid_days == eosb.ARTICLE_116
		if uses_116 and not 0 <= flt(self.article_116_days) <= 366:
			frappe.throw(_("Days of each unpaid leave that still accrue must be between 0 and 366"))
		if not 0 <= cint(self.min_service_months) <= 120:
			frappe.throw(_("Minimum service before annual leave must be between 0 and 120 months"))
		if not 1 <= cint(self.wage_days_in_month or 30) <= 31:
			frappe.throw(_("Days in a Month must be between 1 and 31"))
		self.wage_days_in_month = cint(self.wage_days_in_month) or 30
		if not 0 <= cint(self.payday) <= 31:
			frappe.throw(_("Payday must be a day of the month, or 0 for the last day"))
		if cint(self.advance_min_leave_days) < 0:
			frappe.throw(_("Only for Leaves of at Least (Days) can't be negative"))
		for field in ("leave_payout_component", "credits_component"):
			if self.get(field) and frappe.db.get_value("Salary Component", self.get(field), "type") != "Earning":
				frappe.throw(_("{0} must be an Earning component").format(frappe.bold(self.get(field))))
		if self.debts_component and frappe.db.get_value("Salary Component", self.debts_component, "type") != "Deduction":
			frappe.throw(_("{0} must be a Deduction component").format(frappe.bold(self.debts_component)))

		self.accrual_timing = self.accrual_timing or calc.END_OF_MONTH
		self.validate_leave_type()
		self.validate_posted_history()
		self.explain_new_timing()
		self.validate_company_accounts()
		award.validate_rules(self)
		insurance.validate(self)
		leaves.validate(self)
		company.validate(self)
		if self.enabled and self.mode == "Live":
			self.validate_live()

	def validate_leave_type(self):
		if not self.annual_leave_type:
			return
		lt = frappe.db.get_value(
			"Leave Type",
			self.annual_leave_type,
			["is_earned_leave", "is_lwp", "is_compensatory"],
			as_dict=True,
		)
		if lt.is_earned_leave:
			frappe.throw(
				_(
					"{0} is an Earned Leave. HRMS would add its own monthly days on top of this accrual. Untick 'Is Earned Leave' on the Leave Type, or choose another one."
				).format(frappe.bold(self.annual_leave_type))
			)
		if lt.is_lwp:
			frappe.throw(_("{0} is Leave Without Pay").format(self.annual_leave_type))
		if lt.is_compensatory:
			frappe.throw(_("{0} is a Compensatory leave type").format(self.annual_leave_type))

	def validate_posted_history(self):
		before = self.get_doc_before_save()
		if not before or not before.annual_leave_type or before.annual_leave_type == self.annual_leave_type:
			return
		if frappe.db.exists(
			"KSA Leave Accrual Log", {"leave_type": before.annual_leave_type, "status": "Posted", "accrued_days": ("!=", 0)}
		):
			frappe.throw(
				_(
					"Days were already posted to {0}. Changing the leave type now would split the balance in two. Cancel those allocations first, or keep the leave type."
				).format(frappe.bold(before.annual_leave_type))
			)

	def explain_new_timing(self):
		before = self.get_doc_before_save()
		if not before or (before.accrual_timing or calc.END_OF_MONTH) == self.accrual_timing:
			return
		if frappe.db.exists("KSA Leave Accrual Log", {"status": "Posted"}):
			frappe.msgprint(
				_(
					"Days already in the balances stay as they are. The new timing starts from the first day that was not added yet, so nothing is counted twice."
				),
				indicator="blue",
				alert=True,
			)

	def validate_company_accounts(self):
		leave_post = eosb.leave_mode(self) == eosb.LEAVE_POST
		opening_post = eosb.opening_mode(self) == eosb.OPENING_POST
		seen = set()
		for row in self.company_accounts or []:
			if row.company in seen:
				frappe.throw(_("Row {0}: company {1} is listed more than once").format(row.idx, row.company))
			seen.add(row.company)

			for field in ACCOUNT_FIELDS:
				account = row.get(field)
				if not account:
					continue
				info = frappe.db.get_value("Account", account, ["company", "is_group"], as_dict=True)
				if not info or info.company != row.company:
					frappe.throw(_("Row {0}: account {1} does not belong to company {2}").format(row.idx, account, row.company))
				if info.is_group:
					frappe.throw(_("Row {0}: account {1} is a group account").format(row.idx, account))

			if bool(row.default_expense_account) != bool(row.default_provision_account):
				frappe.throw(
					_("Row {0}: set both the default EOSB expense account and the default EOSB provision account, or neither").format(
						row.idx
					)
				)
			if leave_post and not (row.leave_expense_account and row.leave_provision_account):
				frappe.throw(
					_("Row {0}: Leave Expense Account and Leave Provision Account are required because leave is set to Calculate and post").format(
						row.idx
					)
				)
			if opening_post and not row.opening_counter_account:
				frappe.throw(
					_("Row {0}: Opening Counter Account is required because the opening provision is set to Post entry").format(
						row.idx
					)
				)

	def validate_live(self):
		before = self.get_doc_before_save()
		turning_live = not before or before.mode != "Live" or not before.enabled
		if not turning_live:
			return
		from ksa_leave_tickets.accrual.engine import check_settings, get_settings

		settings = get_settings()
		settings.update(self.as_dict())
		problems = check_settings(settings)
		if problems:
			frappe.throw("<br>".join(problems), title=_("Can't switch to Live"))
		frappe.msgprint(
			_(
				"Live mode: the next run posts days to Leave Allocations. Review the pre-flight list below first, then use 'Run Now' or wait for the nightly run."
			),
			indicator="green",
			alert=True,
		)
