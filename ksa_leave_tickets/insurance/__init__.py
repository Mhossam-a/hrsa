"""Social insurance (GOSI): who pays how much, from the rates in KSA HR Settings."""

SAUDI, SAUDI_NEW, GCC, NON_SAUDI = "Saudi", "Saudi (New System)", "GCC Citizen", "Non-Saudi"
GROUPS = (SAUDI, SAUDI_NEW, GCC, NON_SAUDI)

AUTOMATIC = "Add It Automatically"
BY_DAYS = "By Days"
DUE_DAY = 15  # GOSI collects a month by the 15th of the next one
# how the components are named: the basic salary, the housing and the transport
BASIC_WORDS = ("basic", "أساسي", "اساسي")
HOUSING_WORDS = ("housing", "سكن")
TRANSPORT_WORDS = ("transport", "نقل", "مواصلات")

# From GOSI: pension 9% + SANED 0.75% each, and 2% occupational hazards on the employer. In the new
# system (first insured on or after 3 July 2024) the pension part of each side grows by half a point
# every July until 11%. A GCC citizen follows the rates of the home country, so there is no default.
# group, from date, employee %, employer %, lowest wage, highest wage
DEFAULT_RATES = (
	(SAUDI, "2022-01-01", 9.75, 11.75, 1500, 45000),
	(SAUDI_NEW, "2024-07-03", 9.75, 11.75, 1500, 45000),
	(SAUDI_NEW, "2025-07-01", 10.25, 12.25, 1500, 45000),
	(SAUDI_NEW, "2026-07-01", 10.75, 12.75, 1500, 45000),
	(SAUDI_NEW, "2027-07-01", 11.25, 13.25, 1500, 45000),
	(SAUDI_NEW, "2028-07-01", 11.75, 13.75, 1500, 45000),
	(NON_SAUDI, "2022-01-01", 0, 2, 400, 45000),
)
