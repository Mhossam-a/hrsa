"""The job offer: HRMS's own Job Offer, with what an offer in Saudi Arabia needs.

``fields`` adds what the DocType of this HRMS lacks, ``document`` reads the offer in the words of the
contract (so both are worked out in one place) and carries it to the contract, ``wording`` is the paper,
and ``api`` is what the form asks for."""

OFFER = "Job Offer"
ACCEPTED = "Accepted"
VALID_DAYS = 7  # a new offer, until HR writes another date
MODULE = "KSA Leave Tickets"
