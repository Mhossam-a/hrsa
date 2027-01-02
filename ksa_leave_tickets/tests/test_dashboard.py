"""Ticket Register, workspace cards, report summaries/charts and the settings guide."""

import json
import os
import re
from datetime import date, timedelta
from unittest.mock import patch

import frappe

from ksa_leave_tickets import dashboard, ksa_law
from ksa_leave_tickets.accrual import calc, engine
from ksa_leave_tickets.contracts import last_day_to_refuse
from ksa_leave_tickets.contracts.daily import DECIDE_DAYS, NEXT_YEAR_DAYS
from ksa_leave_tickets.guide import TOPICS, get_guide
from ksa_leave_tickets.guide import topic as guide_topic
from ksa_leave_tickets.guide.demos import (
	DEMOS,
	GOSI_WAGE,
	HAZARDS,
	NET,
	OFFER_NO,
	OLD_MAXIMUM,
	OLD_SICK,
	OWES,
	RESIGNED,
	SICK_DAYS,
	WAGE,
)
from ksa_leave_tickets.insurance import DEFAULT_RATES
from ksa_leave_tickets.insurance.calc import contribution
from ksa_leave_tickets.insurance.setup import rate_rows
from ksa_leave_tickets.ksa_end_of_service import award, final_account
from ksa_leave_tickets.ksa_leave_tickets.dashboard_chart_source.ksa_status_breakdown.ksa_status_breakdown import (
	get as status_breakdown,
)
from ksa_leave_tickets.leaves import LEAVES, SICK, setup, sick
from ksa_leave_tickets.offers import VALID_DAYS
from ksa_leave_tickets.tests.test_reports import report
from ksa_leave_tickets.tests.test_ticket_leave import allocate, open_leave
from ksa_leave_tickets.tests.test_tickets import REQ, act, new_request
from ksa_leave_tickets.tests.utils import (
	ANNUAL,
	COMPANY,
	BaseTestCase,
	configure,
	ensure_basics,
	ensure_leave_type,
	ensure_structure,
	ensure_ticket_policy,
	make_employee,
	make_leave,
	make_ticket_employee,
)
from ksa_leave_tickets.tickets import entitlements

REGISTER = "KSA Ticket Register"
REGISTER_MODULE = "ksa_leave_tickets.ksa_leave_tickets.report.ksa_ticket_register.ksa_ticket_register"
APP_DIR = frappe.get_app_path("ksa_leave_tickets")


def full(name, **filters):
	"""columns, data, message, chart, summary of a report."""
	path = frappe.scrub(name)
	module = frappe.get_module(f"ksa_leave_tickets.ksa_leave_tickets.report.{path}.{path}")
	result = module.execute(frappe._dict(filters))
	return tuple(result) + (None,) * (5 - len(result))


def summary(rows):
	return {s["label"]: s["value"] for s in rows}


class TestTicketRegister(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()
		ensure_structure()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_register_test")
		configure(enabled=0)
		self.policy = ensure_ticket_policy(requires_leave=1, leave_margin_days=2)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="ksa_register_test")

	def employee(self):
		emp = make_ticket_employee("2024-03-10")
		entitlements.generate(as_of="2026-12-20", employees=[emp.name])
		allocate(emp.name)
		return emp

	def rows(self, emp, **filters):
		_c, data = report(REGISTER, employee=emp, **filters)
		return {r.name: r for r in data}

	def approved(self, emp):
		make_leave(emp.name, "2027-01-09", "2027-01-31", leave_type=ANNUAL)
		return act(act(new_request(emp.name, None), "Send for Approval"), "Approve")

	def test_waiting_for_the_leave_then_clean(self):
		emp = self.employee()
		leave = open_leave(emp.name, "2027-01-10", "2027-01-30")
		req = act(new_request(emp.name, None), "Send for Approval")
		row = self.rows(emp.name)[req.name]
		self.assertIn("Waiting for the leave approval", row.attention)
		self.assertEqual(row.travellers, 3)  # employee, spouse, young child

		leave.reload()
		leave.status = "Approved"
		leave.submit()
		act(frappe.get_doc(REQ, req.name), "Approve")
		row = self.rows(emp.name)[req.name]
		self.assertEqual((row.attention, row.leave_status, row.leave_problem), ("", "Approved", 0))

	def test_cancelled_leave_is_flagged(self):
		emp = self.employee()
		req = self.approved(emp)
		frappe.get_doc("Leave Application", req.leave_application).cancel()
		row = self.rows(emp.name)[req.name]
		self.assertIn("no longer valid", row.attention)
		self.assertEqual(row.leave_problem, 1)

	def test_request_from_before_the_rule(self):
		self.policy.db_set("requires_leave", 0)
		emp = self.employee()
		req = act(act(new_request(emp.name, None), "Send for Approval"), "Approve")
		self.assertFalse(self.rows(emp.name)[req.name].attention)
		self.policy.db_set("requires_leave", 1)
		row = self.rows(emp.name)[req.name]
		self.assertEqual((row.attention, row.leave_status), ("No annual leave linked", "Missing"))

	def test_booking_overdue_and_cost_above_fare(self):
		emp = self.employee()
		req = self.approved(emp)
		with patch(f"{REGISTER_MODULE}.today", return_value="2027-01-11"):
			row = self.rows(emp.name)[req.name]
		self.assertIn("Departure date passed and no ticket number", row.attention)

		frappe.db.set_value(REQ, req.name, {"ticket_number": "PNR123", "actual_cost": req.total_amount + 700})
		with patch(f"{REGISTER_MODULE}.today", return_value="2027-01-11"):
			row = self.rows(emp.name)[req.name]
		self.assertNotIn("Departure date passed", row.attention)
		self.assertIn("above the fare", row.attention)
		self.assertEqual(row.over_fare, 700)

	def test_only_attention_summary_and_card(self):
		emp = self.employee()
		clean = self.approved(emp)
		other = self.employee()
		pending = act(new_request(other.name, None, leave_application=open_leave(other.name, "2027-01-10", "2027-01-30").name), "Send for Approval")

		_c, data, _m, chart, cards = full(REGISTER, company=COMPANY, from_date="2026-12-01", to_date="2026-12-31")
		mine = [r for r in data if r.employee in (emp.name, other.name)]
		self.assertEqual({r.name for r in mine}, {clean.name, pending.name})
		values = summary(cards)
		self.assertGreaterEqual(values["Requests"], 2)
		self.assertGreaterEqual(values["Pending Approval"], 1)
		self.assertGreaterEqual(values["Approved Fares"], clean.total_amount)
		self.assertTrue(chart["data"]["labels"])

		flagged = {r.name for r in report(REGISTER, only_attention=1)[1]}
		self.assertIn(pending.name, flagged)
		self.assertNotIn(clean.name, flagged)

		card = dashboard.tickets_needing_attention()
		self.assertEqual(card["value"], len(flagged))
		self.assertEqual(card["route"], ["query-report", REGISTER])

	def test_rejected_and_cancelled_need_nothing(self):
		emp = self.employee()
		leave = open_leave(emp.name, "2027-01-10", "2027-01-30")
		req = act(act(new_request(emp.name, None, leave_application=leave.name), "Send for Approval"), "Reject")
		row = self.rows(emp.name, status="Rejected")[req.name]
		self.assertEqual((row.status, row.attention), ("Rejected", ""))

		approved = self.approved(self.employee())
		frappe.get_doc(REQ, approved.name).cancel()
		self.assertNotIn(approved.name, self.rows(approved.employee))  # cancelled only when asked for
		self.assertEqual(self.rows(approved.employee, status="Cancelled")[approved.name].attention, "")


class TestReportSummaries(BaseTestCase):
	"""Every report gives summary numbers and a chart, and the numbers agree with the rows."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_summary_test")
		configure()
		self.emp = make_employee("2015-01-01")
		make_leave(self.emp.name, "2026-02-01", "2026-02-14")
		engine.run_accrual(as_of="2026-04-05", employees=[self.emp.name], commit=False)

	def tearDown(self):
		frappe.db.rollback(save_point="ksa_summary_test")
		frappe.clear_document_cache(engine.SETTINGS, engine.SETTINGS)

	def test_accrual_statement(self):
		_c, data, _m, chart, cards = full(
			"KSA Leave Accrual Statement", employee=self.emp.name, from_month="2026-01-01", to_month="2026-03-31"
		)
		values = summary(cards)
		self.assertEqual(values["Employees"], 1)
		self.assertAlmostEqual(values["Posted (Days)"], sum(r["posted"] for r in data))
		self.assertAlmostEqual(values["Posted (Days)"], 2.5 + 1.25 + 2.5)
		self.assertEqual(values["Unpaid Days"], 14)
		self.assertEqual(chart["data"]["labels"], ["2026-01", "2026-02", "2026-03"])

	def test_reconciliation(self):
		_c, _d, _m, chart, cards = full("KSA Leave Balance Reconciliation", employee=self.emp.name, as_on="2026-04-05")
		values = summary(cards)
		self.assertEqual((values["Allocations"], values["Need Checking"]), (1, 0))
		self.assertEqual(chart["type"], "donut")

	def test_unpaid_impact(self):
		_c, _d, _m, chart, cards = full(
			"KSA Unpaid Leave Impact", employee=self.emp.name, from_month="2026-01-01", to_month="2026-03-31"
		)
		values = summary(cards)
		self.assertEqual(values["Unpaid Days"], 14)
		self.assertAlmostEqual(values["Days Not Accrued"], 1.25)
		self.assertEqual(chart["data"]["labels"], ["2026-02"])

	def test_liability_and_its_card(self):
		_c, data, _m, chart, cards = full("KSA Leave Liability", company=COMPANY, as_on="2026-04-05", leave_type=ANNUAL)
		values = summary(cards)
		self.assertAlmostEqual(values["Leave Balance (Days)"], sum(r["balance"] for r in data))
		self.assertTrue(chart)

		frappe.cache.delete_keys("ksa_leave_liability:")
		with patch.object(dashboard, "_company", return_value=COMPANY):
			card = dashboard.leave_liability()
		self.assertEqual(card["fieldtype"], "Currency")
		self.assertEqual(card["route_options"], {"company": COMPANY})

	def test_milestones(self):
		make_employee("2021-05-10")
		_c, data, _m, _chart, cards = full(
			"KSA Service Milestones", company=COMPANY, as_on="2026-04-05", months_ahead=2, months_back=0
		)
		self.assertEqual(summary(cards)["Coming Up"], len(data))


class TestDashboardAndGuide(BaseTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_dashboard_test")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="ksa_dashboard_test")

	def test_workspace_points_at_real_records(self):
		ws = json.load(open(os.path.join(APP_DIR, "ksa_leave_tickets", "workspace", "ksa_leave_tickets", "ksa_leave_tickets.json")))
		blocks = json.loads(ws["content"])
		for b in blocks:
			if b["type"] == "number_card":
				self.assertTrue(frappe.db.exists("Number Card", b["data"]["number_card_name"]), b)
			elif b["type"] == "chart":
				self.assertTrue(frappe.db.exists("Dashboard Chart", b["data"]["chart_name"]), b)
			elif b["type"] == "shortcut":
				self.assertIn(b["data"]["shortcut_name"], [s["label"] for s in ws["shortcuts"]])
		for s in ws["shortcuts"]:
			if s["type"] == "URL":
				self.assertEqual((s["label"], s["url"]), ("Mobile App", "/ess"))
				continue
			doctype = {"DocType": "DocType", "Report": "Report", "Page": "Page", "Dashboard": "Dashboard"}[s["type"]]
			self.assertTrue(frappe.db.exists(doctype, s["link_to"]), s)
		for link in ws["links"]:
			if link["type"] == "Link":
				self.assertTrue(frappe.db.exists(link["link_type"], link["link_to"]), link)

	def test_cards_and_charts_compute(self):
		from frappe.desk.doctype.dashboard_chart.dashboard_chart import get as get_chart
		from frappe.desk.doctype.number_card.number_card import get_result

		dash = frappe.get_doc("Dashboard", "KSA Leave & Tickets")
		for row in dash.cards:
			card = frappe.get_doc("Number Card", row.card)
			if card.type == "Custom":
				self.assertIn("value", frappe.get_attr(card.method)())
			else:
				get_result(card.as_dict(), card.filters_json)
		for row in dash.charts:
			chart = frappe.get_doc("Dashboard Chart", row.chart)
			if chart.chart_type == "Custom":
				self.assertIn("labels", status_breakdown(chart_name=chart.name, filters="{}"))
			elif chart.chart_type != "Report":
				self.assertIn("labels", get_chart(chart_name=chart.name, refresh=1))

	def test_status_chart_counts_and_translates(self):
		ensure_basics()
		ensure_ticket_policy()
		emp = make_ticket_employee("2024-03-10")
		entitlements.generate(as_of="2026-12-20", employees=[emp.name])
		out = status_breakdown(chart_name="Ticket Entitlements by Status", filters=json.dumps({"company": COMPANY}))
		counts = dict(zip(out["labels"], out["datasets"][0]["values"]))
		self.assertGreaterEqual(counts.get("Available", 0), 1)
		self.assertGreaterEqual(counts.get("Expired", 0), 1)
		source = "ksa_leave_tickets.ksa_leave_tickets.dashboard_chart_source.ksa_status_breakdown.ksa_status_breakdown"
		with patch(f"{source}._", side_effect=lambda text, *a, **k: f"<{text}>"):
			out = status_breakdown(chart_name="Ticket Entitlements by Status", filters="{}")
		self.assertTrue(all(label.startswith("<") for label in out["labels"]))

	def test_guide_in_both_languages(self):
		forms = os.path.join(APP_DIR, "ksa_leave_tickets", "doctype")
		wanted = set()
		for name in ("ksa_hr_settings", "ksa_ticket_policy", "ksa_leave_settlement", "ksa_employment_contract"):
			with open(os.path.join(forms, name, f"{name}.js")) as f:
				wanted |= set(re.findall(r'(?:"ksa-settings-guide", |guide: )"([a-z-]+)"', f.read()))
		with open(os.path.join(APP_DIR, "public", "js", "job_offer.js")) as f:
			wanted |= set(re.findall(r'guide: "([a-z-]+)"', f.read()))
		self.assertEqual(wanted, {"leave-settings", "ticket-policy", "end-of-service", "contract", "print-contract", "job-offer"})
		sections = None
		for lang in ("ar", "en"):
			out = get_guide(lang)
			self.assertEqual(out["lang"], lang)
			self.assertEqual([topic["name"] for topic in out["topics"]], list(TOPICS))
			html = "".join(topic["html"] for topic in out["topics"])
			ids = re.findall(r'<a id="([a-z-]+)"', html)
			links = set(re.findall(r'href="#([a-z-]+)"', html))
			self.assertEqual(len(ids), len(set(ids)))
			self.assertTrue(wanted <= set(ids))
			self.assertTrue(links <= set(ids), links - set(ids))
			self.assertNotIn(".md", html)
			shape = [(topic["name"], topic["html"].count("<h2"), topic["html"].count("<tr")) for topic in out["topics"]]
			for topic in out["topics"]:
				self.assertTrue(topic["title"])
				self.assertIn("<h2", topic["html"])
			if sections is not None:
				self.assertEqual((ids, shape), sections)  # both languages say the same
			sections = (ids, shape)

	def test_guide_names_the_fields_as_the_screen_does(self):
		with patch.object(frappe.local, "lang", "ar"):
			html = guide_topic("contract", "ar")["html"]
			self.assertIn(f'<strong title="HR Manager">{frappe._("HR Manager", "ar")}</strong>', html)
			self.assertIn('<strong title="Renew now:">جدّد الآن:</strong>', guide_topic("tickets", "ar")["html"])
		with patch.object(frappe.local, "lang", "en"):
			self.assertIn("<strong>HR Manager</strong>", guide_topic("contract", "ar")["html"])

	def test_guide_animations_are_complete(self):
		"""What a step touches is on the screen it happens on, in both languages."""
		self.assertEqual(list(DEMOS), list(TOPICS))  # a new topic comes with its animation
		shapes = []
		for lang in ("ar", "en"):
			shape = []
			for topic in get_guide(lang)["topics"]:
				for demo in topic["demos"]:
					ids = {name: self.blocks_of(screen) for name, screen in demo["screens"].items()}
					used, now = set(), None
					for step in demo["steps"]:
						now = step.get("screen", now)
						used.add(now)
						touched = [step["at"]] if "at" in step else []
						for key in ("put", "show", "hide", "gone", "mark"):
							touched += list(step.get(key, []))
						self.assertTrue(set(touched) <= set(ids[now]), (demo["title"], now, touched))
						for block, value in step.get("put", {}).items():
							self.assertEqual(isinstance(value, int), ids[now][block] == "tick", block)
						for said in [step["say"], *([step["why"]] if "why" in step else [])]:
							self.assertNotIn("**", said)
							if re.search("[A-Za-z\u0621-\u064a]", re.sub("<strong>.*?</strong>", "", said)):
								self.assertEqual(bool(re.search("[\u0621-\u064a]", said)), lang == "ar", said)
					# it asks a question, explains nearly every step, and ends with what to remember
					self.assertEqual(sum("why" not in step for step in demo["steps"][1:-1]) <= 1, True, demo["title"])
					self.assertEqual((demo["steps"][0]["screen"], demo["steps"][-1]["screen"]), ("first", "last"))
					self.assertEqual(used, set(ids))  # no screen that nobody sees
					shape.append((topic["name"], len(demo["steps"]), ids))
			shapes.append(shape)
		self.assertEqual(shapes[0], shapes[1])

	def blocks_of(self, screen):
		found = [(button["id"], "button") for button in screen.get("buttons", [])]
		for block in screen["blocks"]:
			if "id" in block:
				found.append((block["id"], block["kind"]))
			for part in [*block.get("rows", []), *block.get("items", []), *block.get("points", [])]:
				found.append((part["id"], "part"))
				found += [(cell["id"], "cell") for cell in part.get("cells", []) if isinstance(cell, dict)]
		self.assertEqual(len(found), len(dict(found)), screen["title"])
		return dict(found)

	def test_guide_animations_show_the_figures_of_the_app(self):
		"""When a rule or a rate changes, the animation that explains it has to change too."""
		text = {name: json.dumps(value, ensure_ascii=False) for name, value in DEMOS.items()}

		# leave: what is on 20 February with 21 days a year, joined on a 15th, zero on 1 January
		joined, start, today = date(2024, 3, 15), date(2027, 1, 1), date(2027, 2, 20)
		for timing, shown in ((calc.END_OF_MONTH, "1.75"), (calc.START_OF_MONTH, "3.5"), (calc.JOINING_DAY, "2.54"), (calc.EVERY_DAY, "2.938")):
			through = calc.granted_through(today, timing, joined)
			total = sum(calc.accrue_period(p, joined, through=through).accrued for p in calc.uncovered(start, through, [], timing, joined))
			self.assertAlmostEqual(total, float(shown), places=2, msg=timing)
			self.assertIn(f'"{shown}"', text["leave"])

		# 10 unpaid days in April, in the five ways
		april = date(2027, 4, 1)
		ten = {date(2027, 4, day): 1 for day in range(6, 16)}
		for method, shown in ((calc.ARTICLE_116, "1.75"), (calc.PROPORTIONAL, "1.167"), (calc.THRESHOLD, "1.458"), (calc.STOP_ABOVE, "0"), (calc.WHOLE_MONTH, "1.75")):
			unpaid = calc.split_article_116(ten, 20)[0] if method == calc.ARTICLE_116 else ten
			rules = calc.Rules(unpaid_method=method, unpaid_threshold_days=5)
			self.assertEqual(calc.accrue_month(april, joined, unpaid=unpaid, rules=rules).accrued, float(shown), method)
			self.assertRegex(text["leave"], rf'"label": "{method}", "size": \d+, "text": "{shown}"')

		# Help: 35 unpaid days from 6 April, with Article 116
		leave = {date(2027, 4, 6) + timedelta(days=n): 1 for n in range(35)}
		unpaid = calc.split_article_116(leave, 20)[0]
		month = calc.accrue_month(april, joined, unpaid=unpaid, rules=calc.Rules(unpaid_method=calc.ARTICLE_116))
		self.assertEqual((month.accrued, month.unpaid_days), (1.458, 5))
		self.assertIn('["Calculated", "1.458"], "hidden": true}, {"id": "w2", "cells": ["Unpaid days", "5"]', text["help"])

		# GOSI: only the company pays for occupational hazards
		rates = {row[0]: row[2:4] for row in reversed(DEFAULT_RATES)}
		self.assertEqual(rates["Saudi"][1] - rates["Saudi"][0], HAZARDS)
		self.assertEqual(rates["Non-Saudi"], (0, HAZARDS))
		for group, shares in (("Saudi", (975, 1175)), ("Non-Saudi", (0, 200))):
			paid = contribution(frappe._dict(ksa_nationality_group=group), 10000, april, frappe._dict(gosi_rates=[frappe._dict(row) for row in rate_rows()], gosi_partial_months=""))
			self.assertEqual((paid.employee_share, paid.employer_share), shares)
			self.assertTrue(all(f"{share:,}" in text["insurance"] for share in shares))

		self.assertIn("base * 1.25 * 0.02", text["insurance"])  # test_insurance pays a slip with it

		# 40 sick days from 2 May; test_leaves_pay pays the slips of both months
		days = sick.follow([(date(2027, 5, 2) + timedelta(days=n), 1) for n in range(SICK_DAYS)], list(ksa_law.SICK_PAY))
		off = sum(1 - x.share for x in days if x.day.month == 6)
		self.assertEqual((sick.by_share(days), off, WAGE * (30 - off) / 30), ([(30, 100), (10, 75)], 2.5, 8250))
		self.assertIn('"2.5", "27.5", "8,250"', text["sick"])
		for lang in ("ar", "en"):  # what the request says is the sentence of the app
			with patch.object(frappe.local, "lang", lang):
				said = frappe._("Pay of these days: {0}. Sick days since {1}, these included: {2}.")
				self.assertIn(said.format(sick.pay_text(sick.by_share(days)), "02-05-2027", SICK_DAYS), text["sick"])
		self.assertIn((date(2027, 12, 31) - timedelta(days=NEXT_YEAR_DAYS)).strftime("%d-%m-%Y"), text["sick"])

		# an old sick leave type with a maximum: what the dialog says about it before Add
		for lang, name in zip(("ar", "en"), OLD_SICK, strict=True):
			ensure_leave_type(name, max_leaves_allowed=OLD_MAXIMUM)
			with patch.object(frappe.local, "lang", lang):
				said = setup.changes([{"add": 1, "kind": SICK, "days": LEAVES[SICK].days, "leave_type": name}])
				notes = [block["text"] for block in guide_topic("sick", lang)["demos"][0]["screens"]["dialog"]["blocks"] if block["kind"] == "note"]
			self.assertEqual(notes, said)

		# a contract that renews by itself: when HR is told, and until when it can refuse
		self.assertEqual(last_day_to_refuse("2027-12-31", ksa_law.NOTICE_BY_COMPANY), date(2027, 11, 1))
		self.assertEqual(date(2027, 11, 1) - timedelta(days=DECIDE_DAYS), date(2027, 10, 2))
		for day in ("02-10-2027", "01-11-2027", "31-12-2027"):
			self.assertIn(f'"label": "{day}"', text["print"])
		self.assertIn((date(2027, 3, 1) + timedelta(days=VALID_DAYS)).strftime("%d-%m-%Y"), text["print"])
		for lang, name in (("ar", "نورة"), ("en", "Noura")):  # what the box, the contract and the alert say are the sentences of the app
			with patch.object(frappe.local, "lang", lang):
				for sentence in (
					frappe._("Still empty on the paper: {0}").format(4),
					frappe._("Nothing is missing on the printed contract."),
					frappe._("Not as in the accepted offer {0}: {1}.").format(OFFER_NO, frappe._("Salary")),
					frappe._("The contract of {0} renewed by itself on {1}. Press Renew on it to write down the new term.").format(name, "01-01-2028"),
				):
					self.assertIn(sentence, text["print"])

		# the award after 7 years, and after a resignation
		steps = [frappe._dict(condition=c, years=y, share=s) for c, y, s in ksa_law.ARTICLE_85]
		self.assertEqual(round((5 * 5000 + 2 * 10000) * award.share_fraction(award.share_for(7, steps))), 30000)
		self.assertIn("30,000", text["leaving"])

		# and the same award less an advance and a custody, with the last salary or without it
		rows = [frappe._dict(side=final_account.BY_EMPLOYEE, balance=b, settle=0, not_here=None, by_hand=0, usual=1) for b in OWES.values()]
		added, deducted, owed = final_account.totals(final_account.fill(rows, RESIGNED))
		self.assertEqual((added, deducted, owed, RESIGNED - deducted), (0, 5500, 0, NET))
		self.assertIn(f"10,000 + 30,000 − 5,500 = {GOSI_WAGE + NET:,}", text["leaving"])

	def test_guide_animations_name_what_is_on_the_screen(self):
		"""A name in English is one the desk has, so an Arabic desk shows it in Arabic."""
		with open(os.path.join(APP_DIR, "locale", "ar.po"), encoding="utf-8") as f:
			known = set(re.findall(r'^msgid "(.+)"$', f.read(), re.M))
		known |= {"Approve", "Duplicate", "Email", "Name", "Personal Details", "Submit", "Job Offer"}  # of Frappe, ERPNext and HRMS
		known |= {"Update Salary Structures", "Create Employee", "Print", "Cancel"}  # buttons of HRMS and Frappe
		known |= {"Movement", "Company", "Payment Entry", "Create Payment Entry", "Account"}  # words of ERPNext and HRMS
		known |= {name for name, *_rest in ksa_law.LEAVES}  # HRMS has Sick Leave
		for doctype in ("Salary Component", "Leave Application", "Salary Slip", "Job Offer", "Employee", "Company", "Gratuity", "Account"):  # screens of HRMS and ERPNext
			known |= {df.label for df in frappe.get_meta(doctype).fields if df.label}
		known |= set(frappe.get_meta("Salary Component").get_options("type").split())
		known |= set(frappe.get_meta("Job Offer").get_options("status").split("\n"))
		known |= set(frappe.get_meta("Account").get_options("account_type").split("\n"))
		names = set()

		def collect(value, key=None):
			if isinstance(value, tuple):
				names.update(name for text in value for name in re.findall(r"\*\*(.+?)\*\*", text))
			elif isinstance(value, dict):
				for k, v in value.items():
					collect(v, "value" if key == "put" else k)
			elif isinstance(value, list):
				for v in value:
					collect(v, key)
			elif isinstance(value, str) and key in ("title", "label", "value", "text", "head", "cells") and re.search("[A-Za-z]{3}", value):
				names.add(value)

		collect(DEMOS)
		self.assertEqual(names - known, {"HR Alerts", "1xxxxxxxxx", "2xxxxxxxxx"})  # an email account and two numbers

	def test_guide_is_for_hr(self):
		user = "_ksa_guide_employee@example.com"
		if not frappe.db.exists("User", user):
			frappe.get_doc(
				{"doctype": "User", "email": user, "first_name": "Guide", "send_welcome_email": 0, "roles": [{"role": "Employee"}]}
			).insert(ignore_permissions=True)
		frappe.set_user(user)
		frappe.flags.in_test = False  # frappe.only_for lets everything through in tests
		try:
			with self.assertRaises(frappe.PermissionError):
				get_guide("en")
		finally:
			frappe.flags.in_test = True


class TestGenerateNow(BaseTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_basics()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_generate_now_test")
		self.policy = ensure_ticket_policy()

	def tearDown(self):
		frappe.db.rollback(save_point="ksa_generate_now_test")

	def test_queues_the_policy_employees(self):
		with self.assertRaisesRegex(frappe.ValidationError, "No active employee has ticket policy"):
			entitlements.generate_now(self.policy.name)
		emp = make_ticket_employee("2024-03-10")
		with patch.object(frappe, "enqueue") as enqueue:
			self.assertEqual(entitlements.generate_now(self.policy.name), 1)
		kwargs = enqueue.call_args.kwargs
		self.assertEqual(kwargs["employees"], [emp.name])
		self.assertTrue(kwargs["deduplicate"])

		self.policy.db_set("disabled", 1)
		with self.assertRaisesRegex(frappe.ValidationError, "is disabled"):
			entitlements.generate_now(self.policy.name)
