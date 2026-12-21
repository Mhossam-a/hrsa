"""Annual leave days for a group of employees.

An employee's categories live in the Annual Leave Category table on the Employee (category + From
Date). The accrual uses, for each day, the last row starting on or before it; before the first row,
or with no rows, it uses the days in KSA Leave Settings (the Labor Law default, 21 then 30).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, getdate, today

from ksa_leave_tickets.accrual import calc
from ksa_leave_tickets.accrual.engine import CATEGORY_FIELD, CATEGORY_HISTORY, get_settings, get_timelines

LAW_DAYS = 21
LAW_DAYS_AFTER = 30
LAW_YEARS = 5
DAY_FIELDS = ("days_before_threshold", "days_after_threshold", "threshold_years", "same_days_every_year")


class KSALeaveCategory(Document):
	def validate(self):
		if cint(self.same_days_every_year):
			self.days_after_threshold = self.days_before_threshold
			self.threshold_years = 0
		for field in ("days_before_threshold", "days_after_threshold"):
			if not 0 < flt(self.get(field)) <= 366:
				frappe.throw(_("{0} must be more than 0 and at most 366.").format(_(self.meta.get_label(field))))
		if cint(self.threshold_years) < 0:
			frappe.throw(_("Threshold (Years of Service) can't be negative."))
		self.warn_below_law()

	def warn_below_law(self):
		"""Labor Law Article 109: at least 21 days, and 30 after 5 continuous years. A contract may
		give more, never less, so this is a warning (for an approved exception), not a block."""
		after_five = flt(self.days_after_threshold) if cint(self.threshold_years) <= LAW_YEARS else flt(self.days_before_threshold)
		if flt(self.days_before_threshold) < LAW_DAYS or after_five < LAW_DAYS_AFTER:
			frappe.msgprint(
				_(
					"Below Labor Law Article 109 (at least {0} days a year, and {1} days after {2} years of service). Use this category only for a case you can justify."
				).format(LAW_DAYS, LAW_DAYS_AFTER, LAW_YEARS),
				title=_("Below the Labor Law minimum"),
				indicator="orange",
			)

	def on_update(self):
		before = self.get_doc_before_save()
		if not before or all(flt(before.get(f)) == flt(self.get(f)) for f in DAY_FIELDS):
			return
		count = recalculate_members(self.name, reason=f"KSA Leave Category {self.name} changed")
		if count:
			frappe.msgprint(
				_("The days changed: accrual will be recalculated for {0} employee(s) from the date they joined this category.").format(count),
				indicator="blue",
				alert=True,
			)


def recalculate_members(category, reason):
	from ksa_leave_tickets.accrual.events import _recalculate

	rows = frappe.db.sql(
		f"""select parent, min(from_date) from_date from `tab{CATEGORY_HISTORY}`
		where parenttype = 'Employee' and parentfield = %s and leave_category = %s group by parent""",
		(CATEGORY_FIELD, category),
		as_dict=True,
	)
	for row in rows:
		_recalculate(row.parent, row.from_date, today(), reason=reason)
	return len(rows)


@frappe.whitelist()
def get_members(category):
	"""Active employees whose category today is ``category``, for the form."""
	frappe.has_permission("KSA Leave Category", "read", category, throw=True)
	parents = frappe.get_all(
		CATEGORY_HISTORY,
		filters={"parenttype": "Employee", "parentfield": CATEGORY_FIELD, "leave_category": category},
		pluck="parent",
		distinct=True,
	)
	if not parents:
		return {"current": 0, "employees": []}
	active = frappe.get_all(
		"Employee", filters={"name": ("in", parents), "status": "Active"}, fields=["name", "employee_name"]
	)
	settings = get_settings()
	timelines = get_timelines([e.name for e in active])
	on = getdate(today())
	current = [e for e in active if calc.entitlement_on(on, timelines.get(e.name), settings.rules).category == category]
	return {"current": len(current), "employees": current[:20]}


@frappe.whitelist()
def assign(category, from_date, reason=None, filters=None, only_without_category=0):
	"""Add ``category`` from ``from_date`` to every active employee matching ``filters``."""
	frappe.only_for(("HR Manager", "System Manager"))
	if not frappe.db.exists("KSA Leave Category", category):
		frappe.throw(_("Leave Category {0} not found.").format(category))
	from_date = getdate(from_date)
	filters = frappe.parse_json(filters) if filters else {}
	allowed = ("company", "department", "designation", "grade", "employment_type", "branch")
	conditions = {"status": "Active"}
	conditions.update({k: v for k, v in filters.items() if k in allowed and v})
	added, skipped, failed = 0, 0, []
	for name in frappe.get_all("Employee", filters=conditions, pluck="name"):
		emp = frappe.get_doc("Employee", name)
		rows = emp.get(CATEGORY_FIELD) or []
		if (cint(only_without_category) and rows) or any(
			r.leave_category == category and getdate(r.from_date) == from_date for r in rows
		):
			skipped += 1
			continue
		emp.append(CATEGORY_FIELD, {"leave_category": category, "from_date": from_date, "reason": reason})
		try:
			emp.save()
			added += 1
		except Exception as e:
			frappe.clear_last_message()
			failed.append(f"{name}: {frappe.utils.strip_html(str(e))[:140]}")
	return {"added": added, "skipped": skipped, "failed": failed}
