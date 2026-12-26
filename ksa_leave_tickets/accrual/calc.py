"""Pure accrual arithmetic. No database access, so every rule here is unit-tested directly.

For one employee and one period (a calendar month, or a month counted from the joining day)::

    accrued = sum over each day d of the period:  rate(d) / N * employed(d) * (1 - unpaid(d))

* ``rate(d)``     monthly rate on that day: ``days_before / 12`` until the service anniversary
                  that completes ``threshold_years``, ``days_after / 12`` from that day on.
                  The three numbers come from the employee's leave category on that day (a dated
                  ``timeline`` of ``Entitlement``), or from the settings when no category applies.
* ``N``           number of days in the full period (28 to 31).
* ``employed(d)`` 1 between the date of joining and the relieving date, 0 outside.
* ``unpaid(d)``   0 to 1: 1 for a full unpaid day, 0.5 for a half day.

``Whole Month Only``, ``Threshold`` and ``Stop Above Threshold`` change how the unpaid part is applied; see ``accrue_month``.
``Article 116`` is proportional, but the first N days of each unpaid leave are not unpaid days at
all (the contract is suspended only beyond them); ``split_article_116`` removes them first.

When the days reach the balance is a separate choice (``TIMINGS``). It decides the periods and the
last day counted, never the size of a day, so every choice gives the same days over a year.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, timedelta

PRECISION = 3
EPSILON = 1e-9

PROPORTIONAL = "Proportional"
WHOLE_MONTH = "Whole Month Only"
THRESHOLD = "Threshold"
STOP_ABOVE = "Stop Above Threshold"
ARTICLE_116 = "Article 116"
METHODS = (PROPORTIONAL, WHOLE_MONTH, THRESHOLD, STOP_ABOVE, ARTICLE_116)

END_OF_MONTH = "End of the Month"
START_OF_MONTH = "Start of the Month"
JOINING_DAY = "Joining Day of Each Month"
EVERY_DAY = "Every Day"
TIMINGS = (END_OF_MONTH, START_OF_MONTH, JOINING_DAY, EVERY_DAY)


@dataclass
class Rules:
	days_before: float = 21.0
	days_after: float = 30.0
	threshold_years: int = 5
	unpaid_method: str = PROPORTIONAL
	unpaid_threshold_days: float = 0.0
	article_116_days: float = 20.0


@dataclass
class Entitlement:
	"""Annual leave days of one leave category, in force from ``from_date``."""

	from_date: date
	days_before: float
	days_after: float
	threshold_years: int
	category: str = ""


def entitlement_on(day: date, timeline: list | None, rules: Rules) -> Entitlement:
	"""The category in force on ``day``: the last timeline row starting on or before it.
	Before the first row (or with no timeline) the settings' days apply."""
	current = None
	for row in timeline or ():
		if row.from_date <= day:
			current = row
		else:
			break
	if current is None:
		return Entitlement(date.min, rules.days_before, rules.days_after, int(rules.threshold_years))
	return current


def sort_timeline(timeline) -> list:
	return sorted(timeline or [], key=lambda r: r.from_date)


@dataclass
class MonthResult:
	period_start: date
	period_end: date
	days_in_period: int
	through: date | None = None
	employed_days: float = 0.0
	unpaid_days: float = 0.0
	service_years: int = 0
	monthly_rate: float = 0.0
	rate_change_date: date | None = None
	gross: float = 0.0
	deduction: float = 0.0
	accrued: float = 0.0
	excused_days: float = 0.0
	available_from: date | None = None  # set by the engine: when the days enter the balance
	breakdown: str = ""
	segments: list = field(default_factory=list)


def month_start(d: date) -> date:
	return date(d.year, d.month, 1)


def month_end(d: date) -> date:
	return date(d.year, d.month, calendar.monthrange(d.year, d.month)[1])


def add_months(d: date, months: int) -> date:
	"""First day of the month ``months`` away from the month of ``d``."""
	index = d.year * 12 + (d.month - 1) + months
	return date(index // 12, index % 12 + 1, 1)


def iter_months(first: date, last: date):
	"""Month starts from the month of ``first`` to the month of ``last``, inclusive."""
	current, stop = month_start(first), month_start(last)
	while current <= stop:
		yield current
		current = add_months(current, 1)


def add_years(d: date, years: int) -> date:
	"""Anniversary date. 29 February falls on 28 February in non-leap years."""
	try:
		return d.replace(year=d.year + years)
	except ValueError:
		return d.replace(year=d.year + years, day=28)


@dataclass(frozen=True)
class Period:
	"""Days ``start`` to ``end``. One day is worth the monthly rate divided by ``days``: the length of
	the period, or of the whole month when this is only a part of it (see ``piece``)."""

	start: date
	end: date
	days: int


def service_month(day: date, joining: date) -> tuple[date, date]:
	"""First and last day of the month of service that contains ``day``. Joined on the 31st: the
	month starts on the last day of shorter months."""

	def anchor(index: int) -> date:
		first = add_months(joining, index)
		return first.replace(day=min(joining.day, month_end(first).day))

	index = (day.year - joining.year) * 12 + day.month - joining.month
	if anchor(index) > day:
		index -= 1
	return anchor(index), anchor(index + 1) - timedelta(days=1)


def period_of(day: date, timing: str, joining: date) -> Period:
	start, end = service_month(day, joining) if timing == JOINING_DAY else (month_start(day), month_end(day))
	return Period(start, end, (end - start).days + 1)


def granted_through(on: date, timing: str, joining: date) -> date:
	"""The last day whose entitlement is in the balance on ``on``."""
	if timing == START_OF_MONTH:
		return month_end(on)
	if timing == EVERY_DAY:
		return on - timedelta(days=1)  # the nightly run adds the day that has just ended
	return period_of(on, timing, joining).start - timedelta(days=1)


def piece(start: date, end: date, full: Period) -> Period:
	"""``full``, or the part of it that is left. A part inside one calendar month is a share of that
	month, so it and the days before it, posted by calendar month, add up to one whole month."""
	if (start, end) == (full.start, full.end):
		return full
	same_month = month_start(start) == month_start(end)
	return Period(start, end, month_end(start).day if same_month else full.days)


def uncovered(first: date, last: date, covered, timing: str, joining: date) -> list[Period]:
	"""The periods between ``first`` and ``last`` without the days in ``covered`` ((start, end)
	pairs, already posted). This is what makes changing the timing safe: the new periods start on
	the first day that was never posted, so no day is counted twice and none is lost."""
	covered = sorted(covered)
	out = []
	day = first
	while day <= last:
		full = period_of(day, timing, joining)
		start = day
		for a, b in covered:
			if b < start or a > full.end:
				continue
			if a > start:
				out.append(piece(start, a - timedelta(days=1), full))
			start = b + timedelta(days=1)
		if start <= full.end:
			out.append(piece(start, full.end, full))
		day = full.end + timedelta(days=1)
	return [p for p in out if p.start <= last]


def period_label(start: date, end: date) -> str:
	"""2026-03 for a whole calendar month, otherwise both dates."""
	if start == month_start(start) and end == month_end(start):
		return start.strftime("%Y-%m")
	return f"{start} : {end}"


def completed_years(start: date, on: date) -> int:
	if on < start:
		return 0
	years = on.year - start.year
	if add_years(start, years) > on:
		years -= 1
	return max(years, 0)


def accrue_month(
	period: date,
	joining_date: date,
	service_start: date | None = None,
	relieving_date: date | None = None,
	unpaid: dict | None = None,
	rules: Rules | None = None,
	excused: dict | None = None,
	timeline: list | None = None,
) -> MonthResult:
	"""Accrual for the calendar month that contains ``period``. See ``accrue_period``."""
	return accrue_period(
		period_of(period, END_OF_MONTH, joining_date),
		joining_date,
		service_start=service_start,
		relieving_date=relieving_date,
		unpaid=unpaid,
		rules=rules,
		excused=excused,
		timeline=timeline,
	)


def accrue_period(
	period: Period,
	joining_date: date,
	service_start: date | None = None,
	relieving_date: date | None = None,
	unpaid: dict | None = None,
	rules: Rules | None = None,
	excused: dict | None = None,
	timeline: list | None = None,
	through: date | None = None,
) -> MonthResult:
	"""Accrual for the days of ``period`` up to ``through`` (the whole period when it is empty).

	``timeline`` is the employee's leave categories (``Entitlement`` rows, any order). Days before
	the first row, or every day when it is empty, use the days in ``rules``.

	``unpaid`` maps a date to its unpaid weight (0 to 1). Days outside employment are ignored even
	if they appear in the map. ``excused`` (Article 116 only) maps a date to the part of an unpaid
	leave that still accrues; it is already left out of ``unpaid`` and is only reported.
	"""
	rules = rules or Rules()
	if rules.unpaid_method not in METHODS:
		raise ValueError(f"Unknown unpaid method {rules.unpaid_method!r}")
	unpaid = unpaid or {}
	excused = excused or {}
	service_start = service_start or joining_date

	start, n = period.start, period.days
	end = min(period.end, through) if through else period.end
	res = MonthResult(period_start=start, period_end=period.end, days_in_period=n, through=end)

	timeline = sort_timeline(timeline)

	def rate_on(day: date) -> float:
		ent = entitlement_on(day, timeline, rules)
		if day >= add_years(service_start, int(ent.threshold_years)):
			return float(ent.days_after) / 12.0
		return float(ent.days_before) / 12.0

	# group days into segments with the same (rate, unpaid weight) so the breakdown stays readable
	segments: dict[tuple[float, float], int] = {}
	day = start
	previous_rate = rate_on(start)
	while day <= end:
		rate = rate_on(day)
		if res.rate_change_date is None and day > start and rate != previous_rate:
			res.rate_change_date = day
		previous_rate = rate
		employed = day >= joining_date and (relieving_date is None or day <= relieving_date)
		if employed:
			weight = min(max(float(unpaid.get(day, 0) or 0), 0.0), 1.0)
			res.employed_days += 1
			res.unpaid_days += weight
			res.gross += rate / n
			res.deduction += rate / n * weight
			res.excused_days += min(max(float(excused.get(day, 0) or 0), 0.0), 1.0)
			segments[(rate, weight)] = segments.get((rate, weight), 0) + 1
		day += timedelta(days=1)

	res.service_years = completed_years(service_start, end)
	res.monthly_rate = rate_on(end)

	if res.employed_days <= 0:
		res.accrued = 0.0
	elif rules.unpaid_method in (PROPORTIONAL, ARTICLE_116):
		res.accrued = res.gross - res.deduction
	elif rules.unpaid_method == WHOLE_MONTH:
		# deduct only when every employed day of the month was fully unpaid
		res.deduction = res.gross if res.unpaid_days >= res.employed_days - EPSILON else 0.0
		res.accrued = res.gross - res.deduction
	elif rules.unpaid_method == STOP_ABOVE:
		# up to N unpaid days in the month change nothing; more than N and the month accrues nothing
		limit = max(float(rules.unpaid_threshold_days or 0), 0.0)
		res.deduction = res.gross if res.unpaid_days > limit + EPSILON else 0.0
		res.accrued = res.gross - res.deduction
	else:  # THRESHOLD: the first N unpaid days of the month do not reduce the accrual
		limit = max(float(rules.unpaid_threshold_days or 0), 0.0)
		if res.unpaid_days <= limit + EPSILON:
			res.deduction = 0.0
		else:
			res.deduction = res.deduction * (res.unpaid_days - limit) / res.unpaid_days
		res.accrued = res.gross - res.deduction

	res.gross = round(res.gross, PRECISION)
	res.deduction = round(res.deduction, PRECISION)
	res.accrued = round(max(res.accrued, 0.0), PRECISION)
	res.unpaid_days = round(res.unpaid_days, 2)
	res.excused_days = round(res.excused_days, 2)
	res.segments = [
		{"days": days, "monthly_rate": round(rate, 4), "unpaid_weight": weight}
		for (rate, weight), days in sorted(segments.items())
	]
	res.breakdown = describe(res, rules)
	return res


def describe(res: MonthResult, rules: Rules) -> str:
	if not res.segments:
		return "Not employed in this month"
	parts = []
	for seg in res.segments:
		text = f"{seg['days']} d × {seg['monthly_rate']:g}/{res.days_in_period}"
		if seg["unpaid_weight"]:
			text += f" × (1 − {seg['unpaid_weight']:g} unpaid)"
		parts.append(text)
	line = " + ".join(parts)
	if rules.unpaid_method == ARTICLE_116:
		if res.excused_days:
			line += f" [{ARTICLE_116}: {res.excused_days:g} unpaid d still accrue]"
	elif rules.unpaid_method != PROPORTIONAL and res.unpaid_days:
		line += f" [{rules.unpaid_method}: unpaid {res.unpaid_days:g} d, deduction {res.deduction:g}]"
	return f"{line} = {res.accrued:g}"


def split_article_116(days: dict, allowance: float) -> tuple[dict, dict]:
	"""Article 116 of the Labor Law: during an unpaid leave the contract is suspended only for the
	days beyond ``allowance`` (20 unless agreed otherwise).

	``days`` maps each date of unpaid leave to its weight (1, or 0.5 for a half day). Consecutive
	dates are one leave, so applications that follow each other with no day between can't be split
	to reset the count. Within each leave the first ``allowance`` days (by weight) are excused.

	Returns ``(unpaid, excused)``: what still stops the accrual, and what doesn't.
	"""
	allowance = max(float(allowance or 0), 0.0)
	unpaid: dict = {}
	excused: dict = {}
	used, previous = 0.0, None
	for day in sorted(days):
		weight = min(max(float(days[day] or 0), 0.0), 1.0)
		if previous is None or day != previous + timedelta(days=1):
			used = 0.0  # a new leave starts
		free = min(weight, max(allowance - used, 0.0))
		used += weight
		previous = day
		if free > EPSILON:
			excused[day] = round(free, 6)
		if weight - free > EPSILON:
			unpaid[day] = round(weight - free, 6)
	return unpaid, excused
