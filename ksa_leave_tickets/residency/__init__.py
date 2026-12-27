"""Iqama, work permit, medical insurance and passport: when each one ends, and who to renew."""

IQAMA, WORK_PERMIT, MEDICAL, PASSPORT = "Iqama", "Work Permit", "Medical Insurance", "Passport"
RENEWAL = "KSA Document Renewal"

# document: the date on the Employee, its number, the days before the alert (KSA HR Settings), and
# whether only residents need it: medical insurance is for every employee of a private company. The
# passport and the insurance number are ERPNext's own fields.
DOCUMENTS = {
	IQAMA: {"expiry": "ksa_iqama_expiry", "number": "ksa_id_number", "days": "iqama_alert_days", "residents": True},
	WORK_PERMIT: {"expiry": "ksa_work_permit_expiry", "number": None, "days": "work_permit_alert_days", "residents": True},
	MEDICAL: {"expiry": "ksa_medical_expiry", "number": "health_insurance_no", "days": "medical_alert_days", "residents": False},
	PASSPORT: {"expiry": "valid_upto", "number": "passport_number", "days": "passport_alert_days", "residents": True},
}

EXPIRED, SOON, VALID, MISSING = "Expired", "Expires Soon", "Valid", "No Date"
STATES = (EXPIRED, SOON, VALID, MISSING)
