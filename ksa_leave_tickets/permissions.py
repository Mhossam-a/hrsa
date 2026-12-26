"""Row-level access for records that belong to one employee.

HR roles see everything their normal permissions allow. Anybody else (an Employee, a Leave
Approver) sees only their own rows, even if no User Permission on Employee was created."""

import frappe

HR_ROLES = {"System Manager", "HR Manager", "HR User"}


def _is_hr(user):
	return bool(HR_ROLES & set(frappe.get_roles(user)))


def _own_employees(user):
	return frappe.get_all("Employee", filters={"user_id": user}, pluck="name")


def employee_query(doctype, user=None):
	user = user or frappe.session.user
	if user == "Administrator" or _is_hr(user):
		return ""
	names = _own_employees(user)
	if not names:
		return "1=0"
	values = ", ".join(frappe.db.escape(n) for n in names)
	return f"`tab{doctype}`.`employee` in ({values})"


def employee_has_permission(doc, ptype=None, user=None, debug=False):
	user = user or frappe.session.user
	if user == "Administrator" or _is_hr(user):
		return True
	if ptype not in (None, "read", "print", "report", "export", "email", "share"):
		return False
	return doc.get("employee") in _own_employees(user)


def accrual_log_query(user=None, **kwargs):
	return employee_query("KSA Leave Accrual Log", user)


def entitlement_query(user=None, **kwargs):
	return employee_query("KSA Ticket Entitlement", user)


def salary_advance_query(user=None, **kwargs):
	return employee_query("KSA Leave Salary Advance", user)


def return_ticket_query(user=None, **kwargs):
	return employee_query("KSA Return Ticket Decision", user)


def ticket_request_query(user=None, **kwargs):
	return employee_query("KSA Ticket Request", user)


def own_request_permission(doc, ptype=None, user=None, debug=False):
	"""Employees may create and edit their own requests (the workflow limits which states)."""
	user = user or frappe.session.user
	if user == "Administrator" or _is_hr(user):
		return True
	if doc.get("employee") not in _own_employees(user):
		return False
	if ptype in ("submit", "cancel", "amend"):
		return False
	return True
