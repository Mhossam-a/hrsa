"""One click for the leaves of the Labor Law: the leave types, and a Leave Policy for men and one for
women that new contracts suggest. All of them are ordinary HRMS documents HR can change."""

from math import ceil

import frappe
from frappe import _
from frappe.custom.doctype.property_setter.property_setter import make_property_setter
from frappe.utils import cint, flt

from ksa_leave_tickets import ksa_law
from ksa_leave_tickets.language import speaking, translated
from ksa_leave_tickets.leaves import (
	CLOSE_FAMILY,
	EXAM,
	HAJJ,
	IDDAH,
	IN_POLICY,
	KIND,
	LEAVES,
	MARRIAGE,
	MATERNITY,
	PATERNITY,
	SETTINGS,
	SIBLING,
	SICK,
	SICK_NEWBORN,
	types_of,
)
from ksa_leave_tickets.leaves.policy import annual_leave_in, rows_of, title
from ksa_leave_tickets.leaves.sick import number, pay_text

POLICY_FIELDS = {ksa_law.MEN: "leave_policy_men", ksa_law.WOMEN: "leave_policy_women"}
# calendar days as in the law; a second marriage or death in the year, or a leave that crosses into the
# next year, is not refused for the balance
USUAL = {"include_holiday": 1, "allow_negative": 1, "allow_over_allocation": 1}
OWN = {EXAM: {"include_holiday": 0}, HAJJ: {"allow_negative": 0}}
# of HRMS: it refuses a policy or a balance above the first, and a request above the second. 0 is no limit
LIMITS = ("max_leaves_allowed", "max_continuous_days_allowed")


def after_migrate():
	if not frappe.db.count("KSA Sick Pay Step", {"parent": SETTINGS}):
		doc = frappe.get_doc(SETTINGS)
		for values in sick_steps():
			doc.append("sick_pay_steps", values).db_insert()
		frappe.clear_document_cache(SETTINGS, SETTINGS)
	if not frappe.get_meta("Leave Policy").show_title_field_in_link:
		# "Labor Law Leaves (Men)" and not HR-LPOL-2026-00001; HRMS 16 has it already
		make_property_setter("Leave Policy", None, "show_title_field_in_link", 1, "Check", for_doctype=True)


def before_uninstall():
	name = frappe.db.get_value(
		"Property Setter", {"doc_type": "Leave Policy", "property": "show_title_field_in_link", "doctype_or_field": "DocType"}
	)
	if name:
		frappe.delete_doc("Property Setter", name, ignore_permissions=True, force=True)


def sick_steps() -> list:
	return [{"days": days, "pay_percent": percent} for days, percent in ksa_law.SICK_PAY]


def validate(settings):
	"""KSA HR Settings"""
	for row in settings.get("sick_pay_steps") or []:
		if flt(row.days) <= 0:
			frappe.throw(_("Sick Leave Pay, row {0}: enter the number of days").format(row.idx))
		if not 0 <= flt(row.pay_percent) <= 100:
			frappe.throw(_("Sick Leave Pay, row {0}: the share of the wage must be between 0 and 100").format(row.idx))
	for field in POLICY_FIELDS.values():
		policy = settings.get(field)
		if not policy:
			continue
		if frappe.db.get_value("Leave Policy", policy, "docstatus") != 1:
			frappe.throw(not_submitted(policy))
		if settings.annual_leave_type and any(r.leave_type == settings.annual_leave_type for r in rows_of(policy)):
			frappe.throw(annual_leave_twice(policy, settings.annual_leave_type))


def annual_leave_twice(policy, leave_type) -> str:
	return _("Leave Policy {0} also gives {1}, and this app adds its days every month. Choose a policy without it.").format(
		bold(title(policy)), bold(_(leave_type))
	)


def problem_with_policy(policy, excluded=False) -> str | None:
	"""Why a contract can't give this policy. ``excluded``: the employee has no monthly accrual."""
	if frappe.db.get_value("Leave Policy", policy, "docstatus") != 1:
		return not_submitted(policy)
	annual = None if excluded else annual_leave_in(policy)
	return annual_leave_twice(policy, annual) if annual else None


def not_submitted(policy) -> str:
	return _("Leave Policy {0} is not submitted.").format(bold(title(policy)))


def bold(text) -> str:
	return frappe.bold(frappe.utils.escape_html(str(text)))


# ------------------------------------------------------------------------ the settings screen


def law_text(kind) -> str:
	days = LEAVES[kind].days
	return {
		SICK: lambda: _("{0} days in one year: {1}").format(days, pay_text(ksa_law.SICK_PAY)),
		MARRIAGE: lambda: _("{0} days each time").format(days),
		CLOSE_FAMILY: lambda: _(
			"{0} days each time, for the death of the spouse, an ascendant (parents, grandparents) or a descendant (children, grandchildren)"
		).format(days),
		SIBLING: lambda: _("{0} days each time").format(days),
		PATERNITY: lambda: _("{0} days, within 7 days of the birth").format(days),
		MATERNITY: lambda: _("12 weeks ({0} days)").format(days),
		SICK_NEWBORN: lambda: _("One more month after the maternity leave"),
		IDDAH: lambda: _("4 months and 10 days"),
		HAJJ: lambda: _("10 to {0} days, once, after two years of service").format(days),
		EXAM: lambda: _("The days of the exams, when the company agreed to the study"),
	}[kind]()


def state_of(given, kind):
	if given is None:
		return None
	law = LEAVES[kind].days
	return ksa_law.LAW if given == law else (ksa_law.BETTER if given > law else ksa_law.LESS)


@frappe.whitelist()
def overview() -> dict:
	"""Each leave of the law: what the law gives, its leave type here, and its days in the two policies."""
	frappe.has_permission(SETTINGS, "read", throw=True)
	settings = frappe.get_cached_doc(SETTINGS)
	given = {}
	for who, field in POLICY_FIELDS.items():
		policy = settings.get(field)
		given[who] = {r.kind: flt(r.annual_allocation) for r in rows_of(policy) if r.kind} if policy else {}
	rows = []
	for kind, law in LEAVES.items():
		days = {who: given[who].get(kind) for who in POLICY_FIELDS}
		states = [state_of(d, kind) for d in days.values() if d is not None]
		rows.append(
			{
				"kind": kind,
				"label": _(kind),
				"article": law.article,
				"law": law_text(kind),
				"types": types_of(kind),
				"men": days[ksa_law.MEN],
				"women": days[ksa_law.WOMEN],
				"on_request": kind not in IN_POLICY,
				"less": ksa_law.LESS in states,
			}
		)
	return {
		"rows": rows,
		"missing": sum(1 for r in rows if not r["types"]),
		"policies": {who: title(settings.get(field)) for who, field in POLICY_FIELDS.items()},
		"can_add": bool(
			frappe.has_permission("Leave Type", "create") and frappe.has_permission("Leave Policy", "submit")
			and frappe.has_permission(SETTINGS, "write")
		),
	}


def site_language() -> str:
	return frappe.db.get_single_value("System Settings", "language") or "en"


def same_name(kind) -> str | None:
	"""A leave type of this site that already has the name of ``kind``, in English or in Arabic."""
	for name in dict.fromkeys((kind, translated(kind, "ar"), translated(kind, site_language()))):
		if frappe.db.exists("Leave Type", name) and not frappe.db.get_value("Leave Type", name, KIND):
			return name
	return None


@frappe.whitelist()
def proposal() -> list:
	"""The rows of the dialog: every leave of the law, with a leave type that is already here."""
	frappe.has_permission("Leave Type", "create", throw=True)
	return [
		{
			"add": 1,
			"kind": kind,
			"leave": _(kind),
			"days": law.days or None,
			"leave_type": (types_of(kind) or [same_name(kind)])[0],
		}
		for kind, law in LEAVES.items()
	]


def ticked(rows) -> list:
	rows = [frappe._dict(row) for row in frappe.parse_json(rows)]
	return [row for row in rows if cint(row.add) and row.kind in LEAVES]


def room_for(leave_type, days) -> dict:
	"""What has to change on a leave type that is here before it can give ``days``: a limit below them is
	raised to them, and never lowered. An optional leave asks for a list of optional holidays."""
	values = {field: ceil(days) for field in LIMITS if 0 < flt(leave_type.get(field)) < days}
	if cint(leave_type.get("is_optional_leave")):
		values["is_optional_leave"] = 0
	return values


@frappe.whitelist()
def changes(rows: str | list) -> list:
	"""What the dialog says before Add: every limit that ``create`` will change on a leave type that is here."""
	frappe.has_permission("Leave Type", "create", throw=True)
	meta = frappe.get_meta("Leave Type")
	out = []
	for row in ticked(rows):
		if not row.leave_type or not frappe.db.exists("Leave Type", row.leave_type):
			continue
		doc = frappe.get_cached_doc("Leave Type", row.leave_type)
		for field, value in room_for(doc, flt(row.days)).items():
			name, label = _(doc.name), _(meta.get_label(field))
			if field in LIMITS:
				out.append(_("{0}: {1} goes up from {2} to {3}").format(name, label, number(doc.get(field)), number(value)))
			else:
				out.append(_("{0}: {1} is unticked").format(name, label))
	return out


@frappe.whitelist(methods=["POST"])
def create(rows: str | list) -> dict:
	"""Makes the ticked leaves: a new leave type, or the one HR chose, and then the two policies."""
	frappe.has_permission("Leave Type", "create", throw=True)
	frappe.has_permission("Leave Policy", "submit", throw=True)
	frappe.has_permission(SETTINGS, "write", throw=True)
	out = {"new": [], "existing": [], "policies": [], "kept": []}
	rows = ticked(rows)
	chosen = [row.leave_type for row in rows if row.leave_type]
	for row in rows:
		if row.kind in IN_POLICY and flt(row.days) <= 0:
			frappe.throw(_("{0}: enter the number of days").format(_(row.kind)))
		if row.leave_type and chosen.count(row.leave_type) > 1:
			frappe.throw(_("{0} is chosen for two leaves. Choose one leave type for each.").format(bold(row.leave_type)))
	ready = {}
	for row in rows:
		name, is_new = leave_type_for(row.kind, flt(row.days), row.leave_type)
		ready[row.kind] = (name, flt(row.days))
		out["new" if is_new else "existing"].append(_(name))
	settings = frappe.get_cached_doc(SETTINGS)
	for who, field in POLICY_FIELDS.items():
		leaves = [(ready[k][0], ready[k][1]) for k in IN_POLICY if k in ready and LEAVES[k].who in ("", who)]
		if settings.get(field):  # a submitted policy can't change, and employees may have it
			out["kept"].append(title(settings.get(field)))
			continue
		if not leaves:
			continue
		policy = make_policy(who, leaves)
		frappe.db.set_single_value(SETTINGS, field, policy.name)
		out["policies"].append(policy.title)
	frappe.clear_document_cache(SETTINGS, SETTINGS)
	return out


def leave_type_for(kind, days, name=None):
	"""(leave type, is it new). An existing one keeps its name, gets the boxes the law needs, and room for ``days``."""
	values = {**USUAL, **OWN.get(kind, {}), KIND: kind}
	if name:
		doc = frappe.get_doc("Leave Type", name)
		room = room_for(doc, days)
		if doc.get(KIND) == kind:  # its other boxes were set before, and HR may have changed them since
			if room:
				doc.update(room)
				doc.save()
			return doc.name, False
		if doc.get(KIND) or doc.is_lwp or doc.is_ppl or doc.is_earned_leave or doc.is_compensatory:
			frappe.throw(
				_("{0} can't be used for {1}: it is another kind of leave. Choose another one, or leave it empty to add a new one.").format(
					bold(name), bold(_(kind))
				)
			)
		if name == frappe.db.get_single_value(SETTINGS, "annual_leave_type"):
			frappe.throw(_("{0} is the annual leave.").format(bold(name)))
		doc.update({**values, **room})
		doc.save()
		return doc.name, False
	new = translated(kind, site_language())
	if frappe.db.exists("Leave Type", new):
		frappe.throw(_("There is already a leave type named {0}. Choose it in its row.").format(bold(new)))
	doc = frappe.new_doc("Leave Type")
	doc.update({"leave_type_name": new, "is_carry_forward": 0, "allow_encashment": 0, **values})
	doc.insert()
	return doc.name, True


def make_policy(who, leaves):
	doc = frappe.new_doc("Leave Policy")
	with speaking(site_language()):
		doc.title = _("Labor Law Leaves (Women)") if who == ksa_law.WOMEN else _("Labor Law Leaves (Men)")
	for leave_type, days in leaves:
		doc.append("leave_policy_details", {"leave_type": leave_type, "annual_allocation": days})
	doc.insert()
	doc.submit()
	return doc
