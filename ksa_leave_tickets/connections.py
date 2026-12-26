"""Adds this app's documents to the Connections of HRMS forms, so HR finds them where they work."""

from frappe import _


def _add(data, label, items):
	data = data or {}
	data.setdefault("transactions", []).append({"label": label, "items": items})
	return data


def employee(data):
	return _add(
		data,
		_("KSA HR"),
		[
			"KSA Employment Contract",
			"KSA Document Renewal",
			"KSA Leave Accrual Log",
			"KSA Leave Salary Advance",
			"KSA Ticket Entitlement",
			"KSA Ticket Request",
			"KSA Leave Settlement",
			"KSA Return Ticket Decision",
		],
	)


def leave_application(data):
	data = _add(data, _("KSA HR"), ["KSA Leave Salary Advance", "KSA Ticket Request"])
	data.setdefault("fieldname", "leave_application")
	return data
