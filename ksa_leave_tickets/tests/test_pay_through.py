"""The button that corrects a component with a fixed amount: what it shows before anything changes, which
salary structures it touches, and what the salary slips pay after it."""

from unittest.mock import patch

import frappe
from frappe.utils import add_days, fmt_money, today

from ksa_leave_tickets.contracts import CONTRACT, pay_through
from ksa_leave_tickets.guide import demos
from ksa_leave_tickets.offers import OFFER
from ksa_leave_tickets.tests.test_contract_amounts import HOUSING, MONTH, AmountsCase, rows, slip
from ksa_leave_tickets.tests.test_contracts import SSA, make_contract
from ksa_leave_tickets.tests.utils import COMPANY, make_employee

MONTHLY, RESIDENTS = "_KSA PT Monthly", "_KSA PT Residents"
BASIC = "_KSA PT Basic"
ZERO = (BASIC, "earnings", {"amount": 0})
HOUSE = ("_KSA Housing", "earnings", {"formula": HOUSING})


def money(amount):
	return fmt_money(amount, currency="SAR")


class TestPayThrough(AmountsCase):
	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		frappe.db.savepoint("ksa_pay_through")
		self.structure(MONTHLY, ZERO, HOUSE)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="ksa_pay_through")
		frappe.clear_cache(doctype="Salary Component")
		for name in frappe.get_all("Salary Structure", pluck="name") + [MONTHLY, RESIDENTS]:
			frappe.clear_document_cache("Salary Structure", name)
		frappe.local.message_log = []
		super().tearDown()

	def paid(self, structure, base, housing=0, from_date=None):
		emp = make_employee("2024-01-01").name
		frappe.get_doc(
			{
				"doctype": SSA, "employee": emp, "salary_structure": structure, "company": COMPANY, "currency": "SAR",
				"from_date": from_date or MONTH, "base": base, HOUSING: housing,
			}
		).insert().submit()
		return emp

	def contract(self, employee=None, **values):
		values = {"salary_structure": MONTHLY, "base": demos.BASE, "salary_amounts": rows(**{HOUSING: demos.HOUSING})} | values
		return {
			"doctype": CONTRACT, "employee": employee or make_employee("2024-01-01").name, "company": COMPANY, "contract_type": "Fixed Term",
			"start_date": str(MONTH), "end_date": str(add_days(MONTH, 364)), **values,
		}

	def formulas(self, *structures):
		found = {}
		for r in frappe.get_all("Salary Detail", {"parent": ("in", structures), "salary_component": BASIC}, ["parent", "amount_based_on_formula", "formula"]):
			found[r.parent] = r.formula if r.amount_based_on_formula else None
		return [found[name] for name in structures]

	def name_of(self, employee):
		return frappe.db.get_value("Employee", employee, "employee_name")

	# ------------------------------------------------------------------------------- the review

	def test_everybody_whose_pay_changes_is_shown_first(self):
		self.structure(RESIDENTS, ZERO, HOUSE)
		here, there = self.paid(MONTHLY, 3000, 500), self.paid(RESIDENTS, 7000)
		nothing_typed, left = self.paid(MONTHLY, 0, 800), self.paid(MONTHLY, 6000)
		later = self.paid(RESIDENTS, 2500, from_date=add_days(today(), 40))
		frappe.db.set_value("Employee", left, {"status": "Left", "relieving_date": MONTH})
		doc = self.contract()
		out = pay_through.review(doc, "base", BASIC)

		self.assertEqual((out["now"], out["formula"]), (money(0), "base"))
		self.assertEqual([(s["name"], s.get("ticked")) for s in out["structures"]], [(MONTHLY, None), (RESIDENTS, 1)])
		first = out["people"][0]
		self.assertEqual((first["this"], first["name"], first["typed"]), (1, self.name_of(doc["employee"]), money(demos.BASE)))
		self.assertEqual((first["before"], first["after"]), (money(demos.HOUSING), money(demos.BASE + demos.HOUSING)))
		others = {p["structure"] + p["typed"]: (p["before"], p["after"], p["less"]) for p in out["people"][1:]}
		self.assertEqual(
			others,
			{MONTHLY + money(3000): (money(500), money(3500), 0), RESIDENTS + money(7000): (money(0), money(7000), 0), RESIDENTS + money(2500): (money(0), money(2500), 0)},
		)
		self.assertEqual([p["typed"] for p in out["people"][1:]], [money(7000), money(3000), money(2500)])  # the biggest change first
		self.assertEqual([(p["name"], p["structure"]) for p in out["empty"]], [(self.name_of(nothing_typed), MONTHLY)])
		self.assertEqual(self.formulas(MONTHLY, RESIDENTS), [None, None])  # nothing changed yet
		self.assertEqual(frappe.db.get_value("Salary Component", BASIC, "amount_based_on_formula"), 0)
		self.assertTrue(all((here, there, later)))

	def test_the_figures_of_the_animation(self):
		self.structure(MONTHLY + " 2", ZERO, HOUSE, ("_KSA PT Extra", "earnings", {"formula": "variable"}))
		for _who, basic, more in demos.ALSO_SHORT:
			self.paid(MONTHLY + " 2", basic, more)
		doc = self.contract(salary_structure=MONTHLY + " 2", variable=demos.OTHER)
		people = pay_through.review(doc, "base", BASIC)["people"]
		wanted = [(demos.HOUSING + demos.OTHER, demos.BASE + demos.HOUSING + demos.OTHER), *((more, basic + more) for _who, basic, more in demos.ALSO_SHORT)]
		self.assertEqual(sorted((p["before"], p["after"]) for p in people), sorted((money(was), money(will)) for was, will in wanted))

	def test_a_salary_that_goes_down_is_marked(self):
		"""The basic is fixed at 3,500 for everybody, and somebody has less than that in the assignment."""
		self.structure("_KSA PT Held", (BASIC, "earnings", {"amount": 3500}))
		self.paid("_KSA PT Held", 3000)
		doc = self.contract(salary_structure="_KSA PT Held", base=5000, salary_amounts=[])
		out = pay_through.review(doc, "base", BASIC)
		self.assertEqual((out["now"], [(p["before"], p["after"], p["less"]) for p in out["people"]]), (money(3500), [(money(3500), money(5000), 0), (money(3500), money(3000), 1)]))

	def test_the_structures_that_stay_as_they_are(self):
		self.structure("_KSA PT Fixed", (BASIC, "earnings", {"amount": 3000}))
		self.structure("_KSA PT Share", (BASIC, "earnings", {"formula": f"{HOUSING} * 4"}))
		self.structure("_KSA PT Right", (BASIC, "earnings", {"formula": "base"}))
		self.structure("_KSA PT Other", ZERO, ("_KSA PT Whole", "earnings", {"formula": "base"}))
		self.structure("_KSA PT Package", ZERO, ("_KSA PT Lump", "earnings", {"amount": 6000}))
		self.paid("_KSA PT Package", 6000)  # the lump pays the base: with the formula it would be paid twice
		self.structure(RESIDENTS, ZERO)
		off = self.structure("_KSA PT Off", ZERO)
		off.db_set("is_active", "No")
		out = pay_through.review(self.contract(), "base", BASIC)
		self.assertEqual([s["name"] for s in out["structures"]], [MONTHLY, RESIDENTS])
		kept = {s["name"]: s["why"] for s in out["kept"]}
		self.assertEqual(
			kept,
			{
				"_KSA PT Fixed": f"a fixed amount of {money(3000)}", "_KSA PT Share": f"its formula is {HOUSING} * 4",
				"_KSA PT Other": "another component pays it", "_KSA PT Package": "another component pays it",
			},
		)

	# ----------------------------------------------------------------------------- the correction

	def test_the_click_corrects_the_component_and_the_ticked_structures(self):
		self.structure(RESIDENTS, ZERO)
		self.structure("_KSA PT Third", ZERO)
		self.structure("_KSA PT Fixed", (BASIC, "earnings", {"amount": 3000}))
		here, there = self.paid(MONTHLY, 3000, 500), self.paid(RESIDENTS, 7000)
		self.assertEqual((slip(here).net_pay, slip(there).net_pay), (500, 0))
		frappe.db.delete("Salary Slip", {"employee": ("in", [here, there])})
		doc = self.contract()
		shown = {p["name"] + p["structure"]: p["after"] for p in pay_through.review(doc, "base", BASIC)["people"]}
		frappe.local.message_log = []
		# a structure that is not on the list can't be changed from here
		self.assertEqual(pay_through.correct(doc, "base", BASIC, f'["{RESIDENTS}", "_KSA PT Fixed"]'), [MONTHLY, RESIDENTS])
		self.assertEqual(frappe.local.message_log, [])
		self.assertEqual(self.formulas(MONTHLY, RESIDENTS, "_KSA PT Third", "_KSA PT Fixed"), ["base", "base", None, None])
		self.assertEqual(tuple(frappe.db.get_value("Salary Component", BASIC, ["amount_based_on_formula", "formula"])), (1, "base"))
		for emp, structure, net in ((here, MONTHLY, 3500), (there, RESIDENTS, 7000)):
			self.assertEqual((slip(emp).net_pay, shown[self.name_of(emp) + structure]), (net, money(net)))

		out = self.on_screen(doc["employee"], **{k: doc[k] for k in ("salary_structure", "base", "salary_amounts")})
		self.assertEqual((out["salary"]["not_paid"], out["salary"]["net"]), ([], money(demos.BASE + demos.HOUSING)))
		self.assertRaisesRegex(frappe.ValidationError, "corrected already", pay_through.correct, doc, "base", BASIC, "[]")
		# the new amounts are kept in the history of the structure
		self.assertTrue(frappe.db.exists("Version", {"ref_doctype": "Salary Structure", "docname": MONTHLY}))

	def test_an_older_hrms_and_a_structure_that_is_off(self):
		"""An older HRMS writes the formula, and leaves the line a fixed amount."""
		frappe.db.set_value("Salary Structure", MONTHLY, "is_active", "No")
		doc = self.contract()

		def only_the_formula(component, field, value, structures):
			frappe.db.set_value("Salary Detail", {"parent": structures[0], "salary_component": component.name}, field, value)

		with patch("hrms.payroll.doctype.salary_component.salary_component.SalaryComponent.update_salary_structures", autospec=True, side_effect=only_the_formula):
			self.assertEqual(pay_through.correct(doc, "base", BASIC), [MONTHLY])
		self.assertEqual(self.formulas(MONTHLY), ["base"])

	def test_a_component_that_is_there_twice_is_left_to_hr(self):
		twice = (BASIC, "earnings", {"formula": "base * 0.5", "condition": "variable"}), (BASIC, "earnings", {"amount": 0, "condition": "not variable"})
		self.structure("_KSA PT Twice", *twice)
		out = pay_through.review(self.contract(), "base", BASIC)
		self.assertEqual(out["kept"], [{"name": "_KSA PT Twice", "why": "it is there more than once"}])
		held = [r.formula for r in frappe.get_doc("Salary Structure", "_KSA PT Twice").earnings]
		doc = self.contract(salary_structure="_KSA PT Twice", salary_amounts=[])
		self.assertRaises(frappe.ValidationError, pay_through.correct, doc, "base", BASIC)
		self.assertEqual([r.formula for r in frappe.get_doc("Salary Structure", "_KSA PT Twice").earnings], held)

	def test_a_formula_that_waits_on_the_component_is_the_one_used(self):
		"""HR wrote 60% of the base on the component and never pressed Sync Formula."""
		about = frappe.get_doc("Salary Component", BASIC)
		about.update({"amount_based_on_formula": 1, "formula": "base * 0.6"})
		about.save()
		doc = self.contract()
		out = pay_through.review(doc, "base", BASIC)
		self.assertEqual((out["formula"], out["people"][0]["after"]), ("base * 0.6", money(demos.BASE * 0.6 + demos.HOUSING)))
		pay_through.correct(doc, "base", BASIC)
		self.assertEqual(self.formulas(MONTHLY), ["base * 0.6"])

	def test_another_amount_than_the_basic(self):
		self.structure(RESIDENTS, (BASIC, "earnings", {"formula": "base"}), ("_KSA PT Extra", "earnings", {"amount": 0}))
		doc = self.contract(salary_structure=RESIDENTS, variable=500, salary_amounts=[])
		out = pay_through.review(doc, "variable", "_KSA PT Extra")
		self.assertEqual([(p["typed"], p["before"], p["after"]) for p in out["people"]], [(money(500), money(4000), money(4500))])
		pay_through.correct(doc, "variable", "_KSA PT Extra")
		self.assertEqual(self.on_screen(doc["employee"], salary_structure=RESIDENTS, base=4000, variable=500)["salary"]["net"], money(4500))

	def test_a_submitted_contract_and_a_job_offer_have_it_too(self):
		emp = make_employee("2024-01-01").name
		done = make_contract(emp, salary_structure=MONTHLY, base=demos.BASE, salary_amounts=rows(**{HOUSING: demos.HOUSING}))
		out = pay_through.review(done.as_json(), "base", BASIC)
		self.assertEqual([(p["name"], p["this"], p["after"]) for p in out["people"]], [(self.name_of(emp), 0, money(demos.BASE + demos.HOUSING))])

		offer = {
			"doctype": OFFER, "__islocal": 1, "applicant_name": "Karim Mansour", "offer_date": str(MONTH), "date_of_joining": str(MONTH), "company": COMPANY,
			"ksa_nationality": "Egypt", "salary_structure": MONTHLY, "base": 6000,
		}
		out = pay_through.review(offer, "base", BASIC)
		self.assertEqual([(p["name"], p["this"], p["after"]) for p in out["people"]][:1], [("Karim Mansour", 1, money(6000))])
		pay_through.correct(offer, "base", BASIC)
		self.assertEqual(self.formulas(MONTHLY), ["base"])
		self.assertEqual(slip(emp).net_pay, demos.BASE + demos.HOUSING)

	# ----------------------------------------------------------------------------- who may do it

	def test_only_who_may_change_salary_structures(self):
		for n, (role, allowed) in enumerate((("HR User", 1), ("Employee", 0))):
			user = frappe.get_doc(
				{"doctype": "User", "email": f"ksa-pay-{n}@example.com", "first_name": role, "send_welcome_email": 0, "roles": [{"role": role}]}
			).insert(ignore_permissions=True)
			doc = self.contract()
			frappe.set_user(user.name)
			self.assertEqual(pay_through.is_allowed(), bool(allowed))
			if allowed:
				self.assertTrue(pay_through.review(doc, "base", BASIC)["people"])
			else:
				self.assertRaises(frappe.PermissionError, pay_through.review, doc, "base", BASIC)
				self.assertRaises(frappe.PermissionError, pay_through.correct, doc, "base", BASIC)
			frappe.set_user("Administrator")

	def test_the_people_the_user_may_not_see_are_counted(self):
		seen, _unseen = self.paid(MONTHLY, 3000), self.paid(MONTHLY, 4500)
		user = frappe.get_doc(
			{"doctype": "User", "email": "ksa-pay-some@example.com", "first_name": "HR", "send_welcome_email": 0, "roles": [{"role": "HR User"}]}
		).insert(ignore_permissions=True)
		mine = self.contract()
		for emp in (seen, mine["employee"]):
			frappe.get_doc({"doctype": "User Permission", "user": user.name, "allow": "Employee", "for_value": emp}).insert(ignore_permissions=True)
		frappe.set_user(user.name)
		out = pay_through.review(mine, "base", BASIC)
		self.assertEqual(([p["typed"] for p in out["people"]], out["hidden"]), ([money(demos.BASE), money(3000)], 1))
