"""Pure accrual arithmetic. No database access, so every rule here is unit-tested directly.

For one employee and one calendar month::

    accrued = sum over each day d of the month:  rate(d) / N * employed(d) * (1 - unpaid(d))

* ``rate(d)``     monthly rate on that day: ``days_before / 12`` until the service anniversary
                  that completes ``threshold_years``, ``days_after / 12`` from that day on.
* ``N``           number of days in the month (28 to 31).
* ``employed(d)`` 1 between the date of joining and the relieving date, 0 outside.
* ``unpaid(d)``   0 to 1: 1 for a full unpaid day, 0.5 for a half day.

``Whole Month Only`` and ``Threshold`` change how the unpaid part is applied; see ``accrue_month``.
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
METHODS = (PROPORTIONAL, WHOLE_MONTH, THRESHOLD)


@dataclass
class Rules:
	days_before: float = 21.0
	days_after: float = 30.0
	threshold_years: int = 5
	unpaid_method: str = PROPORTIONAL
	unpaid_threshold_days: float = 0.0


@dataclass
class MonthResult:
	period_start: date
	period_end: date
	days_in_period: int
	employed_days: float = 0.0
	unpaid_days: float = 0.0
	service_years: int = 0
	monthly_rate: float = 0.0
	rate_change_date: date | None = None
	gross: float = 0.0
	deduction: float = 0.0
	accrued: float = 0.0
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
) -> MonthResult:
	"""Accrual for the calendar month that contains ``period``.

	``unpaid`` maps a date to its unpaid weight (0 to 1). Days outside employment are ignored even
	if they appear in the map.
	"""
	rules = rules or Rules()
	if rules.unpaid_method not in METHODS:
		raise ValueError(f"Unknown unpaid method {rules.unpaid_method!r}")
	unpaid = unpaid or {}
	service_start = service_start or joining_date

	start, end = month_start(period), month_end(period)
	n = end.day
	res = MonthResult(period_start=start, period_end=end, days_in_period=n)

	anniversary = add_years(service_start, int(rules.threshold_years))
	rate_before = float(rules.days_before) / 12.0
	rate_after = float(rules.days_after) / 12.0
	if start < anniversary <= end:
		res.rate_change_date = anniversary

	# group days into segments with the same (rate, unpaid weight) so the breakdown stays readable
	segments: dict[tuple[float, float], int] = {}
	day = start
	while day <= end:
		employed = day >= joining_date and (relieving_date is None or day <= relieving_date)
		if employed:
			rate = rate_after if day >= anniversary else rate_before
			weight = min(max(float(unpaid.get(day, 0) or 0), 0.0), 1.0)
			res.employed_days += 1
			res.unpaid_days += weight
			res.gross += rate / n
			res.deduction += rate / n * weight
			segments[(rate, weight)] = segments.get((rate, weight), 0) + 1
		day += timedelta(days=1)

	res.service_years = completed_years(service_start, end)
	res.monthly_rate = rate_after if end >= anniversary else rate_before

	if res.employed_days <= 0:
		res.accrued = 0.0
	elif rules.unpaid_method == PROPORTIONAL:
		res.accrued = res.gross - res.deduction
	elif rules.unpaid_method == WHOLE_MONTH:
		# deduct only when every employed day of the month was fully unpaid
		res.deduction = res.gross if res.unpaid_days >= res.employed_days - EPSILON else 0.0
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
	if rules.unpaid_method != PROPORTIONAL and res.unpaid_days:
		line += f" [{rules.unpaid_method}: unpaid {res.unpaid_days:g} d, deduction {res.deduction:g}]"
	return f"{line} = {res.accrued:g}"
