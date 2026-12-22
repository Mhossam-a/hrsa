import { flatFields, displayValue, isEmpty } from "./doctype"
import { buildFacts } from "./detail"
import LeaveHero from "@/components/heroes/LeaveHero.vue"
import LeaveEditDates from "@/components/heroes/LeaveEditDates.vue"

/**
 * Hand-designed headers for well-known DocTypes. Every other DocType gets the generic header.
 * ``own`` = fields the header already shows, so the details list below does not repeat them.
 */
const LEAVE_OWN = ["leave_type", "from_date", "to_date", "half_day", "half_day_date", "total_leave_days", "description", "employee_name", "leave_approver_name", "status"]

function leaveFacts(meta, doc, titles) {
	const fields = Object.fromEntries(flatFields(meta).map((f) => [f.fieldname, f]))
	// the admin picked the highlights: respect that, minus what the header draws itself
	if (!meta.summary_auto) return buildFacts(meta, doc, titles).filter((f) => !f.consumes.some((c) => LEAVE_OWN.includes(c)))
	return ["leave_balance", "posting_date"]
		.filter((n) => fields[n] && !isEmpty(doc[n]))
		.map((n) => ({ key: n, consumes: [n], label: fields[n].label, value: displayValue(fields[n], doc[n], { doc }), wide: false }))
}

/** ``edit`` replaces some fields while the document is being edited (``editOwn`` = the fields it covers). */
export const HEROES = {
	"Leave Application": { component: LeaveHero, own: LEAVE_OWN, facts: leaveFacts, edit: LeaveEditDates, editOwn: ["from_date", "to_date"] },
}
