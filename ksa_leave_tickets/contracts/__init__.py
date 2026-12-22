"""The employment contract: one screen that sets an employee's terms.

``plan`` compares the contract with what the employee has now and says what would change (the form's
preview uses it), ``apply`` makes the changes when the contract is submitted and undoes them when it
is cancelled, ``daily`` keeps the statuses, applies what was waiting for its date and sends the
alerts. The records are the usual HRMS ones, so payroll, leave and attendance work as before."""

CONTRACT = "KSA Employment Contract"

NEW, RENEWAL, CHANGE = "New Contract", "Renewal", "Change of Terms"
FIXED, OPEN = "Fixed Term", "Open-Ended"
FAMILY, ALONE, NO_TICKETS = "Employee and Family", "Employee Only", "No Tickets"
DONE, WAITING, UNDONE, LEFT = "Done", "Waiting", "Undone", "Left As Is"
