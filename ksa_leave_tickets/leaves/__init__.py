"""The leaves of the Labor Law other than the annual leave: sick, marriage, bereavement, newborn, Hajj...

They are ordinary HRMS leave types in an ordinary Leave Policy. What the app adds:

* ``setup``: one click makes the types and the policies;
* ``sick`` and ``slip``: the pay of a sick leave (30 days in full, 60 at 75%, 30 without pay);
* ``rules``: what the law says about each request (once for Hajj, days for each event...);
* ``policy``: a contract gives the policy, and it is given again every year.

A Leave Type says which leave of the law it is (the field Labor Law Leave), so its name is free."""

from dataclasses import dataclass

import frappe

from ksa_leave_tickets import ksa_law
from ksa_leave_tickets.language import translated

SETTINGS = "KSA HR Settings"
APPLICATION = "Leave Application"
KIND = "ksa_law_leave"  # the field on the Leave Type


@dataclass(frozen=True)
class Leave:
	days: int  # 0 = as long as it takes
	article: int
	who: str  # "" = everyone


LEAVES = {name: Leave(days, article, who) for name, days, article, who in ksa_law.LEAVES}
(
	SICK, MARRIAGE, CLOSE_FAMILY, SIBLING, PATERNITY, MATERNITY, SICK_NEWBORN, IDDAH, HAJJ, EXAM,
) = LEAVES  # fmt: skip
# anybody may need these in any year, so they are in the policies; the others are given when they happen
IN_POLICY = (SICK, MARRIAGE, CLOSE_FAMILY, SIBLING, PATERNITY, MATERNITY, HAJJ)
# a request has at most the days of one event
EACH_TIME = (MARRIAGE, CLOSE_FAMILY, SIBLING, PATERNITY, MATERNITY, SICK_NEWBORN, HAJJ)


def kind_of(leave_type) -> str | None:
	"""Which leave of the law ``leave_type`` is."""
	return (frappe.get_cached_value("Leave Type", leave_type, KIND) if leave_type else None) or None


def types_of(kind) -> list[str]:
	return frappe.get_all("Leave Type", filters={KIND: kind}, pluck="name", order_by="creation")


def place_of(leave_type) -> int:
	"""Where an employee's list shows a leave type: in the order of the law, sick leave first, and the
	company's own types after them."""
	kind = kind_of(leave_type)
	return list(LEAVES).index(kind) if kind in LEAVES else len(LEAVES)


def gender_of(employee) -> str | None:
	"""Male or Female, also on a site that was set up in Arabic (the genders are records there)."""
	name = (frappe.db.get_value("Employee", employee, "gender") or "").strip()
	for gender in (ksa_law.MEN, ksa_law.WOMEN):
		if name and name in (gender, translated(gender, "ar"), {"Male": "ذكر", "Female": "أنثى"}[gender]):
			return gender
	return None
