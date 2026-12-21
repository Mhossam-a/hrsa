"""Document events that keep the accrual log in step with what happens in HRMS."""

import frappe
from frappe import _
from frappe.utils import add_days, cint, getdate, today

from ksa_leave_tickets.accrual import calc
from ksa_leave_tickets.accrual.engine import LOG, enqueue_run, get_settings


def _active_settings():
	try:
		settings = get_settings()
	except frappe.DoesNotExistError:
		return None
	if not settings.enabled or not settings.annual_leave_type or not settings.start_month:
		return None
	return settings


def _recalculate(employee, from_date, to_date, reason):
	"""Recalculate the completed months touched by a change, from the first affected month."""
	settings = _active_settings()
	if not settings:
		return
	last_completed = calc.add_months(getdate(today()), -1)
	first = max(calc.month_start(getdate(from_date)), settings.start_month)
	last = min(calc.month_start(getdate(to_date)), last_completed)
	if first > last:
		return  # only future or current months: the normal monthly run will see the change
	if not frappe.db.exists(LOG, {"employee": employee, "period_start": (">=", first)}):
		return  # nothing calculated for those months yet
	enqueue_run(employees=[employee], from_month=first, to_month=last, reason=reason)


def on_allocation_cancel(doc, method=None):
	"""HRMS deletes the ledger entries of a cancelled allocation, so our posted rows no longer
	exist in the balance. Mark them Reversed; the next run posts those months again."""
	rows = frappe.get_all(LOG, filters={"leave_allocation": doc.name, "status": "Posted"}, pluck="name")
	for name in rows:
		frappe.db.set_value(
			LOG,
			name,
			{
				"status": "Reversed",
				"remarks": _("Leave Allocation {0} was cancelled").format(doc.name),
			},
			update_modified=False,
		)
	if rows:
		frappe.msgprint(
			_(
				"{0} KSA accrual entries were linked to this allocation and are now marked Reversed. The next accrual run will post those months again."
			).format(len(rows)),
			indicator="orange",
			alert=True,
		)


def _is_unpaid_leave(leave_type, settings):
	values = frappe.get_cached_value("Leave Type", leave_type, ["is_lwp", "is_ppl"], as_dict=True) or {}
	return cint(values.get("is_lwp")) or (cint(values.get("is_ppl")) and settings.count_partial_pay_leave)


def on_leave_application_change(doc, method=None):
	settings = _active_settings()
	if not settings or not doc.leave_type or not _is_unpaid_leave(doc.leave_type, settings):
		return
	to_date = getdate(doc.to_date)
	if settings.rules.unpaid_method == calc.ARTICLE_116 and cint(
		frappe.get_cached_value("Leave Type", doc.leave_type, "is_lwp")
	):
		# a leave right after this one may gain or lose its free days (Article 116)
		to_date = add_days(to_date, int(2 * settings.rules.article_116_days + 2))
	_recalculate(doc.employee, doc.from_date, to_date, reason=f"{doc.doctype} {doc.name} {method}")


def on_attendance_change(doc, method=None):
	settings = _active_settings()
	if not settings or not settings.count_absent_as_unpaid or doc.status not in ("Absent", "Half Day"):
		return
	_recalculate(doc.employee, doc.attendance_date, doc.attendance_date, reason=f"Attendance {doc.name} {method}")


def validate_employee_categories(doc, method=None):
	"""Annual Leave Category rows: sorted by From Date, one row per date."""
	rows = doc.get("ksa_leave_categories") or []
	if not rows:
		return
	seen = set()
	for row in rows:
		if not row.from_date:
			frappe.throw(_("Row {0} of Annual Leave Category needs a From Date.").format(row.idx))
		key = getdate(row.from_date)
		if key in seen:
			frappe.throw(_("Two annual leave categories start on {0}. Keep one row per date.").format(frappe.format(key, "Date")))
		seen.add(key)
	rows.sort(key=lambda r: getdate(r.from_date))
	for i, row in enumerate(rows, 1):
		row.idx = i


def _category_rows(doc):
	return {(r.leave_category, str(getdate(r.from_date))) for r in (doc.get("ksa_leave_categories") or []) if r.from_date}


def on_employee_update(doc, method=None):
	"""Joining, relieving or service start date, or the leave categories changed: recalculate from
	the earliest affected month."""
	before = doc.get_doc_before_save()
	if not before:
		return
	changed = [
		d
		for field in ("date_of_joining", "relieving_date", "ksa_service_start_date")
		if (doc.get(field) or None) != (before.get(field) or None)
		for d in (doc.get(field), before.get(field))
		if d
	]
	changed += [d for _category, d in _category_rows(doc) ^ _category_rows(before)]
	if not changed:
		return
	_recalculate(doc.name, min(getdate(d) for d in changed), today(), reason="Employee dates or leave category changed")
