"""Posts the Saudi accrual into standard HRMS Leave Allocations.

*Add the Days* in KSA HR Settings decides when: after the month ends, on its first day, on the
joining day of each month, or every day. The periods come from ``calc``; "month" below means one of
them.

How a month is posted (the same primitive HRMS uses for Earned Leave)::

    allocation.total_leaves_allocated += delta      (and new_leaves_allocated, kept in step)
    Leave Ledger Entry(leaves=delta, transaction=allocation)

The engine is a reconciliation, so it is safe to run again and again:

    delta = calculated entitlement for the month - days already posted for that month (log)

Only the difference is posted. Recalculating an old month after an unpaid leave was approved late
posts a ``Correction`` row (possibly negative). Nothing is posted when the difference is zero.

With Every Day a month is one log row and one ledger entry that grow each night until the month
ends (``accrued_through`` says how far it got), instead of thirty rows for each employee. Posted
months keep their own dates when the timing changes: the new timing starts on the first day that was
never posted.

Guards (each one explained in the README "Problems and fixes" section):

* no zero allocations: HRMS refuses ``total_leaves_allocated = 0`` for a normal leave type, so an
  allocation is created only when the first positive amount is due;
* never posts into an allocation made by a Leave Policy Assignment (it already holds the year);
* manual allocations (opening balances) receive accrual only after the HR confirmation tick;
* after the year rolled over into a carry-forward allocation, corrections for the old year go to
  the current allocation (HRMS has already expired and zeroed the old one);
* one employee at a time under a row lock, so two runs can't post the same month twice.
"""

from __future__ import annotations

import json
from datetime import date

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate, now_datetime, today

from ksa_leave_tickets.accrual import calc

SETTINGS = "KSA HR Settings"
LOG = "KSA Leave Accrual Log"
MANAGED_FIELD = "ksa_accrual_managed"
MIN_DELTA = 0.001


# --------------------------------------------------------------------------- settings


def get_settings() -> frappe._dict:
	doc = frappe.get_cached_doc(SETTINGS)
	s = frappe._dict(doc.as_dict())
	s.start_month = calc.month_start(getdate(s.start_month)) if s.start_month else None
	s.rules = calc.Rules(
		days_before=flt(s.days_before_threshold) or 21,
		days_after=flt(s.days_after_threshold) or 30,
		threshold_years=cint(s.threshold_years) if s.threshold_years is not None else 5,
		unpaid_method=s.unpaid_method or calc.PROPORTIONAL,
		unpaid_threshold_days=flt(s.unpaid_threshold_days),
		article_116_days=max(flt(s.article_116_days), 0) if s.article_116_days is not None else 20,
	)
	s.recheck_months = max(cint(s.recheck_months), 0)
	s.timing = s.accrual_timing if s.accrual_timing in calc.TIMINGS else calc.END_OF_MONTH
	return s


# --------------------------------------------------------------------------- leave categories

CATEGORY = "KSA Leave Category"
CATEGORY_HISTORY = "KSA Leave Category History"
CATEGORY_FIELD = "ksa_leave_categories"


def to_entitlement(category, from_date) -> calc.Entitlement:
	"""``category`` is a KSA Leave Category row (or dict). Same Days Every Year = no threshold."""
	before = flt(category.days_before_threshold)
	if cint(category.same_days_every_year):
		after, years = before, 0
	else:
		after = flt(category.days_after_threshold) or before
		years = max(cint(category.threshold_years), 0)
	return calc.Entitlement(getdate(from_date), before, after, years, category.get("leave_category") or category.name)


def get_timelines(employees) -> dict:
	"""{employee: [Entitlement, ...]} from the Annual Leave Category table on each Employee."""
	employees = [e for e in (employees or []) if e]
	if not employees:
		return {}
	rows = frappe.db.sql(
		"""select h.parent, h.from_date, h.leave_category, c.name, c.days_before_threshold,
			c.days_after_threshold, c.threshold_years, c.same_days_every_year
		from `tabKSA Leave Category History` h
		join `tabKSA Leave Category` c on c.name = h.leave_category
		where h.parenttype = 'Employee' and h.parentfield = %(field)s and h.parent in %(employees)s
			and h.from_date is not null
		order by h.parent, h.from_date, h.idx""",
		{"field": CATEGORY_FIELD, "employees": tuple(employees)},
		as_dict=True,
	)
	out = {}
	for row in rows:
		out.setdefault(row.parent, []).append(to_entitlement(row, row.from_date))
	return out


def get_timeline(employee) -> list:
	return get_timelines([employee]).get(employee, [])


def category_on(employee, on=None, settings=None) -> calc.Entitlement:
	"""The days in force for ``employee`` on ``on`` (today by default)."""
	settings = settings or get_settings()
	return calc.entitlement_on(getdate(on or today()), get_timeline(employee), settings.rules)


# --------------------------------------------------------------------------- entry points


def scheduled_run():
	"""Daily job. Does nothing unless the settings are enabled."""
	settings = get_settings()
	if not settings.enabled:
		return
	run_accrual(settings=settings, commit=True)


def enqueue_run(employees=None, from_month=None, to_month=None, reason=None):
	"""Background run. One job at a time per employee set; deduplicated by job id."""
	key = "all" if not employees else ",".join(sorted(employees))[:80]
	kwargs = dict(
		employees=employees,
		from_month=str(from_month) if from_month else None,
		to_month=str(to_month) if to_month else None,
		commit=True,
	)
	if frappe.flags.in_test:
		return run_accrual(**{**kwargs, "commit": False})
	frappe.enqueue(
		"ksa_leave_tickets.accrual.engine.run_as_admin",
		queue="long",
		timeout=3600,
		job_id=f"ksa_leave_accrual::{key}::{from_month or ''}",
		deduplicate=True,
		enqueue_after_commit=True,
		reason=reason,
		**kwargs,
	)


def run_as_admin(reason=None, **kwargs):
	"""Posting creates Leave Allocations and expires old ones; HRMS checks the user's permission
	for that, so background runs started by a leave approver run as Administrator."""
	user = frappe.session.user
	frappe.set_user("Administrator")
	try:
		return run_accrual(**kwargs)
	finally:
		frappe.set_user(user)


def run_accrual(
	as_of=None,
	employees=None,
	from_month=None,
	to_month=None,
	commit=True,
	settings=None,
) -> dict:
	"""Calculate (and in Live mode post) every month that needs it.

	Without ``from_month`` the months are: everything due since *Accrue From Month* that was never
	posted, plus the last ``recheck_months`` months.
	With ``from_month``/``to_month`` the months that touch those dates are recalculated (used after
	late changes).
	"""
	settings = settings or get_settings()
	summary = frappe._dict(
		employees=0,
		months=0,
		posted=0,
		corrections=0,
		days=0.0,
		skipped=0,
		preview=0,
		errors=0,
		rollovers=0,
	)
	problems = check_settings(settings)
	if problems:
		summary.message = "; ".join(problems)
		return summary

	as_of = getdate(as_of or today())
	first_month = settings.start_month
	if as_of < first_month:
		summary.message = _("Accrual starts in {0}").format(first_month.strftime("%Y-%m"))
		return summary

	span = None
	if from_month:
		span = (
			calc.month_start(getdate(from_month)),
			calc.month_end(getdate(to_month)) if to_month else date.max,
		)

	staff = get_employees(settings, first_month, as_of, employees)
	posted = posted_periods([e.name for e in staff], settings.annual_leave_type)
	live = settings.mode == "Live"
	need_rollover = set(missing_current_allocation(staff, settings, as_of)) if live and not span else set()

	plans = []
	for emp in staff:
		periods = plan_periods(emp, posted.get(emp.name), settings, as_of, span)
		if periods or emp.name in need_rollover:
			plans.append((emp, periods))

	if not plans:
		summary.message = _("Nothing to calculate")
		_save_summary(settings, summary, commit)
		return summary

	unpaid, excused = unpaid_for(plans, settings)
	for emp, periods in plans:
		summary.employees += 1
		savepoint = "ksa_accrual"
		if not commit:
			frappe.db.savepoint(savepoint)
		try:
			process_employee(
				emp,
				periods,
				unpaid.get(emp.name, {}),
				settings,
				summary,
				excused=excused.get(emp.name),
				posted=posted.get(emp.name),
				as_of=as_of,
				span=span,
			)
			if emp.name in need_rollover:
				ensure_current_allocation(emp, settings, as_of, summary)
			if commit:
				frappe.db.commit()  # nosemgrep: one employee per transaction
		except Exception:
			summary.errors += 1
			if commit:
				frappe.db.rollback()
			else:
				frappe.db.rollback(save_point=savepoint)
			frappe.log_error(title=f"KSA leave accrual failed for {emp.name}")
			if frappe.flags.in_test and not frappe.flags.ksa_swallow_errors:
				raise

	_save_summary(settings, summary, commit)
	return summary


def first_day(emp, settings) -> date:
	joining = getdate(emp.date_of_joining)
	return max(settings.start_month, joining if settings.timing == calc.JOINING_DAY else calc.month_start(joining))


def plan_periods(emp, posted, settings, as_of, span=None) -> list:
	"""[(Period, last day to count), ...] to calculate for one employee, oldest first."""
	posted = posted or {}
	joining = getdate(emp.date_of_joining)
	first = first_day(emp, settings)
	through = calc.granted_through(as_of, settings.timing, joining)
	recheck_from = calc.add_months(as_of, -settings.recheck_months)
	out = []
	for row in posted.values():
		if row.period.end < first:
			continue
		# a month that is still running never goes back: after a change of timing it keeps what it has
		last = row.period.end if row.period.end < as_of else min(row.period.end, max(row.through, through))
		if span or row.period.end >= recheck_from or last > row.through:
			out.append((row.period, last))

	due = through
	if emp.relieving_date:
		due = min(due, getdate(emp.relieving_date))
	covered = [(row.period.start, row.period.end) for row in posted.values()]
	for period in calc.uncovered(first, due, covered, settings.timing, joining):
		out.append((period, min(period.end, through)))

	if span:
		out = [(p, last) for p, last in out if p.start <= span[1] and p.end >= span[0]]
	return sorted(out, key=lambda x: x[0].start)


def unpaid_for(plans, settings):
	"""(unpaid, excused) maps for every employee and day in ``plans``."""
	busy = [(emp, periods) for emp, periods in plans if periods]
	if not busy:
		return {}, {}
	excused = {}
	unpaid = get_unpaid_days(
		[emp.name for emp, _periods in busy],
		min(periods[0][0].start for _emp, periods in busy),
		max(last for _emp, periods in busy for _period, last in periods),
		settings,
		excused=excused,
	)
	return unpaid, excused


def _save_summary(settings, summary, commit):
	text = _(
		"{0} employees, {1} months, {2} posted ({3} corrections, {4} days), {5} skipped, {6} preview, {7} new-year allocations, {8} errors"
	).format(
		summary.employees,
		summary.months,
		summary.posted,
		summary.corrections,
		round(summary.days, 3),
		summary.skipped,
		summary.preview,
		summary.rollovers,
		summary.errors,
	)
	if summary.get("message"):
		text = summary.message + " — " + text
	summary.text = text
	frappe.db.set_single_value(
		SETTINGS,
		{"last_run_on": now_datetime(), "last_run_summary": text},
		update_modified=False,
	)
	frappe.clear_document_cache(SETTINGS, SETTINGS)
	if commit:
		frappe.db.commit()  # nosemgrep


# --------------------------------------------------------------------------- checks


def check_settings(settings) -> list[str]:
	"""Hard problems that stop a run (the settings form refuses to save most of them)."""
	problems = []
	if not settings.annual_leave_type:
		problems.append(_("Set the Annual Leave Type"))
		return problems
	if not settings.start_month:
		problems.append(_("Set Accrue From Month"))
	lt = frappe.db.get_value(
		"Leave Type",
		settings.annual_leave_type,
		["is_earned_leave", "is_lwp", "is_compensatory"],
		as_dict=True,
	)
	if not lt:
		problems.append(_("Leave Type {0} not found").format(settings.annual_leave_type))
	else:
		if lt.is_earned_leave:
			problems.append(
				_(
					"Leave Type {0} is an Earned Leave: HRMS would accrue it too (double accrual). Untick Is Earned Leave."
				).format(settings.annual_leave_type)
			)
		if lt.is_lwp:
			problems.append(_("Leave Type {0} is Leave Without Pay").format(settings.annual_leave_type))
		if lt.is_compensatory:
			problems.append(_("Leave Type {0} is Compensatory").format(settings.annual_leave_type))
	return problems


# --------------------------------------------------------------------------- data


def get_employees(settings, first_day, last_day, only=None) -> list:
	conditions = [
		"e.date_of_joining <= %(last_day)s",
		"ifnull(e.ksa_exclude_from_accrual, 0) = 0",
		"""(e.status = 'Active' and (e.relieving_date is null or e.relieving_date >= %(first_day)s)
			or (e.status = 'Left' and e.relieving_date >= %(first_day)s))""",
	]
	values = {"first_day": first_day, "last_day": last_day}
	if settings.company:
		conditions.append("e.company = %(company)s")
		values["company"] = settings.company
	if only:
		conditions.append("e.name in %(only)s")
		values["only"] = tuple(only)
	return frappe.db.sql(
		f"""select e.name, e.employee_name, e.company, e.date_of_joining, e.relieving_date,
			e.ksa_service_start_date
		from `tabEmployee` e where {" and ".join(conditions)} order by e.name""",
		values,
		as_dict=True,
	)


def posted_periods(employees, leave_type) -> dict[str, dict]:
	"""{employee: {period start: what is posted for that period}}. ``row`` is the newest log row."""
	if not employees:
		return {}
	rows = frappe.db.sql(
		f"""select l.name, l.employee, l.period_start, l.period_end, l.days_in_period, l.accrued_days,
			l.accrued_through, l.leave_allocation, l.leave_ledger_entry, e.from_date available_from
		from `tab{LOG}` l
		left join `tabLeave Ledger Entry` e on e.name = l.leave_ledger_entry
		where l.employee in %s and l.leave_type = %s and l.status = 'Posted'
		order by l.employee, l.period_start, l.creation, l.name""",
		(tuple(employees), leave_type),
		as_dict=True,
	)
	out: dict[str, dict] = {}
	for r in rows:
		start, end = getdate(r.period_start), getdate(r.period_end)
		through = getdate(r.accrued_through) if r.accrued_through else end
		found = out.setdefault(r.employee, {}).get(start)
		if not found:
			found = out[r.employee][start] = frappe._dict(
				period=calc.Period(start, end, cint(r.days_in_period) or (end - start).days + 1),
				total=0.0,
				through=through,
				parts=[],
			)
		found.total = flt(found.total + flt(r.accrued_days), calc.PRECISION)
		found.through = max(found.through, through)
		found.row = r
		found.parts.append((flt(r.accrued_days), getdate(r.available_from) if r.available_from else None))
	return out


def unpaid_leave_types(settings) -> dict[str, float]:
	"""Leave Type -> unpaid weight of one day."""
	weights = {}
	for lt in frappe.get_all(
		"Leave Type",
		filters={"is_lwp": 1},
		pluck="name",
	):
		weights[lt] = 1.0
	if settings.count_partial_pay_leave:
		for lt in frappe.get_all(
			"Leave Type",
			filters={"is_ppl": 1},
			fields=["name", "fraction_of_daily_salary_per_leave"],
		):
			weights.setdefault(lt.name, min(max(1 - flt(lt.fraction_of_daily_salary_per_leave), 0), 1))
	return weights


def get_unpaid_days(employees, start: date, end: date, settings, excused: dict | None = None) -> dict[str, dict]:
	"""employee -> {date: unpaid weight}. Calendar days covered by approved unpaid leave
	(and, if enabled, partially paid leave and absences). Overlaps keep the largest weight.

	With the Article 116 method the first N days of each Leave Without Pay are not unpaid days;
	they are put in ``excused`` (employee -> {date: weight}) when a dict is passed, for the breakdown.
	"""
	out: dict[str, dict] = {}
	if not employees:
		return out
	article_116 = settings.rules.unpaid_method == calc.ARTICLE_116
	lwp_types = set(frappe.get_all("Leave Type", filters={"is_lwp": 1}, pluck="name")) if article_116 else set()
	allowance = flt(settings.rules.article_116_days)
	# a leave that started up to 2N+1 days before the window can still have free days in it
	# (half days count 0.5); anything earlier has used them all before the window starts
	lookback = add_days(start, -int(2 * allowance + 2)) if article_116 else start

	def mark(emp, day, weight):
		if weight <= 0:
			return
		days = out.setdefault(emp, {})
		days[day] = min(max(days.get(day, 0), weight), 1.0)

	weights = unpaid_leave_types(settings)
	if weights:
		apps = frappe.get_all(
			"Leave Application",
			filters={
				"employee": ("in", employees),
				"leave_type": ("in", list(weights)),
				"docstatus": 1,
				"status": "Approved",
				"from_date": ("<=", end),
				"to_date": (">=", lookback),
			},
			fields=["employee", "leave_type", "from_date", "to_date", "half_day", "half_day_date"],
		)
		lwp_days: dict[str, dict] = {}
		for app in apps:
			lwp = app.leave_type in lwp_types
			day = max(getdate(app.from_date), lookback if lwp else start)
			last = min(getdate(app.to_date), end)
			single = getdate(app.from_date) == getdate(app.to_date)
			half_day = getdate(app.half_day_date) if app.half_day_date else None
			while day <= last:
				weight = weights[app.leave_type]
				if cint(app.half_day) and (single or half_day == day):
					weight *= 0.5
				if lwp:
					days = lwp_days.setdefault(app.employee, {})
					days[day] = max(days.get(day, 0), weight)
				elif day >= start:
					mark(app.employee, day, weight)
				day = add_days(day, 1)
		for emp, days in lwp_days.items():
			still_unpaid, free = calc.split_article_116(days, allowance)
			for day, weight in still_unpaid.items():
				if day >= start:
					mark(emp, day, weight)
			if excused is not None:
				free = {d: w for d, w in free.items() if d >= start}
				if free:
					excused[emp] = free

	if settings.count_absent_as_unpaid:
		for att in frappe.get_all(
			"Attendance",
			filters={
				"employee": ("in", employees),
				"docstatus": 1,
				"status": ("in", ["Absent", "Half Day"]),
				"attendance_date": ("between", [start, end]),
			},
			fields=["employee", "attendance_date", "status", "leave_type"],
		):
			if att.status == "Absent":
				mark(att.employee, getdate(att.attendance_date), 1.0)
			elif not att.leave_type:
				mark(att.employee, getdate(att.attendance_date), 0.5)
	return out


# --------------------------------------------------------------------------- per employee


def process_employee(emp, periods, unpaid, settings, summary, excused=None, posted=None, as_of=None, span=None):
	# serialize runs per employee: the second run waits here, then sees what the first posted
	frappe.db.sql("select name from `tabEmployee` where name = %s for update", emp.name)
	now = posted_periods([emp.name], settings.annual_leave_type).get(emp.name)
	if now != posted:
		periods = plan_periods(emp, now, settings, as_of, span)
		fresh_unpaid, fresh_excused = unpaid_for([(emp, periods)], settings)
		unpaid, excused = fresh_unpaid.get(emp.name, {}), fresh_excused.get(emp.name)
	posted = now or {}
	joining = getdate(emp.date_of_joining)
	service_start = getdate(emp.ksa_service_start_date) if emp.ksa_service_start_date else joining
	relieving = getdate(emp.relieving_date) if emp.relieving_date else None
	timeline = get_timeline(emp.name)

	for period, last in periods:
		summary.months += 1
		res = calc.accrue_period(
			period,
			joining_date=joining,
			service_start=service_start,
			relieving_date=relieving,
			unpaid=unpaid,
			rules=settings.rules,
			excused=excused,
			timeline=timeline,
			through=last,
		)
		# the balance shows the days from this date on
		early = settings.timing in (calc.START_OF_MONTH, calc.EVERY_DAY)
		res.available_from = period.start if early else min(period.end, as_of)
		frappe.db.delete(
			LOG,
			{
				"employee": emp.name,
				"period_start": ("<=", period.end),
				"period_end": (">=", period.start),
				"status": ("in", ["Preview", "Skipped"]),
			},
		)
		already = posted.get(period.start)
		delta = flt(res.accrued - (already.total if already else 0), calc.PRECISION)
		if settings.mode != "Live":
			note = _("Already posted {0}").format(already.total) if already else ""
			insert_log(emp, settings, res, delta, "Preview", remarks=note)
			summary.preview += 1
			continue
		growing = already.row if already and already.through < period.end else None
		if already and abs(delta) < MIN_DELTA:
			if growing and last > already.through:
				update_log(growing, res)
			continue
		if abs(delta) < MIN_DELTA:
			if last < period.end:
				continue  # nothing due so far, and the month is still running
			# nothing due (fully unpaid month, or not employed): record it so the month counts as done
			insert_log(emp, settings, res, 0, "Posted", remarks=_("Nothing to post"))
			summary.posted += 1
			continue
		entry_type = "Correction" if already and not growing else "Accrual"
		post_delta(emp, settings, res, delta, entry_type, summary, growing=growing)


def insert_log(emp, settings, res, delta, status, entry_type="Accrual", remarks="", allocation=None, ledger=None):
	doc = frappe.get_doc(
		{
			"doctype": LOG,
			"employee": emp.name,
			"employee_name": emp.employee_name,
			"company": emp.company,
			"leave_type": settings.annual_leave_type,
			"period_start": res.period_start,
			"period_end": res.period_end,
			"accrued_through": res.through,
			"entry_type": entry_type,
			"status": status,
			"month_total": res.accrued,
			"accrued_days": delta,
			"gross_days": res.gross,
			"deduction_days": res.deduction,
			"days_in_period": res.days_in_period,
			"employed_days": res.employed_days,
			"unpaid_days": res.unpaid_days,
			"service_years": res.service_years,
			"monthly_rate": res.monthly_rate,
			"rate_change_date": res.rate_change_date,
			"breakdown": res.breakdown,
			"leave_allocation": allocation,
			"leave_ledger_entry": ledger,
			"posted_on": now_datetime() if status == "Posted" else None,
			"remarks": remarks,
		}
	)
	doc.flags.ignore_permissions = True
	doc.flags.ignore_links = True
	doc.insert()
	return doc


def update_log(row, res, delta=0):
	"""The month is still running (Every Day): its row grows with it."""
	frappe.db.set_value(
		LOG,
		row.name,
		{
			"accrued_days": flt(flt(row.accrued_days) + delta, calc.PRECISION),
			"accrued_through": res.through,
			"month_total": res.accrued,
			"gross_days": res.gross,
			"deduction_days": res.deduction,
			"employed_days": res.employed_days,
			"unpaid_days": res.unpaid_days,
			"service_years": res.service_years,
			"monthly_rate": res.monthly_rate,
			"rate_change_date": res.rate_change_date,
			"breakdown": res.breakdown,
			"posted_on": now_datetime(),
		},
		update_modified=False,
	)


# --------------------------------------------------------------------------- posting


def allocation_period(settings, emp, month: date):
	"""(from_date, to_date) of the allocation that should hold ``month``."""
	if settings.allocation_period == "Leave Period":
		period = frappe.db.get_value(
			"Leave Period",
			{
				"company": emp.company,
				"is_active": 1,
				"from_date": ("<=", calc.month_end(month)),
				"to_date": (">=", calc.month_end(month)),
			},
			["from_date", "to_date"],
			as_dict=True,
		)
		if not period:
			return None, None
		start, end = getdate(period.from_date), getdate(period.to_date)
	else:
		start, end = date(month.year, 1, 1), date(month.year, 12, 31)
	return max(start, getdate(emp.date_of_joining)), end


def find_target_allocation(emp, settings, period_end: date):
	"""(allocation, rolled over): the allocation a month's days belong to, or None when one must be
	created.

	If a newer carry-forward allocation exists, HRMS already moved the old balance into it and
	zeroed the old allocation, so the days go to the newest one."""
	common = {"employee": emp.name, "leave_type": settings.annual_leave_type, "docstatus": 1}
	fields = ["name", "from_date", "to_date", "leave_policy_assignment", MANAGED_FIELD, "expired", "carry_forward"]
	covering = frappe.get_all(
		"Leave Allocation",
		filters={**common, "from_date": ("<=", period_end), "to_date": (">=", period_end)},
		fields=fields,
		order_by="from_date desc",
		limit=1,
	)
	covering = covering[0] if covering else None
	if covering and refusal(covering, settings):
		return covering, False  # its year is already complete, also after the balance was carried forward
	newer = frappe.get_all(
		"Leave Allocation",
		filters={**common, "from_date": (">", period_end), "carry_forward": 1},
		fields=fields,
		order_by="from_date desc",
		limit=1,
	)
	return (newer[0], True) if newer else (covering, False)


def refusal(allocation, settings) -> str | None:
	"""Why the accrual stays out of ``allocation``."""
	if allocation.leave_policy_assignment:
		return _(
			"Allocation {0} comes from Leave Policy Assignment {1}, which already grants the yearly days. Not adding accrual on top (double count)."
		).format(allocation.name, allocation.leave_policy_assignment)
	if not allocation.get(MANAGED_FIELD) and not settings.accept_existing_allocations:
		return _(
			"Allocation {0} was made by hand. Check it, then tick 'Add accrual to existing manual allocations' in KSA HR Settings."
		).format(allocation.name)
	return None


def post_delta(emp, settings, res, delta, entry_type, summary, growing=None):
	leave_type = settings.annual_leave_type
	target, rolled_over = find_target_allocation(emp, settings, res.period_end)

	def skip(reason):
		insert_log(emp, settings, res, delta, "Skipped", entry_type=entry_type, remarks=reason)
		summary.skipped += 1

	reason = target and refusal(target, settings)
	if reason:
		return skip(reason)

	remark = ""
	if target and target.expired and not rolled_over:
		# HRMS's nightly expiry closed this period (and zeroed its totals) before the month was
		# posted. Unused days move to the next period only through a carry-forward allocation.
		carry = cint(frappe.db.get_value("Leave Type", leave_type, "is_carry_forward"))
		if not carry or delta <= 0:
			return skip(_("Allocation {0} is already expired; the period is closed").format(target.name))
		next_day = getdate(add_days(target.to_date, 1))
		allocation, ledger, error = create_allocation(emp, settings, res, delta, for_date=next_day)
		if error:
			return skip(error)
		remark = _("Period already expired: posted to the new carry-forward allocation {0}").format(allocation)
	elif not target:
		if delta <= 0:
			return skip(_("No allocation to correct"))
		allocation, ledger, error = create_allocation(emp, settings, res, delta)
		if error:
			return skip(error)
		remark = _("New allocation {0}").format(allocation)
	else:
		allocation = target.name
		delta, cap_note = apply_max_allowed(target.name, leave_type, delta)
		if abs(delta) < MIN_DELTA:
			return skip(cap_note)
		if growing and growing.leave_ledger_entry and growing.leave_allocation == target.name:
			grow_ledger_entry(target.name, growing.leave_ledger_entry, delta)
			update_log(growing, res, delta)
			summary.posted += 1
			summary.days += delta
			return
		from_date = max(res.available_from, getdate(target.from_date))
		ledger = add_to_allocation(target.name, delta, from_date, res)
		remark = cap_note or ""
		if rolled_over:
			remark = (
				remark + " " + _("Year already carried forward: posted to the current allocation {0}").format(target.name)
			).strip()

	insert_log(
		emp,
		settings,
		res,
		delta,
		"Posted",
		entry_type=entry_type,
		remarks=remark,
		allocation=allocation,
		ledger=ledger,
	)
	summary.posted += 1
	summary.days += delta
	if entry_type == "Correction":
		summary.corrections += 1


def apply_max_allowed(allocation, leave_type, delta):
	"""Respect Leave Type 'Maximum Leave Allocation Allowed', like HRMS earned leave does."""
	max_allowed = flt(frappe.db.get_value("Leave Type", leave_type, "max_leaves_allowed"))
	if not max_allowed or delta <= 0:
		return delta, ""
	total = flt(frappe.db.get_value("Leave Allocation", allocation, "total_leaves_allocated"))
	room = flt(max_allowed - total, calc.PRECISION)
	if room >= delta:
		return delta, ""
	return max(room, 0), _("Capped by Maximum Leave Allocation Allowed ({0}) on Leave Type {1}").format(
		max_allowed, leave_type
	)


def raise_totals(doc, delta):
	# never fewer than 3 decimals: 0.058 a day rounded to 2 would drift by most of a day in a year
	precision = max(cint(doc.precision("total_leaves_allocated")), calc.PRECISION)
	# keep new_leaves_allocated equal to the non carry-forward ledger total, so a later manual edit
	# of 'New Leaves Allocated' adds exactly the difference the user typed (HRMS on_update_after_submit)
	frappe.db.set_value(
		"Leave Allocation",
		doc.name,
		{
			"total_leaves_allocated": flt(flt(doc.total_leaves_allocated) + delta, precision),
			"new_leaves_allocated": flt(flt(doc.new_leaves_allocated) + delta, precision),
		},
		update_modified=False,
	)


def grow_ledger_entry(allocation, ledger, delta):
	"""Every Day: add to the month's ledger entry instead of writing one entry each night."""
	raise_totals(frappe.get_doc("Leave Allocation", allocation), delta)
	leaves = flt(frappe.db.get_value("Leave Ledger Entry", ledger, "leaves"))
	frappe.db.set_value(
		"Leave Ledger Entry", ledger, "leaves", flt(leaves + delta, calc.PRECISION), update_modified=False
	)


def add_to_allocation(allocation, delta, from_date, res):
	doc = frappe.get_doc("Leave Allocation", allocation)
	raise_totals(doc, delta)
	ledger = frappe.get_doc(
		{
			"doctype": "Leave Ledger Entry",
			"employee": doc.employee,
			"employee_name": doc.employee_name,
			"leave_type": doc.leave_type,
			"transaction_type": "Leave Allocation",
			"transaction_name": doc.name,
			"leaves": delta,
			"from_date": from_date,
			"to_date": doc.to_date,
			"is_carry_forward": 0,
			"is_expired": 0,
			"is_lwp": 0,
			"company": doc.company,
		}
	)
	ledger.flags.ignore_permissions = True
	ledger.submit()
	doc.add_comment(
		"Info",
		_("KSA accrual {0} for {1}: {2}").format(
			"+" + str(delta) if delta > 0 else delta, calc.period_label(res.period_start, res.period_end), res.breakdown
		),
	)
	return ledger.name


def create_allocation(emp, settings, res, delta, for_date=None):
	"""Create and submit the allocation for the period containing ``for_date`` (default: the
	month's end) with ``delta`` as its first new leaves. ``delta`` may be 0 only when a carried
	forward balance makes the total positive (HRMS refuses a zero total)."""
	for_date = for_date or res.period_end
	from_date, to_date = allocation_period(settings, emp, for_date)
	if not from_date:
		return None, None, _("No active Leave Period covers {0} for company {1}").format(for_date, emp.company)
	carry_forward = cint(frappe.db.get_value("Leave Type", settings.annual_leave_type, "is_carry_forward"))
	doc = frappe.get_doc(
		{
			"doctype": "Leave Allocation",
			"employee": emp.name,
			"company": emp.company,
			"leave_type": settings.annual_leave_type,
			"from_date": from_date,
			"to_date": to_date,
			"new_leaves_allocated": delta,
			"carry_forward": carry_forward,
			"description": _("KSA accrual (created by KSA Leave Tickets)"),
			MANAGED_FIELD: 1,
		}
	)
	doc.flags.ignore_permissions = True
	messages = len(getattr(frappe.local, "message_log", None) or [])
	frappe.db.savepoint("ksa_new_allocation")
	try:
		doc.insert()
		doc.submit()
	except frappe.ValidationError as e:
		frappe.db.rollback(save_point="ksa_new_allocation")
		if getattr(frappe.local, "message_log", None):
			del frappe.local.message_log[messages:]
		return None, None, _("HRMS refused the new allocation: {0}").format(frappe.utils.strip_html(str(e)))
	ledger = frappe.db.get_value(
		"Leave Ledger Entry",
		{"transaction_type": "Leave Allocation", "transaction_name": doc.name, "is_carry_forward": 0, "docstatus": 1},
		"name",
	)
	if res:
		doc.add_comment(
			"Info",
			_("Created by KSA accrual for {0}: {1}").format(
				calc.period_label(res.period_start, res.period_end), res.breakdown
			),
		)
	return doc.name, ledger, None


def missing_current_allocation(staff, settings, as_of) -> list[str]:
	"""Active employees with no allocation covering today (typically on the first days of a year)."""
	names = [
		e.name
		for e in staff
		if getdate(e.date_of_joining) <= as_of and (not e.relieving_date or getdate(e.relieving_date) >= as_of)
	]
	if not names:
		return []
	covered = set(
		frappe.get_all(
			"Leave Allocation",
			filters={
				"employee": ("in", names),
				"leave_type": settings.annual_leave_type,
				"docstatus": 1,
				"from_date": ("<=", as_of),
				"to_date": (">=", as_of),
			},
			pluck="employee",
		)
	)
	return [n for n in names if n not in covered]


def ensure_current_allocation(emp, settings, as_of, summary):
	"""New period, no allocation yet: create it now with the carried-forward balance, so the
	employee can use last year's days in January instead of waiting for January's accrual."""
	leave_type = settings.annual_leave_type
	if not cint(frappe.db.get_value("Leave Type", leave_type, "is_carry_forward")):
		return
	if not frappe.db.exists(
		"Leave Allocation",
		{"employee": emp.name, "leave_type": leave_type, "docstatus": 1, "to_date": ("<", as_of)},
	):
		return
	if frappe.db.exists(
		"Leave Allocation",
		{
			"employee": emp.name,
			"leave_type": leave_type,
			"docstatus": 1,
			"from_date": ("<=", as_of),
			"to_date": (">=", as_of),
		},
	):
		return  # created meanwhile by this run (a month was posted into the new period)
	from_date, _to = allocation_period(settings, emp, as_of)
	if not from_date:
		return
	from hrms.hr.doctype.leave_allocation.leave_allocation import get_carry_forwarded_leaves

	if flt(get_carry_forwarded_leaves(emp.name, leave_type, from_date, carry_forward=1)) <= 0:
		return  # nothing to carry; HRMS would refuse a zero allocation anyway
	allocation, _ledger, error = create_allocation(emp, settings, None, 0, for_date=as_of)
	if allocation:
		summary.rollovers += 1
	elif error:
		frappe.log_error(title=f"KSA leave accrual: new-year allocation for {emp.name}", message=error)


# --------------------------------------------------------------------------- earned, not posted yet


def is_live_for(emp, settings, leave_type):
	return bool(
		settings.enabled
		and settings.mode == "Live"
		and settings.start_month
		and settings.annual_leave_type == leave_type
		and not emp.ksa_exclude_from_accrual
		and (not settings.company or settings.company == emp.company)
	)


def unposted_accrual(emp, settings, leave_type, until):
	"""(days, lines): accrual up to ``until`` minus what the balance on that date already has.
	``emp`` needs name, company, date_of_joining, relieving_date and the two KSA fields."""
	return unposted_accruals([emp], settings, leave_type, {emp.name: until}).get(emp.name, (0.0, []))


def unposted_accruals(employees, settings, leave_type, until: dict) -> dict:
	"""``unposted_accrual`` for many employees at once. ``until``: {employee: date}."""
	staff = []
	for emp in employees:
		if not is_live_for(emp, settings, leave_type):
			continue
		last = getdate(until[emp.name])
		relieving = min(last, getdate(emp.relieving_date)) if emp.relieving_date else last
		first = first_day(emp, settings)
		if first <= relieving:
			staff.append((emp, first, relieving, last))
	if not staff:
		return {}
	names = [emp.name for emp, *_dates in staff]
	all_posted = posted_periods(names, leave_type)
	refused = refused_spans(names, settings)
	timelines = get_timelines(names)
	excused = {}
	unpaid = get_unpaid_days(names, min(x[1] for x in staff), max(x[3] for x in staff), settings, excused=excused)

	out = {}
	for emp, first, relieving, last in staff:
		joining = getdate(emp.date_of_joining)
		posted = {
			start: row
			for start, row in (all_posted.get(emp.name) or {}).items()
			if start <= last and row.period.end >= first
		}
		covered = [(row.period.start, row.period.end) for row in posted.values()]
		periods = [row.period for row in posted.values()]
		periods += calc.uncovered(first, relieving, covered, settings.timing, joining)
		total, lines, reasons = 0.0, [], {}
		for period in sorted(periods, key=lambda p: p.start):
			row = posted.get(period.start)
			reason = None if row else next((r for a, b, r in refused.get(emp.name, []) if a <= period.end <= b), None)
			if reason:
				reasons[reason] = True  # the accrual never adds this month: see find_target_allocation
				continue
			res = calc.accrue_period(
				period,
				joining_date=joining,
				service_start=getdate(emp.ksa_service_start_date) if emp.ksa_service_start_date else joining,
				relieving_date=relieving,
				unpaid=unpaid.get(emp.name, {}),
				rules=settings.rules,
				excused=excused.get(emp.name),
				timeline=timelines.get(emp.name, []),
				through=last,
			)
			# days posted with a later date (the month's last day) are not in the balance on ``last``
			done = sum(days for days, since in row.parts if not since or since <= last) if row else 0
			delta = flt(res.accrued - done, calc.PRECISION)
			if abs(delta) < MIN_DELTA:
				continue
			total += delta
			lines.append(f"{calc.period_label(period.start, period.end)}: {delta:+g} ({res.breakdown})")
		out[emp.name] = (flt(total, calc.PRECISION), lines + list(reasons))
	return out


def refused_spans(employees, settings) -> dict:
	"""{employee: [(from, to, why)]} of the allocations the accrual stays out of, the newest first."""
	out = {}
	for row in frappe.get_all(
		"Leave Allocation",
		filters={"employee": ("in", employees), "leave_type": settings.annual_leave_type, "docstatus": 1},
		fields=["name", "employee", "from_date", "to_date", "leave_policy_assignment", MANAGED_FIELD],
		order_by="from_date desc",
	):
		reason = refusal(row, settings)
		if reason:
			out.setdefault(row.employee, []).append((getdate(row.from_date), getdate(row.to_date), reason))
	return out


# --------------------------------------------------------------------------- pre-flight


def highest_category_days() -> list:
	return [
		max(flt(c.days_before_threshold), 0 if c.same_days_every_year else flt(c.days_after_threshold))
		for c in frappe.get_all(
			CATEGORY, fields=["days_before_threshold", "days_after_threshold", "same_days_every_year"]
		)
	]


@frappe.whitelist()
def preflight() -> dict:
	"""Shown on the settings form before switching to Live."""
	frappe.only_for(("HR Manager", "System Manager"))
	settings = get_settings()
	out = {"errors": check_settings(settings), "warnings": [], "info": [], "allocations": []}
	lt_name = settings.annual_leave_type
	if not lt_name or not frappe.db.exists("Leave Type", lt_name):
		return out
	lt = frappe.get_cached_doc("Leave Type", lt_name)
	most_days = max([flt(settings.days_after_threshold), flt(settings.days_before_threshold)] + highest_category_days())
	if flt(lt.max_leaves_allowed) and flt(lt.max_leaves_allowed) < most_days:
		out["warnings"].append(
			_(
				"Maximum Leave Allocation Allowed on {0} is {1}, below {2}: accrual will stop at the cap. Set it to 0 unless that is intended."
			).format(lt_name, lt.max_leaves_allowed, most_days)
		)
	if not lt.is_carry_forward:
		out["info"].append(_("{0} is not carried forward: unused days lapse at the end of each allocation period.").format(lt_name))
	if lt.allow_negative:
		out["info"].append(_("{0} allows a negative balance.").format(lt_name))
	if not unpaid_leave_types(settings):
		out["warnings"].append(_("No Leave Type is marked Is Leave Without Pay, so unpaid leave can't be detected."))
	if settings.allocation_period == "Leave Period" and not frappe.db.exists("Leave Period", {"is_active": 1}):
		out["errors"].append(_("Allocation Period is Leave Period but there is no active Leave Period."))

	start = settings.start_month or calc.month_start(getdate(today()))
	rows = frappe.db.sql(
		f"""select a.name, a.employee, a.employee_name, a.from_date, a.to_date, a.total_leaves_allocated,
			a.leave_policy_assignment, ifnull(a.{MANAGED_FIELD}, 0) managed
		from `tabLeave Allocation` a
		where a.leave_type = %s and a.docstatus = 1 and a.to_date >= %s
		order by a.leave_policy_assignment is null, a.employee""",
		(lt_name, start),
		as_dict=True,
	)
	policy = [r for r in rows if r.leave_policy_assignment]
	manual = [r for r in rows if not r.leave_policy_assignment and not r.managed]
	if policy:
		out["warnings"].append(
			_(
				"{0} allocation(s) come from a Leave Policy. They already hold the yearly days, so those months are skipped (no double count). Exclude these employees or cancel the policy allocations."
			).format(len(policy))
		)
	if manual and not settings.accept_existing_allocations:
		out["warnings"].append(
			_(
				"{0} manual allocation(s) exist from {1}. They will be skipped until you tick 'Add accrual to existing manual allocations'. Make sure they hold only opening balances."
			).format(len(manual), start)
		)
	out["allocations"] = [
		{
			"name": r.name,
			"employee": r.employee,
			"employee_name": r.employee_name,
			"from_date": str(r.from_date),
			"to_date": str(r.to_date),
			"total": flt(r.total_leaves_allocated),
			"kind": "policy" if r.leave_policy_assignment else ("managed" if r.managed else "manual"),
		}
		for r in (policy + manual)[:200]
	]
	payroll = frappe.db.get_single_value("Payroll Settings", "payroll_based_on")
	out["info"].append(_("Payroll is based on {0}.").format(_(payroll or "Leave")))
	return out


@frappe.whitelist()
def run_now(from_month=None):
	frappe.only_for(("HR Manager", "System Manager"))
	settings = get_settings()
	problems = check_settings(settings)
	if problems or not settings.enabled:
		frappe.throw("<br>".join(problems or [_("Enable the accrual first")]))
	result = enqueue_run(from_month=from_month or None, reason="manual")
	if result is not None:
		return result
	return {"queued": True}


@frappe.whitelist()
def explain(employee, month):
	"""Calculation for one employee and the month that contains a date, without writing anything."""
	frappe.has_permission("Employee", "read", employee, throw=True)
	settings = get_settings()
	day = getdate(month)
	emp = frappe.db.get_value(
		"Employee",
		employee,
		["name", "employee_name", "company", "date_of_joining", "relieving_date", "ksa_service_start_date"],
		as_dict=True,
	)
	joining = getdate(emp.date_of_joining)
	posted = posted_periods([employee], settings.annual_leave_type).get(employee) or {}
	row = next((r for r in posted.values() if r.period.start <= day <= r.period.end), None)
	period = row.period if row else calc.period_of(day, settings.timing, joining)
	excused = {}
	unpaid = get_unpaid_days([employee], period.start, period.end, settings, excused=excused).get(employee, {})
	res = calc.accrue_period(
		period,
		joining_date=joining,
		service_start=getdate(emp.ksa_service_start_date or joining),
		relieving_date=getdate(emp.relieving_date) if emp.relieving_date else None,
		unpaid=unpaid,
		rules=settings.rules,
		excused=excused.get(employee),
		timeline=get_timeline(employee),
	)
	return {
		"month": calc.period_label(period.start, period.end),
		"accrued": res.accrued,
		"posted": row.total if row else 0,
		"added_until": str(row.through) if row and row.through < period.end else None,
		"unpaid_days": res.unpaid_days,
		"excused_days": res.excused_days,
		"breakdown": res.breakdown,
		"segments": json.loads(json.dumps(res.segments)),
	}
