"""What the Labor Law says about each of these leaves, checked when a request is saved.

HRMS checks the balance. These rules are about the event: Hajj once and after two years of service,
the days of one marriage or one death, and leaves for women or for men only. An HR Manager may
save an exception, and it is then approved as usual."""

import frappe
from frappe import _
from frappe.utils import add_years, flt, getdate, today

from ksa_leave_tickets import ksa_law
from ksa_leave_tickets.accrual.usage import can_override
from ksa_leave_tickets.leaves import APPLICATION, EACH_TIME, HAJJ, LEAVES, SICK, gender_of, kind_of, types_of
from ksa_leave_tickets.leaves.sick import number


def validate(doc, method=None):
	if doc.docstatus == 2 or doc.status in ("Rejected", "Cancelled"):
		return
	kind = kind_of(doc.leave_type)
	if not kind or kind not in LEAVES or not changed(doc):
		return
	problem = problem_with(doc, kind)
	if not problem:
		return
	if can_override():
		frappe.msgprint(
			problem + " " + _("Saved because you are an HR Manager (exception)."), title=_(doc.leave_type), indicator="orange"
		)
	else:
		frappe.throw(problem, title=_(doc.leave_type))


def changed(doc):
	"""An approver can approve an exception HR already accepted."""
	before = doc.get_doc_before_save()
	if doc.is_new() or not before:
		return True
	return (
		doc.employee != before.employee
		or doc.leave_type != before.leave_type
		or getdate(doc.from_date) != getdate(before.from_date)
		or getdate(doc.to_date) != getdate(before.to_date)
	)


def wrong_gender(kind, gender, leave_type):
	who = LEAVES[kind].who
	if not who or not gender or gender == who:
		return None
	text = _("{0} is for women only.") if who == ksa_law.WOMEN else _("{0} is for men only.")
	return text.format(_(leave_type))


def problem_with(doc, kind):
	wrong = wrong_gender(kind, gender_of(doc.employee), doc.leave_type)
	if wrong:
		return wrong
	if kind == HAJJ:
		problem = hajj_problem(doc.employee, doc.from_date, exclude=doc.name)
		if problem:
			return problem
	days = days_each_time(doc.employee, doc.leave_type, doc.from_date, kind)
	if days and flt(doc.total_leave_days) > days:
		return _("{0}: the days of one request are at most {1}, and this one has {2}.").format(
			_(doc.leave_type), number(days), number(doc.total_leave_days)
		)
	return None


def hajj_from(employee):
	"""The first day of Hajj leave: after two continuous years of service (Article 114)."""
	emp = frappe.db.get_value("Employee", employee, ["date_of_joining", "ksa_service_start_date"], as_dict=True)
	start = emp and (emp.ksa_service_start_date or emp.date_of_joining)
	return getdate(add_years(start, ksa_law.HAJJ_SERVICE_YEARS)) if start else None


def hajj_taken(employee, exclude=None):
	"""The employee's Hajj leave, approved or waiting for approval."""
	types = types_of(HAJJ)
	return types and frappe.db.get_value(
		APPLICATION,
		{
			"employee": employee,
			"leave_type": ("in", types),
			"docstatus": ("<", 2),
			"status": ("in", ["Open", "Approved"]),
			"name": ("!=", exclude or ""),
		},
		["name", "from_date"],
		as_dict=True,
	)


def hajj_problem(employee, on, exclude=None):
	first = hajj_from(employee)
	if first and getdate(on) < first:
		return _("Hajj leave starts after two years of service: from {0}.").format(frappe.format(first, "Date"))
	taken = hajj_taken(employee, exclude)
	if taken:
		return _("Hajj leave is given once in the whole service, and it was taken on {0} ({1}).").format(
			frappe.format(taken.from_date, "Date"), taken.name
		)
	return None


def days_each_time(employee, leave_type, on, kind):
	"""The days of one event: from the policy of the employee when it gives more or less than the law."""
	if kind not in EACH_TIME:
		return 0
	given = frappe.db.get_value(
		"Leave Allocation",
		{"employee": employee, "leave_type": leave_type, "docstatus": 1, "from_date": ("<=", on), "to_date": (">=", on)},
		["leave_policy", "new_leaves_allocated"],
		as_dict=True,
	)
	if given and given.leave_policy:
		days = frappe.db.get_value("Leave Policy Detail", {"parent": given.leave_policy, "leave_type": leave_type}, "annual_allocation")
		return flt(days) or LEAVES[kind].days
	return max(flt(given.new_leaves_allocated) if given else 0, LEAVES[kind].days)


def not_for(employee) -> set:
	"""Leave types with a balance the employee can't use now, so the employee's pages leave them out:
	Hajj before two years of service, or after it was taken."""
	types = types_of(HAJJ)
	return set(types) if types and hajj_problem(employee, today()) else set()


def validate_type(doc, method=None):
	"""Leave Type: the app works out the sick pay, so HRMS must not take the days off as well."""
	if doc.get("ksa_law_leave") == SICK and (doc.is_lwp or doc.is_ppl):
		frappe.throw(
			_("The sick pay is worked out from the days, so {0} can't be a leave without pay or a partially paid one.").format(
				frappe.bold(doc.leave_type_name)
			)
		)
