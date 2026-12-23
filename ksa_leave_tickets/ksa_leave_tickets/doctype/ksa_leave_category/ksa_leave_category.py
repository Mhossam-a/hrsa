"""Annual leave days for a group of employees.

An employee's categories live in the Annual Leave Category table on the Employee (category + From
Date). The accrual uses, for each day, the last row starting on or before it; before the first row,
or with no rows, it uses the days in KSA HR Settings (the Labor Law default, 21 then 30).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, getdate, today

from ksa_leave_tickets import ksa_law
from ksa_leave_tickets.accrual import calc
from ksa_leave_tickets.accrual.engine import CATEGORY_FIELD, CATEGORY_HISTORY, get_settings, get_timelines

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
			frappe.throw(_("Years of service can't be negative."))
		self.warn_below_law()

	def warn_below_law(self):
		"""Labor Law Article 109: at least 21 days, and 30 after 5 continuous years. A contract may
		give more, never less, so this is a warning (for an approved exception), not a block."""
		state = ksa_law.yearly_days_state(self.days_before_threshold, self.days_after_threshold, self.threshold_years)
		if state == ksa_law.LESS:
			frappe.msgprint(
				_(
					"Below Labor Law Article 109 (at least {0} days a year, and {1} days after {2} years of service). Use this category only for a case you can justify."
				).format(ksa_law.ANNUAL_DAYS, ksa_law.ANNUAL_DAYS_LONG, ksa_law.LONG_SERVICE_YEARS),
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


def active_employees():
	"""Active employees, each with the category of today (empty: the days of the settings) and the
	days a year it gives them now."""
	rows = frappe.get_all(
		"Employee",
		filters={"status": "Active"},
		fields=["name", "employee_name", "company", "department", "designation", "date_of_joining", "ksa_service_start_date"],
		order_by="employee_name",
	)
	on, settings = getdate(today()), get_settings()
	timelines = get_timelines([e.name for e in rows])
	for e in rows:
		rule = calc.entitlement_on(on, timelines.get(e.name), settings.rules)
		start = getdate(e.pop("ksa_service_start_date") or e.date_of_joining)
		long_service = on >= calc.add_years(start, cint(rule.threshold_years))
		e.category = rule.category
		e.days = rule.days_after if long_service else rule.days_before
		e.has_category = bool(timelines.get(e.name))
	return rows


@frappe.whitelist()
def overview():
	"""For KSA HR Settings: every category with its days and its number of employees, and how many
	follow the days of the settings."""
	frappe.has_permission("KSA Leave Category", "read", throw=True)
	count = {}
	for e in active_employees():
		count[e.category] = count.get(e.category, 0) + 1
	categories = frappe.get_list("KSA Leave Category", fields=["name", *DAY_FIELDS], order_by="name", limit=0)
	for c in categories:
		c.employees = count.get(c.name, 0)
	return {"categories": categories, "others": count.get("", 0)}


@frappe.whitelist()
def get_members(category):
	"""Active employees whose category today is ``category``, for the form."""
	frappe.has_permission("KSA Leave Category", "read", category, throw=True)
	members = [{"name": e.name, "employee_name": e.employee_name} for e in active_employees() if e.category == category]
	return {"current": len(members), "employees": members[:20]}


@frappe.whitelist()
def employees_to_choose():
	frappe.only_for(("HR Manager", "System Manager"))
	return active_employees()


@frappe.whitelist()
def add_category(category_name, days, same_days_every_year=1, days_after=None, years=None, employees=None, from_date=None):
	"""Create a category and put the chosen employees in it, in one step."""
	frappe.only_for(("HR Manager", "System Manager"))
	doc = frappe.get_doc(
		{
			"doctype": "KSA Leave Category",
			"category_name": category_name,
			"days_before_threshold": flt(days),
			"same_days_every_year": cint(same_days_every_year),
			"days_after_threshold": flt(days_after or days),
			"threshold_years": cint(years),
		}
	).insert()
	return {"category": doc.name, **assign(doc.name, employees, from_date)}


@frappe.whitelist()
def assign(category, employees, from_date=None, reason=None):
	"""Put ``employees`` in ``category`` from ``from_date``. Without a date it applies since each one
	joined: only for employees who have no category yet, so a history is never rewritten."""
	frappe.only_for(("HR Manager", "System Manager"))
	if not frappe.db.exists("KSA Leave Category", category):
		frappe.throw(_("Leave Category {0} not found.").format(category))
	added, failed = 0, []
	for name in frappe.parse_json(employees) or []:
		emp = frappe.get_doc("Employee", name)
		label = f"{emp.employee_name} ({name})"
		rows = emp.get(CATEGORY_FIELD) or []
		start = getdate(from_date or emp.date_of_joining)
		if rows and not from_date:
			failed.append(_("{0}: has a category already. Choose the date the new one starts.").format(label))
			continue
		if any(getdate(r.from_date) == start for r in rows):
			failed.append(_("{0}: another category starts on the same date.").format(label))
			continue
		emp.append(CATEGORY_FIELD, {"leave_category": category, "from_date": start, "reason": reason})
		try:
			emp.save()
			added += 1
		except Exception as e:
			frappe.clear_last_message()
			failed.append(f"{label}: {frappe.utils.strip_html(str(e))[:140]}")
	return {"added": added, "failed": failed}
