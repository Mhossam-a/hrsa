"""What the tests of the other leaves share (test_leaves, test_leaves_pay, test_leaves_contract)."""

from contextlib import contextmanager
from unittest.mock import patch

import frappe

from ksa_leave_tickets.contracts import apply, daily, plan
from ksa_leave_tickets.ksa_leave_tickets.doctype.ksa_employment_contract import (
	ksa_employment_contract as screen,
)
from ksa_leave_tickets.leaves import KIND, SICK, policy, rules, setup
from ksa_leave_tickets.tests.utils import (
	BaseTestCase,
	configure,
	ensure_basics,
	ensure_leave_type,
	ensure_structure,
)

SETTINGS = "KSA HR Settings"
SICK_TYPE = "_KSA Sick"


@contextmanager
def on_day(day):
	"""Everything about the contracts and the leaves happens on ``day``."""
	patches = [patch.object(module, "today", return_value=day) for module in (apply, daily, plan, policy, rules, screen)]
	for p in patches:
		p.start()
	try:
		yield
	finally:
		for p in patches:
			p.stop()


def allocate(employee, leave_type, days, start="2026-01-01", end="2026-12-31"):
	doc = frappe.get_doc(
		{
			"doctype": "Leave Allocation", "employee": employee, "leave_type": leave_type, "from_date": start, "to_date": end,
			"new_leaves_allocated": days,
		}
	).insert()
	doc.submit()
	return doc


class LeavesCase(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		ensure_basics()
		ensure_structure()

	def setUp(self):
		frappe.set_user("Administrator")
		self.no_commit = patch.object(frappe.db, "commit", lambda *a, **k: None)
		self.no_commit.start()
		frappe.db.savepoint("ksa_leaves_test")
		for name in frappe.get_all("Leave Type", {KIND: ("is", "set")}, pluck="name"):
			frappe.db.set_value("Leave Type", name, KIND, None)  # as on a site before the one click
		ensure_leave_type(SICK_TYPE, allow_negative=1, allow_over_allocation=1, **{KIND: SICK})
		frappe.db.set_single_value("Payroll Settings", {"payroll_based_on": "Leave", "include_holidays_in_total_working_days": 1})
		self.settings(leave_policy_men=None, leave_policy_women=None, sick_pay_steps=setup.sick_steps())

	def tearDown(self):
		frappe.set_user("Administrator")
		types = frappe.get_all("Leave Type", pluck="name")
		frappe.db.rollback(save_point="ksa_leaves_test")
		self.no_commit.stop()
		for name in types:
			frappe.clear_document_cache("Leave Type", name)
		frappe.clear_document_cache(SETTINGS, SETTINGS)
		frappe.clear_document_cache("Payroll Settings", "Payroll Settings")
		frappe.local.message_log = []

	def settings(self, **values):
		return configure(**values)

	def said(self):
		text = str(frappe.local.message_log)
		frappe.local.message_log = []
		return text


class OneClickCase(LeavesCase):
	def one_click(self, **own):
		"""Fills the site with the law's leaves. ``own``: {kind: values of its row}."""
		rows = setup.proposal()
		for row in rows:
			row.update(own.get(row["kind"], {}))
		out = setup.create(rows)
		for name in ("leave_policy_men", "leave_policy_women"):
			setattr(self, name, frappe.db.get_single_value(SETTINGS, name))
		return out

	def days(self, name):
		return {r.kind: r.annual_allocation for r in policy.rows_of(name)}


def policy_type(kind):
	return frappe.db.get_value("Leave Type", {KIND: kind})
