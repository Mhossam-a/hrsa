"""The animations of the settings guide: a small screen that fills in by itself, step by step.

**Whoever changes a screen, a rule or a number changes its animation in the same commit.** The tests
in tests/test_dashboard.py hold them to it: every topic has an animation, every name on them is one
the desk has, and the figures are compared with what the app itself calculates.

A demo is data only; ``public/js/settings_guide/player.js`` plays it. It opens with a question from
work, says with every step what to do and why, and ends with what to remember. Its screens are made
of blocks with an id, and a step says what happens to them:

- ``say``: what to do, ``why``: the reason or the sum behind it
- ``at``: where the pointer clicks, ``screen``: the screen it happens on
- ``put``: {id: value} typed, chosen or ticked, ``show`` / ``hide``: blocks that appear or go
- ``gone``: blocks that went while another screen was open

A text is either (Arabic, English), or one English name that is on the desk: whoever has the desk in
Arabic reads that name as their screen writes it, like the rest of the guide."""

import re

from frappe.utils import add_days, date_diff, escape_html, getdate

from ksa_leave_tickets import ksa_law
from ksa_leave_tickets.contracts import last_day_to_refuse
from ksa_leave_tickets.contracts.daily import DECIDE_DAYS
from ksa_leave_tickets.insurance import DEFAULT_RATES, NON_SAUDI, SAUDI
from ksa_leave_tickets.leaves import CLOSE_FAMILY
from ksa_leave_tickets.offers import VALID_DAYS
from ksa_leave_tickets.residency import VISA_DAYS

# ---------------------------------------------------------------------------------- the blocks


def field(id, label, value="", **more):
	return {"kind": "field", "id": id, "label": label, "value": value, **more}


def tick(id, label, value=0, **more):
	return {"kind": "tick", "id": id, "label": label, "value": value, **more}


def table(id, head, rows, **more):
	"""``rows``: [(row id, cells, hidden)]"""
	return {"kind": "table", "id": id, "head": head, "rows": [{"id": r[0], "cells": r[1], "hidden": len(r) > 2} for r in rows], **more}


def paper(id, title, rows, **more):
	"""A printed page: Arabic on the right and English on the left, on every desk. ``title``: (Arabic,
	English), ``rows``: [(row id, Arabic, English, value, hidden)]. The value is the cell ``<row id>_is``,
	and an empty one is printed as dots."""
	same = lambda text: (text, text)  # noqa: E731
	lines = [{"id": r[0], "cells": [same(r[1]), {"id": f"{r[0]}_is", "value": same(r[3])}, same(r[2])], "hidden": len(r) > 4} for r in rows]
	return {"kind": "paper", "id": id, "title": [same(text) for text in title], "rows": lines, **more}


def bars(id, items, **more):
	"""``items``: [(id, label, percent of the longest, text)], hidden until a step shows them"""
	return {"kind": "bars", "id": id, "items": [dict(zip(("id", "label", "size", "text"), i, strict=True)) for i in items], **more}


def line(id, points, **more):
	"""A line of time. ``points``: [(id, place in percent, title, text)], hidden until shown"""
	return {"kind": "line", "id": id, "points": [dict(zip(("id", "place", "label", "text"), p, strict=True)) for p in points], **more}


def maths(id, *parts, **more):
	"""A sum, part by part. ``parts``: (sign before it, figure, what it is)"""
	return {"kind": "maths", "id": id, "parts": [dict(zip(("sign", "figure", "text"), p, strict=True)) for p in parts], "hidden": True, **more}


def points(id, items, mark="check"):
	"""A list of sentences, each hidden until shown. ``mark``: ``check`` or ``number``"""
	return {"kind": "points", "id": id, "mark": mark, "items": [{"id": f"{id}{i}", "say": say} for i, say in enumerate(items, 1)]}


def note(id, text, color="blue", **more):
	return {"kind": "note", "id": id, "text": text, "color": color, "hidden": True, **more}


def box(id, title, rows, color="orange"):
	"""The message on top of a form. ``rows``: [(row id, sentence, button id, its label)]. It is there from the
	step that shows it, and neither the box nor a row leaves a gap when it goes."""
	lines = [{"id": r[0], "cells": [r[1], *({"id": b, "value": label} for b, label in [r[2:4]] if b)]} for r in rows]
	return {"kind": "box", "id": id, "label": title, "color": color, "rows": lines, "hidden": True}


def flow(id, *rows, **more):
	"""A flow chart, as on the first tab of the settings. ``rows``: (row id, shape, two texts), one under
	the other: ``step`` and ``end`` (title, text), ``ask`` (the question, ""), ``answers`` (yes, no) and
	``missing`` (a sentence, ""). Hidden until shown, but for the ones in ``open``."""
	shown = more.pop("open", ())
	lines = [{"id": r[0], "shape": r[1], "cells": list(r[2:4]), "hidden": r[0] not in shown} for r in rows]
	return {"kind": "flow", "id": id, "rows": lines, **more}


def button(id, label, main=False, **more):
	return {"id": id, "label": label, "main": main, **more}


def inside(id, label, main=False):
	"""A button in the form instead of its head."""
	return {"kind": "button", **button(id, label, main)}


def filled(name, *of):
	"""A name on the screen with others inside it, such as ``Pay It Through {0}``."""
	return {"text": name, "of": list(of)}


def step(ar, en, why=None, **what):
	return {"say": (ar, en), **({"why": why} if why else {}), **what}


def demo(title, ask, plan, screens, steps, remember):
	"""``ask``: the question it answers, ``plan``: what will be seen, ``remember``: what to keep."""
	first = {"title": ("هتشوف إيه", "What you will see"), "blocks": [points("plan", plan, "number")]}
	last = {"title": ("الخلاصة", "To remember"), "blocks": [points("keep", remember)]}
	shown = lambda screen: [item["id"] for item in screen["blocks"][0]["items"]]  # noqa: E731
	return {
		"title": title,
		"screens": {"first": first, **screens, "last": last},
		"steps": [
			{"say": ask, "screen": "first", "show": shown(first)},
			*steps,
			{"say": ("لو هتفتكر الكلام ده بس، يبقى كفاية.", "If you remember only this, it is enough."), "screen": "last", "show": shown(last)},
		],
	}


# ------------------------------------------------------------------------- people and figures

AHMED, KHALED = ("أحمد", "Ahmed"), ("خالد", "Khaled")
NOURA, FAHD = ("نورة", "Noura"), ("فهد", "Fahd")
SARA, OMAR = ("سارة", "Sara"), ("عمر", "Omar")  # the family of Khaled
SAVE, SUBMIT = "Save", "Submit"
PAYABLE = ("رواتب مستحقة", "Salaries Payable")  # the account of the salaries until they are paid
CAIRO = ("القاهرة", "Cairo")

# what an employee and a company pay to GOSI, read from the rates the app fills in
RATES = {row[0]: row[2:4] for row in reversed(DEFAULT_RATES)}
HAZARDS, SANED = 2, 0.75  # occupational hazards (the company alone) and unemployment, in the rates above
GOSI_WAGE = 10000
# the component of the guide that shows what the company pays, on a basic with a housing of 25%
COMPANY_SHARE = ("تأمينات على الشركة", "GOSI paid by the company")
SHOWN_FORMULA = (f"base * 1.25 * {HAZARDS / 100:g}",) * 2  # the same in both languages
# a contract whose basic component is a fixed amount of 0; test_contract_amounts pays a slip with it
BASE, HOUSING, OTHER = 4000, 1000, 500
BASIC = ("الأساسي", "Basic")
ALSO_SHORT = ((("منى", "Mona"), 3000, 750), (("عمر", "Omar"), 5000, 1250))  # the others without their basic: basic, housing
# a candidate from abroad: test_offers prints an offer with this wage
KARIM, EGYPT, ENGINEER = ("كريم", "Karim"), ("مصر", "Egypt"), ("مهندس", "Engineer")
OFFERED, OFFER_DATE, OFFER_NO = (5000, 1250, 500), getdate("2027-03-01"), "HR-OFF-2027-00007"  # basic, housing, transport
# a trip of Khaled with his family, whose Iqamas end on these days; test_travel makes this request
LEAVES, BACK = getdate("2027-01-10"), getdate("2027-02-05")
SARA_ENDS, SARA_RENEWED, OMAR_ENDS = getdate("2027-01-20"), getdate("2028-01-20"), getdate("2027-09-30")
# Ahmed's daughter on the same days: her passport lasts beyond the return, but is too short for the visa
LAYLA, LAYLA_ENDS, LAYLA_RENEWED = ("ليلى", "Layla"), getdate("2027-03-20"), getdate("2032-02-14")
AWAY, LAYLA_LEFT, VISA_FROM = date_diff(BACK, LEAVES), date_diff(LAYLA_ENDS, LEAVES), add_days(LEAVES, VISA_DAYS + 1)
PASSPORT_ALERT = 180  # the first alert before a passport ends, as the settings start
# the tickets of Khaled and his family, who joined on 10-03-2025; test_ticket_ledger opens the ledger with them
FIRST_TICKETS, NEXT_TICKETS, TICKETS_ASKED = getdate("2026-03-10"), getdate("2027-03-10"), getdate("2027-05-20")
FAMILY_TICKETS = 3
LEDGER = [(FIRST_TICKETS, "Due", 3, 3), (NEXT_TICKETS, "Expired", -3, 0), (NEXT_TICKETS, "Due", 3, 3), (TICKETS_ASKED, "Used", -3, 0)]
# a leave of an employee whose contract has no salary; test_salary_advance asks for it
NO_SALARY_FROM = getdate("2027-06-01")
# a contract that renews by itself, with the usual notice
RENEWS_ON, NOTICE = getdate("2027-12-31"), ksa_law.NOTICE_BY_COMPANY
REFUSE_BY = last_day_to_refuse(RENEWS_ON, NOTICE)
# four balances on a day, and Ahmed's on a day ahead; test_leave_balances opens the report with them
BALANCES_ON, AHEAD_ON, WANTED = getdate("2027-05-01"), getdate("2027-08-01"), 10
BALANCES = {"ahmed": (6, 7, 5, 0), "khaled": (22, 10, 0, 0), "noura": (0, 7, 10, 0), "fahd": (2, 7, 4, 3)}  # carried, added, taken, booked
TO_COME = 5.25
# the leaves of the Labor Law, and a sick leave that starts on 2 May; test_leaves_pay pays its slips
LAW_DAYS = {name: str(days) for name, days, _article, _who in ksa_law.LEAVES}
(FULL, _all), (PART, PART_PAY), (UNPAID, _none) = ksa_law.SICK_PAY
WAGE, SICK_DAYS = 9000, 40
# a sick leave type from before, with a maximum of its own; test_dashboard compares what the dialog says about it
OLD_SICK, OLD_MAXIMUM = ("إجازة مرضي", "Sick (old)"), 30


# seven years, a resignation, and what is still on the employee's account; test_dashboard settles it
AWARD, RESIGNED, OWES = 45000, 30000, {"advance": 4000, "custody": 1500}
NET = RESIGNED - sum(OWES.values())


def amount(value):
	return f"{value:,.2f}".removesuffix(".00")


def written(day):
	return day.strftime("%d-%m-%Y")


def percent(value):
	return f"{value:g}%" if value else "—"


def share(group, side):
	"""``side``: 0 the employee, 1 the company"""
	return GOSI_WAGE * RATES[group][side] / 100


def branches(group):
	"""The table of who pays which part of GOSI."""
	mine, company = RATES[group]
	insured = mine > 0
	pension = mine - SANED if insured else 0
	saned = SANED if insured else 0
	return table(
		"branches",
		[("الفرع", "Part"), ("من الموظف", "Employee pays"), ("من الشركة", "Company pays")],
		[
			("pension", [("المعاش", "Pension"), percent(pension), percent(company - HAZARDS - saned)], 1),
			("saned", [("ساند (ضد التعطل)", "SANED (unemployment)"), percent(saned), percent(saned)], 1),
			("hazards", [("الأخطار المهنية (إصابات العمل)", "Occupational hazards (injuries at work)"), "—", {"id": "theirs", "value": percent(HAZARDS)}], 1),
			("total", ["Total", percent(mine) if insured else "0%", percent(company)], 1),
		],
	)


def days_text(days):
	"""With a mark that keeps the minus before the number in Arabic."""
	return f"\u200e{days}" if days < 0 else str(days)


def movements():
	"""The lines of the ticket ledger, each one hidden until a step shows it."""
	signed = lambda n: f"\u200e{n:+d}".replace("-", "−")  # noqa: E731
	return [(f"move{i}", [written(day), kind, signed(tickets), str(left)], 1) for i, (day, kind, tickets, left) in enumerate(LEDGER, 1)]


def left_of(who):
	"""The balance of an employee of ``BALANCES``, and what is left of it to book."""
	carried, added, taken, booked = BALANCES[who]
	return carried + added - taken, carried + added - taken - booked


# ----------------------------------------------------------------------------------- the demos

DEMOS = {
	"start": [
		demo(
			("اقرا مخطط سير العمل في الإعدادات", "Read the flow chart of the settings"),
			ask=(
				"عايز تفهم الراتب والتأمينات ماشيين إزاي عندك، وإيه اللي لسه ناقص، من غير ما تلف على كل التابات؟",
				"You want to see how the salary and GOSI work on your system, and what is still missing, without going through every tab?",
			),
			plan=[
				("تختار المسار اللي عايز تفهمه", "Choose the path you want to understand"),
				("تمشي مع الأسهم", "Follow the arrows"),
				("تكمّل الناقص بضغطة", "Fill in what is missing with one press"),
			],
			screens={
				"chart": {
					"title": "KSA HR Settings",
					"blocks": [
						flow("top", ("contract", "step", "KSA Employment Contract", "Every path starts here."), open=("contract",)),
						table(
							"paths",
							["Annual Leave", "Salary and GOSI", "Travel Tickets", "End of Service"],
							[("states", ["Nothing missing", {"id": "salary_is", "value": ("الناقص: 1", "1 missing")}, "Nothing missing", "Nothing missing"])],
						),
						flow(
							"salary",
							("slip", "step", "Salary Slip", ("الأساسي والسكن والبدلات", "Basic, housing and the allowances")),
							("gap", "missing", "Choose the basic and housing components.", ""),
							("saudi", "ask", "Is the employee Saudi?", ""),
							(
								"answers", "answers",
								(f"يتخصم {percent(RATES[SAUDI][0])} من الأساسي والسكن", f"{percent(RATES[SAUDI][0])} of basic and housing comes off"),
								"Nothing comes off a non-Saudi.",
							),
							("net", "end", "Net Pay", ""),
						),
					],
				},
				"gosi": {
					"title": "KSA HR Settings",
					"buttons": [button("save", SAVE, True)],
					"blocks": [
						field("components", "Components GOSI Is Calculated On"),
						inside("find", "Find Them for Me"),
					],
				},
			},
			steps=[
				step(
					"افتح **KSA HR Settings**. أول تاب فيها هو **Flow Chart**.",
					"Open **KSA HR Settings**. Its first tab is **Flow Chart**.",
					why=(
						"كل حاجة بتبدأ من عقد الموظف، وبتتفرع منه المسارات. وتحت كل مسار مكتوب: مكتمل، ولا ناقصه حاجة.",
						"Everything starts from the contract of the employee, and the paths branch out of it. Under each path you read whether something is missing.",
					),
					screen="chart", mark=["contract", "salary_is"],
				),
				step(
					"دوس على المسار اللي عايز تفهمه، مثلاً **Salary and GOSI**.",
					"Press the path you want to understand, such as **Salary and GOSI**.",
					why=(
						"المربع خطوة، والمعيّن سؤال، والسهم بيقولك اللي بعدها إيه.",
						"A rectangle is a step, a diamond is a question, and the arrow tells you what comes next.",
					),
					at="salary_is", show=["slip", "gap", "saudi", "answers", "net"],
				),
				step(
					"عند السؤال، امشي مع الإجابة اللي تخص الموظف.",
					"At a question, follow the answer of your employee.",
					why=(
						f"السعودي بيتخصم منه {percent(RATES[SAUDI][0])} من الأساسي والسكن، وغير السعودي مابيتخصمش منه حاجة. والنسبة جاية من إعداداتك، مش كلام مكتوب.",
						f"A Saudi pays {percent(RATES[SAUDI][0])} of basic and housing, and a non-Saudi pays nothing. The rate comes from your own settings, it is not a fixed text.",
					),
					mark=["saudi", "answers"],
				),
				step(
					"البرتقالي معناه حاجة ناقصة. دوس عليها.",
					"Orange means that something is missing. Press it.",
					why=(
						"بتفتح لك الخانة نفسها على طول. وأي مربع تاني لو دوست عليه، بيفتح لك إعداده.",
						"It opens the very field. Any other box opens its own setting too.",
					),
					at="gap",
				),
				step(
					"اختار بند الأساسي وبند السكن. زرار **Find Them for Me** بيلاقيهم.",
					"Choose the basic and the housing components. **Find Them for Me** finds them.",
					why=(
						"التأمينات بتتحسب على الاتنين دول. من غيرهم النظام مش عارف يحسب على كام.",
						"GOSI is calculated on these two. Without them the system has nothing to calculate on.",
					),
					screen="gosi", at="find", put={"components": ("أساسي، بدل سكن", "Basic, Housing")},
				),
				step("احفظ.", "Save.", at="save"),
				step(
					"ارجع لتاب **Flow Chart**: البرتقالي راح، والمسار بقى **Nothing missing**.",
					"Go back to the **Flow Chart** tab: the orange is gone, and the path says **Nothing missing**.",
					why=(
						"المخطط بيقرا الإعدادات المحفوظة. أي رقم تغيّره وتحفظه، بيتغير فيه لوحده.",
						"The chart reads the saved settings. Change a number, save it, and the chart changes by itself.",
					),
					screen="chart", gone=["gap"], put={"salary_is": "Nothing missing"},
				),
			],
			remember=[
				("**Flow Chart** بيقولك النظام ماشي إزاي بأرقامك إنت", "**Flow Chart** shows how the system works with your own numbers"),
				("دوس على أي مربع يفتح لك إعداده", "Press any box to open its setting"),
				("البرتقالي = ناقص، ودوسة عليه بتوديك مكانه", "Orange = missing, and a press takes you to its place"),
			],
		),
		demo(
			("شغّل رصيد الإجازات", "Turn the leave balance on"),
			ask=(
				"عايز رصيد إجازات الموظفين يزيد لوحده كل شهر، من غير ما حد يحسبه بإيده. تبدأ منين؟",
				"You want leave balances to grow by themselves every month, with nobody working them out by hand. Where do you start?",
			),
			plan=[
				("تجهّز الإعدادات، كلها في شاشة واحدة", "Fill in the settings, all on one screen"),
				("تجرّب من غير ما أي رصيد يتغير", "Try it without changing any balance"),
				("تراجع الأرقام، وبعدها تشغّل", "Check the numbers, then turn it on"),
			],
			screens={
				"settings": {
					"title": "KSA HR Settings",
					"buttons": [button("run", "Run Now"), button("save", SAVE, True)],
					"blocks": [
						tick("enabled", "Enabled"),
						field("type", "Annual Leave Type"),
						field("month", "Accrue From Month"),
						field("timing", "Add the Days"),
						field("first", "Days per Year in the First Years", "21"),
						field("after", "Days per Year After Them", "30"),
						field("mode", "Mode", "Preview"),
					],
				},
				"statement": {
					"title": "Accrual Statement",
					"blocks": [
						table(
							"days",
							["Employee", "Date of Joining", ("أيام يناير", "Days of January")],
							[("r1", [AHMED, "01-03-2024", "1.75"], 1), ("r2", [KHALED, "01-06-2018", "2.5"], 1)],
						),
						maths("sum1", ("", "21", ("يوم في السنة", "days a year")), ("÷", "12", ("شهر", "months")), ("=", "1.75", AHMED)),
						maths("sum2", ("", "30", ("يوم في السنة", "days a year")), ("÷", "12", ("شهر", "months")), ("=", "2.5", KHALED)),
					],
				},
			},
			steps=[
				step(
					"افتح **KSA HR Settings**، تاب **Annual Leave**. علّم **Enabled**، واختار نوع الإجازة السنوية وأول شهر.",
					"Open **KSA HR Settings**, **Annual Leave** tab. Tick **Enabled**, and choose the annual leave type and the first month.",
					why=(
						"**Accrue From Month** هو أول شهر النظام يحسبه. الرصيد اللي قبله بتسجّله مرة واحدة لكل موظف.",
						"**Accrue From Month** is the first month the system calculates. The balance before it is entered once per employee.",
					),
					screen="settings", at="enabled", put={"enabled": 1, "type": ("إجازة سنوية", "Annual Leave"), "month": "01-01-2027"},
				),
				step(
					"راجع عدد أيام السنة. جاهزة على نظام العمل.",
					"Check the days of a year. They are filled in from the Labor Law.",
					why=(
						"المادة 109: مش أقل من 21 يوم، ومش أقل من 30 بعد 5 سنين عند نفس الشركة. لو شركتك بتدّي أكتر، غيّر الرقم.",
						"Article 109: at least 21 days, and at least 30 after 5 years with the same company. If yours gives more, change the number.",
					),
					at="first", mark=["first", "after"],
				),
				step(
					"من **Add the Days**، اختار الأيام تنزل إمتى.",
					"In **Add the Days**, choose when the days are added.",
					why=(
						"**End of the Month** يعني أيام يناير تنزل ليلة 1 فبراير، فالموظف بياخد أيام الشهر اللي اشتغله فعلاً.",
						"**End of the Month** adds the days of January in the night of 1 February, so an employee gets the days of a month already worked.",
					),
					at="timing", put={"timing": "End of the Month"},
				),
				step(
					"سيب **Mode** على **Preview**، واحفظ، ومن قايمة **Accrual** دوس **Run Now**.",
					"Leave **Mode** on **Preview**, save, and in the **Accrual** menu press **Run Now**.",
					why=(
						"في الوضع ده النظام بيحسب ويوريك بس، ومفيش رصيد بيتغير. يعني تقدر تغلط وتعدّل براحتك.",
						"In this mode the system only calculates and shows you. No balance changes, so mistakes cost nothing.",
					),
					at="run", mark=["mode"],
				),
				step(
					"راجع الأرقام في **Accrual Statement**.",
					"Check the numbers in the **Accrual Statement**.",
					why=(
						"أحمد لسه ماكملش 5 سنين، فبيتحسب على 21. خالد كمّلهم، فبيتحسب على 30.",
						"Ahmed has not reached 5 years, so he is on 21. Khaled has, so he is on 30.",
					),
					screen="statement", show=["r1", "sum1", "r2", "sum2"],
				),
				step(
					"الأرقام مظبوطة؟ حوّل **Mode** لـ **Live** واحفظ.",
					"Are the numbers right? Set **Mode** to **Live** and save.",
					why=(
						"من هنا النظام بيشتغل كل ليلة لوحده. ولو إجازة بدون راتب اتسجلت متأخر، بيصلّح الفرق.",
						"From now on it works by itself every night. If an unpaid leave is entered late, it corrects the difference.",
					),
					screen="settings", at="mode", put={"mode": "Live"},
				),
			],
			remember=[
				("جرّب على **Preview** الأول، وبعد المراجعة حوّل **Live**", "Try it on **Preview** first, and go **Live** after checking"),
				("21 يوم في السنة = 1.75 في الشهر، و 30 = 2.5", "21 days a year = 1.75 a month, and 30 = 2.5"),
				("لو نوع الإجازة عليه Is Earned Leave، اقفله، عشان الأيام ماتنزلش مرتين", "If the leave type has Is Earned Leave ticked, untick it, or the days are added twice"),
			],
		),
		demo(
			("اختار الإيميل اللي بيبعت التنبيهات", "Choose the email that sends the alerts"),
			ask=(
				"التنبيهات بتوصل جوه النظام. وعايزها توصل كمان على الإيميل، ومن حساب إنت تختاره؟",
				"The alerts arrive inside the system. Do you also want them by email, from an account you choose?",
			),
			plan=[
				("تختار الحساب اللي بيبعت", "Choose the account that sends"),
				("تختار أنهي تنبيهات توصل", "Choose which alerts to send"),
				("تجرّب برسالة ليك إنت", "Try it with a message to yourself"),
			],
			screens={
				"settings": {
					"title": "KSA HR Settings",
					"buttons": [button("save", SAVE, True)],
					"blocks": [
						field("account", "Send From"),
						field("to", ("بيوصل لـ", "Sent to"), ("كل مدير موارد بشرية", "Every HR Manager"), flat=True),
						tick("contracts", "Contracts and Probations"),
						tick("documents", "Residency and Documents"),
						inside("test", "Send Me a Test Email"),
						note("sent", ("رسالة التجربة وصلت من: HR Alerts", "The test email arrived from: HR Alerts"), "green"),
					],
				},
			},
			steps=[
				step(
					"في تاب **Email**، اختار الحساب من **Send From**.",
					"On the **Email** tab, choose the account in **Send From**.",
					why=(
						"لو سبتها فاضية، النظام بيبعت من الحساب الافتراضي للموقع. ولو مفيش حساب خالص، دوس **Add an Email Account**.",
						"Left empty, the system uses the site's default account. If there is no account at all, press **Add an Email Account**.",
					),
					screen="settings", at="account", put={"account": "HR Alerts"},
				),
				step(
					"علّم على التنبيهات اللي عايزها على الإيميل.",
					"Tick the alerts you want by email.",
					why=(
						"بتوصل لكل **HR Manager** ليه إيميل. ولو الإيميل وقف لأي سبب، التنبيه جوه النظام بيوصل عادي.",
						"They go to every **HR Manager** with an email address. If email ever stops, the alert inside the system still arrives.",
					),
					at="contracts", mark=["to"], put={"contracts": 1, "documents": 1},
				),
				step(
					"احفظ الأول.",
					"Save first.",
					why=("زرار التجربة بيبعت من الحساب المحفوظ، مش من اللي لسه مكتوب على الشاشة.", "The test uses the saved account, not what is still only on the screen."),
					at="save",
				),
				step(
					"دوس **Send Me a Test Email**.",
					"Press **Send Me a Test Email**.",
					why=(
						"لو فيه غلطة هتشوف رد سيرفر البريد نفسه. ولو الرسالة ماظهرتش، بص في الـ Spam.",
						"If something is wrong you see the mail server's own answer. If the message does not show up, look in the spam folder.",
					),
					at="test", show=["sent"],
				),
			],
			remember=[
				("**Send From** فاضية = الحساب الافتراضي للموقع", "An empty **Send From** = the site's default account"),
				("اللي بيستلم هو كل **HR Manager**", "The receiver is every **HR Manager**"),
				("بعد أي تغيير في الحساب، ابعت رسالة تجربة", "Send a test after every change of the account"),
			],
		),
	],
	"leave": [
		demo(
			("إمتى الأيام بتنزل؟ الأربع اختيارات", "When are the days added? The four choices"),
			ask=(
				"أحمد ليه 21 يوم في السنة، يعني 1.75 في الشهر. متعيّن يوم 15، ورصيده صفر يوم 1 يناير. رصيده كام يوم 20 فبراير؟",
				"Ahmed has 21 days a year, so 1.75 a month. He joined on a 15th and has zero on 1 January. What is his balance on 20 February?",
			),
			plan=[
				("نفس الموظف ونفس اليوم، بأربع إجابات", "The same employee and day, with four answers"),
				("كل إجابة جت منين", "Where each answer comes from"),
				("أنهي اختيار يناسبك", "Which choice suits you"),
			],
			screens={
				"balance": {
					"title": ("رصيد أحمد يوم 20 فبراير", "Ahmed's balance on 20 February"),
					"blocks": [
						bars(
							"timings",
							[
								("end", "End of the Month", 50, "1.75"),
								("start", "Start of the Month", 100, "3.5"),
								("joining", "Joining Day of Each Month", 73, "2.54"),
								("daily", "Every Day", 84, "2.938"),
							],
						),
						note("same", ("آخر السنة الأربعة زي بعض: 21 يوم", "At the end of the year all four are the same: 21 days"), "green"),
					],
				},
			},
			steps=[
				step(
					"**End of the Month**: نزل يناير بس.",
					"**End of the Month**: only January was added.",
					why=("فبراير لسه ماخلصش، فأيامه لسه مانزلتش. مناسب لو عايز الموظف ياخد أيام اللي اشتغله بس.", "February has not ended, so its days are not there yet. Good if employees should only get what they have worked."),
					screen="balance", show=["end"],
				),
				step(
					"**Start of the Month**: نزل يناير وفبراير.",
					"**Start of the Month**: January and February were added.",
					why=("1.75 × 2 = 3.5. أيام الشهر كله بتنزل يوم 1. ولو الموظف مشي في نصه، الفرق بيتخصم لوحده.", "1.75 × 2 = 3.5. The whole month is added on the 1st. If the employee leaves halfway, the difference is taken back."),
					show=["start"],
				),
				step(
					"**Joining Day of Each Month**: نزل لحد 14 فبراير.",
					"**Joining Day of Each Month**: added up to 14 February.",
					why=("شهر الخدمة عنده بيبدأ يوم 15. فنزل 0.79 عن أول 14 يوم في يناير، و 1.75 عن الشهر من 15 يناير لـ 14 فبراير.", "His month of service starts on the 15th: 0.79 for the first 14 days of January, and 1.75 for 15 January to 14 February."),
					show=["joining"],
				),
				step(
					"**Every Day**: نزل لحد إمبارح، 19 فبراير.",
					"**Every Day**: added up to yesterday, 19 February.",
					why=("1.75 عن يناير، و 1.75 × 19 ÷ 28 عن فبراير = 1.188. مناسب لو عايز الرصيد مظبوط في أي يوم.", "1.75 for January, and 1.75 × 19 ÷ 28 for February = 1.188. Good if the balance must be exact on any day."),
					show=["daily"],
				),
				step(
					"مفيش اختيار بيدّي أيام أكتر من التاني.",
					"No choice gives more days than another.",
					why=("الفرق في ميعاد النزول بس. وتقدر تغيّر الاختيار في أي وقت، ومفيش يوم بيتحسب مرتين.", "Only the date they appear differs. You can change the choice at any time, and no day is counted twice."),
					show=["same"],
				),
			],
			remember=[
				("المجموع في السنة واحد في الأربعة", "The total of the year is the same in all four"),
				("مش عارف تختار؟ سيبها على **End of the Month**", "Not sure? Leave it on **End of the Month**"),
				("اللي بيمشي في نص الشهر بياخد أيامه لحد آخر يوم شغل، مهما كان الاختيار", "Whoever leaves mid-month gets the days up to the last day of work, whatever you choose"),
			],
		),
		demo(
			("ناس 21 يوم وناس 30", "21 days for some, 30 for others"),
			ask=(
				"المديرين عندك ليهم 30 يوم من أول سنة، وباقي الموظفين 21. تعملها إزاي؟",
				"Your managers have 30 days from their first year, and everyone else has 21. How do you set that?",
			),
			plan=[
				("تعمل فئة للمديرين بس", "Make a category for the managers only"),
				("تختار مين فيها ومن إمتى", "Choose who is in it, and since when"),
				("الباقي يفضل زي ما هو", "Everyone else stays as they are"),
			],
			screens={
				"settings": {
					"title": "KSA HR Settings",
					"blocks": [
						table(
							"categories",
							["Category", "Days per Year", "Employees Now"],
							[
								("managers", [("30 يوم", "30 Days"), "30", "2"], 1),
								("others", ["Everyone else", ("21، وبعد 5 سنين 30", "21, and 30 after 5 years"), {"id": "count", "value": "40"}]),
							],
							label="Annual Leave Categories",
						),
						inside("add", "Add a Leave Category", True),
					],
				},
				"category": {
					"title": "Add a Leave Category",
					"buttons": [button("save", SAVE, True)],
					"blocks": [
						field("days", "Days per Year"),
						field("name", "Category Name"),
						tick("same", "Same Days Every Year", 1),
						field("since", "It Applies", "Since Each Employee Joined"),
						table(
							"people",
							["", "Employee", ("أيامه دلوقتي", "Days now")],
							[("p1", [{"id": "k1", "value": "☐"}, KHALED, "30"]), ("p2", [{"id": "k2", "value": "☐"}, NOURA, "21"]), ("p3", ["☐", AHMED, "21"])],
							label="Who Gets These Days",
						),
					],
				},
			},
			steps=[
				step(
					"في تاب **Annual Leave**، أي حد مالوش فئة بياخد الأرقام العامة.",
					"On the **Annual Leave** tab, anyone without a category follows the general numbers.",
					why=("يعني مش محتاج فئة لكل الناس. اعمل فئة للمختلفين بس.", "So you don't need a category for everybody, only for the ones who differ."),
					screen="settings", mark=["count"],
				),
				step(
					"دوس **Add a Leave Category**.",
					"Press **Add a Leave Category**.",
					at="add",
				),
				step(
					"اكتب عدد الأيام: 30. اسم الفئة بيتكتب لوحده.",
					"Enter the days: 30. The name of the category is filled in.",
					why=("**Same Days Every Year** متعلّمة، يعني 30 ثابتة من أول يوم. شيل العلامة لو الأيام بتزيد بعد كام سنة.", "**Same Days Every Year** is ticked, so it is 30 from the first day. Untick it if the days go up after some years."),
					screen="category", at="days", mark=["same"], put={"days": "30", "name": ("30 يوم", "30 Days")},
				),
				step(
					"من **It Applies**، اختار الفئة تتطبق من إمتى.",
					"In **It Applies**, choose since when it counts.",
					why=("المدير ليه 30 من يوم ما اتعيّن. أما لو موظف اترقّى، اختار **From a Date** بتاريخ الترقية، والشهور اللي قبلها تفضل زي ما هي.", "A manager had 30 since joining. For a promotion choose **From a Date** with its date, and the months before it stay as they were."),
					at="since",
				),
				step(
					"علّم على الموظفين.",
					"Tick the employees.",
					why=("قدام كل واحد أيامه دلوقتي، فتعرف مين رصيده هيتغير. هنا نورة هتزيد من 21 لـ 30.", "Each one shows the days they have now, so you see whose balance changes. Here Noura goes from 21 to 30."),
					at="k1", put={"k1": "☑", "k2": "☑"},
				),
				step(
					"احفظ. الفئة ظهرت، والباقي 38.",
					"Save. The category is there, and 38 people are left in the rest.",
					why=("لو نزل لحد فيهم أيام قبل كده، النظام بيعيد الحساب والفرق بينزل كتصحيح.", "If days were already added for one of them, the system calculates again and adds the difference as a correction."),
					screen="settings", show=["managers"], put={"count": "38"},
				),
			],
			remember=[
				("الفئة للمختلفين بس، والباقي على الأرقام العامة", "A category is only for those who differ"),
				("ترقية؟ استخدم **From a Date** عشان الماضي مايتغيرش", "A promotion? Use **From a Date**, so the past stays"),
				("أقل من 21 يوم مخالف لنظام العمل", "Less than 21 days is against the Labor Law"),
			],
		),
		demo(
			("إجازة بدون راتب: الرصيد بيقل إمتى؟", "Unpaid leave: when does the balance grow less?"),
			ask=(
				"أحمد أخد 10 أيام بدون راتب في أبريل. هينزله 1.75 زي كل شهر، ولا أقل؟",
				"Ahmed took 10 days of unpaid leave in April. Does he get 1.75 like every month, or less?",
			),
			plan=[
				("الإجابة بترجع لاختيارك في الإعدادات", "The answer is your choice in the settings"),
				("الـ 10 أيام نفسهم بالخمس طرق", "The same 10 days in the five ways"),
				("أنهي طريقة هي نظام العمل", "Which one is the Labor Law"),
			],
			screens={
				"settings": {
					"title": "KSA HR Settings",
					"blocks": [field("method", "Unpaid Days Method", "Article 116"), field("limit", "Ignore First N Unpaid Days per Month", "5")],
				},
				"april": {
					"title": ("رصيد أبريل بعد 10 أيام بدون راتب", "The days of April after 10 unpaid days"),
					"blocks": [
						bars(
							"methods",
							[
								("law", "Article 116", 100, "1.75"),
								("each", "Proportional", 67, "1.167"),
								("after", "Threshold", 83, "1.458"),
								("stop", "Stop Above Threshold", 0, "0"),
								("whole", "Whole Month Only", 100, "1.75"),
							],
						),
					],
				},
			},
			steps=[
				step(
					"الاختيار في تاب **Unpaid Leave**، من **Unpaid Days Method**.",
					"The choice is on the **Unpaid Leave** tab, in **Unpaid Days Method**.",
					why=("مش شايف التاب؟ دوس **Show All Settings** فوق.", "Can't see the tab? Press **Show All Settings** at the top."),
					screen="settings", at="method",
				),
				step(
					"**Article 116**: أحمد بياخد 1.75 كاملة.",
					"**Article 116**: Ahmed gets the full 1.75.",
					why=("ده الجاهز ونظام العمل: أول 20 يوم من كل إجازة بدون راتب بيتحسبوا عادي. والـ 10 أيام جوه الـ 20.", "This is the default and the Labor Law: the first 20 days of each unpaid leave still count, and 10 is within the 20."),
					screen="april", show=["law"],
				),
				step(
					"**Proportional**: كل يوم بدون راتب بيقلل.",
					"**Proportional**: every unpaid day lowers it.",
					why=("اشتغل 20 يوم من 30، يبقى 1.75 × 20 ÷ 30 = 1.167.", "He worked 20 days of 30, so 1.75 × 20 ÷ 30 = 1.167."),
					show=["each"],
				),
				step(
					"**Threshold** على 5: أول 5 أيام في الشهر من غير تأثير.",
					"**Threshold** with 5: the first 5 days of the month change nothing.",
					why=("الـ 5 اللي بعدهم بس بيقللوا، يبقى 1.75 × 25 ÷ 30 = 1.458.", "Only the 5 after them count, so 1.75 × 25 ÷ 30 = 1.458."),
					show=["after"],
				),
				step(
					"**Stop Above Threshold** على 5: الشهر كله مابينزلش.",
					"**Stop Above Threshold** with 5: the whole month adds nothing.",
					why=("لحد 5 أيام مفيش تأثير. ومن اليوم السادس الشهر كله بيقف. ده أشد من المادة 116، فراجع لائحتك المعتمدة قبل ما تختاره.", "Up to 5 days nothing changes, and from the sixth the whole month stops. It is stricter than Article 116, so check your approved policy first."),
					show=["stop"],
				),
				step(
					"**Whole Month Only**: 1.75، لأن الشهر ماكانش كله بدون راتب.",
					"**Whole Month Only**: 1.75, because not all of the month was unpaid.",
					why=("الرصيد هنا بيقف بس لو كل أيام الشهر بدون راتب.", "Here the balance stops only when every day of the month is unpaid."),
					show=["whole"],
				),
			],
			remember=[
				("**Article 116** هي الجاهزة، وهي نظام العمل", "**Article 116** is the default, and it is the Labor Law"),
				("الـ 20 يوم لكل إجازة لوحدها، مش للسنة كلها", "The 20 days are for each leave, not for the whole year"),
				("أي طريقة تانية لازم تكون في لائحتك المعتمدة", "Any other way has to be in your approved policy"),
			],
		),
	],
	"sick": [
		demo(
			("المرضي وباقي الإجازات: ضغطة واحدة، وبعدها العقد", "Sick leave and the others: one click, then the contract"),
			ask=(
				"خالد تعبان، ونورة هتتجوز، وفهد مستني مولود. وعندك في النظام الإجازة السنوية بس. تضيف الباقي إزاي؟",
				"Khaled is ill, Noura is getting married, and Fahd expects a baby. Your system has only the annual leave. How do you add the rest?",
			),
			plan=[
				("تضيف إجازات نظام العمل كلها مرة واحدة", "Add all the leaves of the Labor Law at once"),
				("كل موظف ياخدهم من عقده", "Each employee gets them from the contract"),
				("الرصيد يتجدد لوحده كل سنة", "The balances are added again every year"),
			],
			screens={
				"settings": {
					"title": "KSA HR Settings",
					"blocks": [
						table(
							"law",
							["Leave", ("الأيام", "Days"), "Leave Type Here"],
							[
								(f"l{i}", [name, LAW_DAYS[name], {"id": f"t{i}", "value": "Missing"}])
								for i, name in enumerate(("Sick Leave", "Marriage Leave", CLOSE_FAMILY, "Paternity Leave", "Maternity Leave", "Hajj Leave"), 1)
							],
							label="Leaves of the Labor Law",
						),
						inside("add", "Add the Leaves of the Labor Law", True),
						field("men", "For Men"),
						field("women", "For Women"),
					],
				},
				"dialog": {
					"title": "Leaves of the Labor Law",
					"buttons": [button("go", "Add", True)],
					"blocks": [
						table(
							"rows",
							["Leave", "Days", "Use This Leave Type"],
							[
								("r1", ["Sick Leave", LAW_DAYS["Sick Leave"], {"id": "mine", "value": "—"}]),
								*((f"r{i}", [name, LAW_DAYS[name], "—"]) for i, name in enumerate(("Marriage Leave", CLOSE_FAMILY, "Paternity Leave", "Maternity Leave", "Hajj Leave"), 2)),
							],
						),
						note(
							"raised",
							filled("{0}: {1} goes up from {2} to {3}", OLD_SICK, "Maximum Leave Allocation Allowed per Leave Period", str(OLD_MAXIMUM), LAW_DAYS["Sick Leave"]),
							"orange",
						),
					],
				},
				"contract": {
					"title": "KSA Employment Contract",
					"buttons": [button("submit", SUBMIT, True)],
					"blocks": [
						field("who", "Employee", KHALED),
						field("policy", "Leave Policy"),
						table(
							"given",
							["Leave", "Days", "Pay of the Days"],
							[
								("g1", ["Sick Leave", LAW_DAYS["Sick Leave"], (f"{FULL} بأجر كامل، {PART} بنسبة {PART_PAY}%، {UNPAID} بدون أجر", f"{FULL} in full, {PART} at {PART_PAY}%, {UNPAID} unpaid")], 1),
								*((f"g{i}", [name, LAW_DAYS[name], "Full pay"], 1) for i, name in enumerate(("Marriage Leave", CLOSE_FAMILY, "Paternity Leave", "Hajj Leave"), 2)),
							],
							label="Other Leaves",
						),
						note("done", ("رصيد كل إجازة نزل لخالد", "Khaled has the balance of each leave"), "green"),
					],
				},
				"years": {
					"title": ("أرصدة خالد، سنة ورا سنة", "Khaled's balances, year after year"),
					"blocks": [
						line(
							"time",
							[
								("one", 15, "01-03-2027", ("اعتمدت العقد", "You submit it")),
								("two", 50, "01-12-2027", ("أرصدة 2028 نزلت", "2028 is added")),
								("three", 85, "01-01-2028", ("بيبدأ ياخد منها", "He can use it")),
							],
						),
						note("bell", ("حاجة منعت التجديد؟ التنبيه بيوصل قبلها بأسبوع", "Something stopped it? You are told a week before"), "orange"),
					],
				},
			},
			steps=[
				step(
					"افتح **KSA HR Settings**، تاب **Other Leaves**.",
					"Open **KSA HR Settings**, **Other Leaves** tab.",
					why=("الجدول فيه إجازات نظام العمل. **Missing** يعني مفيش نوع إجازة ليها عندك، فمحدش هيعرف يطلبها.", "The table has the leaves of the Labor Law. **Missing** means that there is no leave type for it here, so nobody can request it."),
					screen="settings", mark=["t1", "t2", "t3", "t4", "t5", "t6"],
				),
				step(
					"دوس **Add the Leaves of the Labor Law**.",
					"Press **Add the Leaves of the Labor Law**.",
					why=("بدل ما تعمل كل نوع إجازة وكل سياسة بإيدك، وتدوّر على أيامهم في نظام العمل.", "Otherwise you would make every leave type and policy by hand, and look up the days in the law."),
					at="add",
				),
				step(
					"عندك نوع مرضي شغال؟ اختاره في **Use This Leave Type**.",
					"Do you already have a sick leave type? Choose it in **Use This Leave Type**.",
					why=("بيفضل باسمه ورصيده وطلباته. واللي تسيبه فاضي، بيتعمل له نوع جديد.", "It keeps its name, balances and requests. For a row you leave empty, a new type is made."),
					screen="dialog", at="mine", put={"mine": OLD_SICK}, show=["raised"],
				),
				step(
					f"اقرا اللي تحت القايمة: أقصى حاجة في نوعك القديم {OLD_MAXIMUM} يوم، وهتبقى {LAW_DAYS['Sick Leave']}.",
					f"Read what is under the list: the maximum of your old type is {OLD_MAXIMUM} days, and it becomes {LAW_DAYS['Sick Leave']}.",
					why=("HRMS بيرفض سياسة أيامها أكتر من الحد الأقصى للنوع. الحد بيترفع بس، ومابيقلّش أبداً.", "HRMS refuses a policy with more days than the maximum of the leave type. The limit is only raised, and never lowered."),
					mark=["raised"],
				),
				step(
					"دوس **Add**.",
					"Press **Add**.",
					why=("ولو شركتك بتدّي أيام أكتر، زوّدها في عمود الأيام قبل ما تدوس.", "If your company gives more days, raise them in the days column first."),
					at="go",
				),
				step(
					"خلصت: الأنواع كلها موجودة، ومعاها سياسة للرجال وسياسة للنساء.",
					"Done: every type is there, with one policy for men and one for women.",
					why=("إجازة المولود في سياسة الرجال، وإجازة الوضع في سياسة النساء. والباقي في الاتنين.", "The paternity leave is in the policy for men, the maternity leave in the one for women, and the rest in both."),
					screen="settings",
					put={
						"t1": OLD_SICK, "t2": "Marriage Leave", "t3": CLOSE_FAMILY, "t4": "Paternity Leave", "t5": "Maternity Leave", "t6": "Hajj Leave",
						"men": "Labor Law Leaves (Men)", "women": "Labor Law Leaves (Women)",
					},
					hide=["add"],
				),
				step(
					"افتح عقد خالد. **Leave Policy** جاية جاهزة.",
					"Open Khaled's contract. **Leave Policy** is filled in.",
					why=("النظام اختار سياسة الرجال من ملفه. والجدول بيقولك كل إجازة كام يوم، وأجرها إيه.", "The system chose the policy for men from his record. The table shows the days and the pay of each leave."),
					screen="contract", at="policy", put={"policy": "Labor Law Leaves (Men)"}, show=["g1", "g2", "g3", "g4", "g5"],
				),
				step(
					"دوس **Submit**.",
					"Press **Submit**.",
					why=("كل إجازة بينزل لها رصيد، ويقدر يطلبها من الكمبيوتر أو الموبايل. الحج بس بيستنى سنتين خدمة.", "Each leave gets its balance, and he can request it on the computer or the phone. Only Hajj waits for two years of service."),
					at="submit", show=["done"], hide=["submit"],
				),
				step(
					"رصيد السنة الجديدة بينزل لوحده.",
					"The balances of the new year are added by themselves.",
					why=("طول ما العقد ساري، قبل السنة الجديدة بشهر. مش محتاج تفتح كل موظف في يناير.", "A month before the new year, while the contract runs. You don't have to open every employee in January."),
					screen="years", show=["one", "two", "three", "bell"],
				),
			],
			remember=[
				("ضغطة واحدة في الإعدادات، وبعدها كله من العقد", "One click in the settings, and the contract does the rest"),
				("أيام الزواج والوفاة لكل مرة، مش لكل سنة", "The days for a marriage or a death are for each time, not for each year"),
				(f"وفاة الجد أو الجدة أو الحفيد زي وفاة الأب أو الابن: {LAW_DAYS[CLOSE_FAMILY]} أيام", f"The death of a grandparent or a grandchild counts like that of a parent or a child: {LAW_DAYS[CLOSE_FAMILY]} days"),
				("الإجازة السنوية مش هنا: رصيدها بيزيد كل شهر", "Annual leave is not here: its balance grows every month"),
			],
		),
		demo(
			(f"مرض {SICK_DAYS} يوم وراتبه {amount(WAGE)}: يقبض كام؟", f"{SICK_DAYS} sick days on a salary of {amount(WAGE)}: what is paid?"),
			ask=(
				f"خالد راتبه {amount(WAGE)}، ومرض {SICK_DAYS} يوم. راتبه ينقص كام، ومين اللي بيحسبها؟",
				f"Khaled earns {amount(WAGE)} and is ill for {SICK_DAYS} days. How much less is he paid, and who works it out?",
			),
			plan=[
				("أيام المرض بتتدفع إزاي في نظام العمل", "How the Labor Law pays sick days"),
				("خالد يشوف أجره قبل ما يبعت الطلب", "Khaled sees the pay before he sends the request"),
				("راتب مايو وراتب يونيو بالأرقام", "The salary of May and of June, in figures"),
			],
			screens={
				"law": {
					"title": ("أجر يوم المرض", "The pay of a sick day"),
					"blocks": [
						bars(
							"shares",
							[
								("full", (f"أول {FULL} يوم", f"The first {FULL} days"), 100, "100%"),
								("part", (f"الـ {PART} اللي بعدهم", f"The next {PART}"), PART_PAY, f"{PART_PAY}%"),
								("none", (f"الـ {UNPAID} اللي بعدهم", f"The {UNPAID} after them"), 0, "0%"),
							],
						),
						note("year", ("العدّ بيبدأ من أول يوم مرض للموظف، ولمدة سنة", "The count starts with the employee's first sick day, for one year")),
					],
				},
				"request": {
					"title": "Leave Application",
					"buttons": [button("save", SAVE, True)],
					"blocks": [
						field("who", "Employee", KHALED),
						field("type", "Leave Type"),
						field("from", "From Date"),
						field("to", "To Date"),
						field("days", "Total Leave Days"),
						note(
							"pay",
							(
								f"أجر هذه الأيام: {FULL} بأجر كامل، {SICK_DAYS - FULL} بنسبة {PART_PAY}%. أيام المرض منذ 02-05-2027 مع هذه الأيام: {SICK_DAYS}.",
								f"Pay of these days: {FULL} in full, {SICK_DAYS - FULL} at {PART_PAY}%. Sick days since 02-05-2027, these included: {SICK_DAYS}.",
							),
						),
					],
				},
				"slip": {
					"title": "Salary Slip",
					"blocks": [
						table(
							"months",
							[("الشهر", "Month"), ("أيام المرض", "Sick days"), "Sick Days Without Pay", "Payment Days", ("الراتب", "Salary")],
							[
								("may", [("مايو", "May"), (f"{FULL} بأجر كامل", f"{FULL} in full"), "0", "31", amount(WAGE)], 1),
								("june", [("يونيو", "June"), (f"{SICK_DAYS - FULL} بنسبة {PART_PAY}%", f"{SICK_DAYS - FULL} at {PART_PAY}%"), "2.5", "27.5", "8,250"], 1),
							],
						),
						maths("off", ("", str(SICK_DAYS - FULL), ("أيام مرض", "sick days")), ("×", "25%", ("مش مدفوعة", "not paid")), ("=", "2.5", ("يوم بيتخصم", "days off the pay"))),
						maths("money", ("", amount(WAGE), ("الراتب", "salary")), ("×", "27.5 ÷ 30", ("الأيام المدفوعة", "days paid")), ("=", "8,250", ("راتب يونيو", "June"))),
					],
				},
				"again": {
					"title": ("لو تعب تاني", "If he is ill again"),
					"blocks": [
						line(
							"time",
							[
								("one", 15, "02-05-2027", ("أول يوم مرض", "First sick day")),
								("two", 50, "10-06-2027", (f"اتحسب {SICK_DAYS} يوم", f"{SICK_DAYS} days counted")),
								("three", 85, "02-05-2028", ("العدّ من الأول", "Count restarts")),
							],
						),
						note(
							"left",
							(
								f"باقي له في السنة دي: {FULL + PART - SICK_DAYS} يوم بـ {PART_PAY}%، و{UNPAID} يوم بدون أجر",
								f"Left in this year: {FULL + PART - SICK_DAYS} days at {PART_PAY}%, and {UNPAID} without pay",
							),
						),
					],
				},
			},
			steps=[
				step(
					"نظام العمل بيقسم أيام المرض 3 أجزاء.",
					"The Labor Law divides the sick days into 3 parts.",
					why=("ده في المادة 117. والأيام بتتجمع حتى لو متفرقة: أسبوع في مايو وأسبوع في أكتوبر، يبقوا أسبوعين.", "It is Article 117. The days are added up even when they are apart: a week in May and a week in October make two weeks."),
					screen="law", show=["full", "part", "none", "year"],
				),
				step(
					"خالد بيطلب إجازة مرضية من 2 مايو لـ 10 يونيو.",
					"Khaled requests a sick leave from 2 May to 10 June.",
					why=(f"طلب واحد بنوع إجازة واحد. ماتقسمهوش عند يوم {FULL}: النظام عارف اليوم اللي الأجر بيتغير فيه.", f"One request with one leave type. Don't split it at day {FULL}: the system knows the day on which the pay changes."),
					screen="request", at="type", put={"type": "Sick Leave", "from": "02-05-2027", "to": "10-06-2027", "days": str(SICK_DAYS)},
				),
				step(
					"قبل ما يحفظ، شايف أيامه هتتدفع إزاي.",
					"Before he saves, he sees how the days are paid.",
					why=("نفس السطر بيظهر في الموبايل. فمفيش مفاجأة يوم الراتب.", "The phone shows the same line, so payday brings no surprise."),
					show=["pay"],
				),
				step(
					"قسيمة مايو: الراتب كامل.",
					"The slip of May: the full salary.",
					why=(f"الـ {FULL} يوم بتوع مايو كلهم بأجر كامل. واعتمد الإجازة قبل ما تعمل القسيمة: هي بتحسب المعتمد بس.", f"All {FULL} sick days of May are paid in full. Approve the leave before you make the slip: it counts approved leaves only."),
					screen="slip", show=["may"],
				),
				step(
					"قسيمة يونيو: 8,250 بدل 9,000.",
					"The slip of June: 8,250 and not 9,000.",
					why=(f"كل يوم بـ {PART_PAY}% بيتخصم منه ربع يوم، يبقى 2.5 يوم. وكل بنود الراتب بتتحسب على 27.5 يوم.", f"A day at {PART_PAY}% loses a quarter of a day, so 2.5 days. Every part of the salary is worked out on 27.5 days."),
					show=["june", "off", "money"],
				),
				step(
					"تعب تاني في أكتوبر؟ العدّ بيكمل من مكانه.",
					"Ill again in October? The count goes on from here.",
					why=("مش بيبدأ من الأول في يناير، ولا مع كل إجازة. بيبدأ بعد سنة من أول يوم مرض.", "It does not start again in January, nor with every leave. It starts again a year after the first sick day."),
					screen="again", show=["one", "two", "left", "three"],
				),
			],
			remember=[
				(f"{FULL} يوم كامل، و{PART} بـ {PART_PAY}%، و{UNPAID} بدون أجر", f"{FULL} days in full, {PART} at {PART_PAY}%, and {UNPAID} without pay"),
				("نوع واحد وطلب واحد، والحسبة على النظام", "One type and one request: the system does the sum"),
				("اعتمد الإجازة قبل قسيمة الشهر", "Approve the leave before the slip of the month"),
			],
		),
	],
	"tickets": [
		demo(
			("تذكرة للموظف وعائلته، من السياسة للحجز", "A ticket for the family, from policy to booking"),
			ask=(
				"خالد عقده فيه تذكرة كل سنة ليه ولمراته وابنه. النظام يعرف ده منين، ومين بيوافق؟",
				"Khaled's contract gives a yearly ticket for him, his wife and his son. How does the system know, and who approves?",
			),
			plan=[
				("السياسة: القاعدة والأسعار", "The policy: the rule and the fares"),
				("ملف الموظف: وجهته وعائلته", "The employee: the destination and the family"),
				("الطلب: من الموظف للموافقة للحجز", "The request: from employee to approval to booking"),
			],
			screens={
				"policy": {
					"title": "KSA Ticket Policy",
					"buttons": [button("save", SAVE, True)],
					"blocks": [
						field("years", "Every N Years"),
						field("valid", "Valid For (Months)", "12"),
						tick("spouse", "Covers Spouse"),
						tick("children", "Covers Children"),
						table("fares", ["Destination", ("بالغ", "Adult"), ("طفل", "Child")], [("fare", [CAIRO, "2,000", "1,500"], 1)]),
					],
				},
				"employee": {
					"title": KHALED,
					"buttons": [button("save", SAVE, True)],
					"blocks": [
						field("policy", "Ticket Policy"),
						field("destination", "Ticket Destination"),
						table(
							"family",
							["Name", "Relation", "Ticket Eligible"],
							[("sara", [SARA, "Spouse", "✓"], 1), ("omar", [OMAR, "Child", "✓"], 1)],
							label="Dependents",
						),
					],
				},
				"request": {
					"title": "KSA Ticket Request",
					"buttons": [button("send", "Send for Approval", True), button("approve", "Approve", True, hidden=True)],
					"blocks": [
						field("status", "Status", "Draft", flat=True),
						field("who", "Who Is Travelling"),
						table(
							"travellers",
							["Travellers", ("السعر", "Fare")],
							[("t1", [KHALED, "2,000"], 1), ("t2", [SARA, "2,000"], 1), ("t3", [OMAR, "1,500"], 1)],
						),
						field("total", "Total Fare"),
						field("booking", "Ticket / Booking Number"),
					],
				},
			},
			steps=[
				step(
					"السياسة بتقول: تذكرة كل كام سنة، ولمين، وبكام.",
					"The policy says how often there is a ticket, for whom, and at what fare.",
					why=("بتتعمل مرة واحدة وتتربط بكل اللي عقودهم زي بعض. **Valid For (Months)** هي المدة اللي لازم يطلب فيها، وبعدها بتضيع.", "It is made once for everyone with the same terms. **Valid For (Months)** is how long the ticket can be asked for before it is lost."),
					screen="policy", at="years", put={"years": "1", "spouse": 1, "children": 1}, show=["fare"],
				),
				step(
					"في ملف خالد، اختار السياسة والوجهة، وسجّل عائلته.",
					"On Khaled's record, choose the policy and the destination, and enter the family.",
					why=("كده النظام عرف كل حاجة. والاستحقاق بيظهر لوحده كل سنة في ذكرى تعيينه.", "Now the system knows everything, and the entitlement appears by itself every year on the day he joined."),
					screen="employee", at="policy", put={"policy": ("الموظفين - سنوي", "Staff - Yearly"), "destination": CAIRO}, show=["sara", "omar"],
				),
				step(
					"خالد بيعمل الطلب، ويختار مين مسافر من **Who Is Travelling**.",
					"Khaled makes the request and chooses who travels in **Who Is Travelling**.",
					why=("2,000 + 2,000 + 1,500 = 5,500. ولو اختار **Employee Only**، تذاكر عائلته بتضيع، إلا لو السياسة عليها **Family Can Travel Separately**.", "2,000 + 2,000 + 1,500 = 5,500. With **Employee Only** the family's tickets are lost, unless the policy has **Family Can Travel Separately**."),
					screen="request", at="who", put={"who": "Employee and Family", "total": "5,500"}, show=["t1", "t2", "t3"],
				),
				step(
					"بيبعت الطلب للموافقة.",
					"He sends it for approval.",
					why=("لو السياسة بتطلب إجازة، النظام بيتأكد إن السفر جوه إجازته السنوية. وبيراجع كمان إقامة كل واحد مسافر، وده موضوع الشرح اللي بعده.", "If the policy asks for a leave, the system checks that the trip is within his annual leave. It also checks the Iqama of everybody who travels, which the next animation shows."),
					at="send", put={"status": "Pending Approval"}, hide=["send"], show=["approve"],
				),
				step(
					"**HR Manager** بيوافق.",
					"The **HR Manager** approves.",
					why=("محدش بيوافق على طلب هو اللي عمله. ومن هنا الاستحقاق اتستخدم، فمفيش طلب تاني عليه.", "Nobody approves a request they made themselves. From here the entitlement is used, so it can't be asked for twice."),
					at="approve", put={"status": "Approved"}, hide=["approve"],
				),
				step(
					"بعد الحجز، HR بتكتب رقم التذكرة.",
					"After booking, HR writes the ticket number.",
					why=("كده الطلب خلص، وتقدر تقارن التكلفة الفعلية بالسعر في تقرير التذاكر.", "That closes the request, and the ticket report compares the real cost with the fare."),
					at="booking", put={"booking": "SV-305-7721", "status": "Issued"},
				),
			],
			remember=[
				("القاعدة في السياسة، والعائلة في ملف الموظف", "The rule is in the policy, the family is on the employee"),
				("الاستحقاق بيظهر لوحده، والموظف بيطلب", "The entitlement appears by itself, and the employee asks"),
				("المسار: مسودة، ثم موافقة، ثم حجز", "The way: draft, approval, booking"),
			],
		),
		demo(
			("باقي كام تذكرة لخالد؟", "How many tickets does Khaled have left?"),
			ask=(
				"خالد بيطلب إجازته، وعقده فيه تذكرة كل سنة ليه ولمراته وابنه. باقيله كام تذكرة؟ وفين أشوف كل حركة على تذاكره؟",
				"Khaled asks for his leave, and his contract gives a ticket every year for him, his wife and his son. How many are left, and where is every movement of his tickets?",
			),
			plan=[
				("عدد التذاكر جوه طلب الإجازة نفسه", "The number of tickets on the leave itself"),
				("الطلب بيغيّر الرقم إمتى", "When a request changes the number"),
				("كشف الحركة: كل سطر والباقي بعده", "The ledger: each line and what is left after it"),
			],
			screens={
				"leave": {
					"title": "Leave Application",
					"buttons": [button("ask", "Request Ticket", True), button("ledger", "Ticket Ledger")],
					"blocks": [
						field("who", "Employee"),
						field("type", "Leave Type"),
						table(
							"tickets",
							["Tickets Due On", "Tickets Due", "Used", "Requested", "Available to Request"],
							[
								(
									"mine",
									[
										written(NEXT_TICKETS),
										str(FAMILY_TICKETS),
										{"id": "used", "value": "0"},
										{"id": "asked", "value": "0"},
										{"id": "free", "value": str(FAMILY_TICKETS)},
									],
									1,
								)
							],
							label="Travel Tickets",
						),
						note("three", ("3 تذاكر: خالد وسارة وعمر، كل واحد بتذكرة", "3 tickets: Khaled, Sara and Omar, one each")),
					],
				},
				"ledger": {
					"title": "KSA Ticket Ledger",
					"blocks": [
						table("moves", ["Date", "Movement", "Tickets", "Tickets Left"], movements()),
						note("next", ("الباقي 0، والتذاكر الجاية تستحق 10-03-2028", "0 left, and the next tickets fall due on 10-03-2028"), "green"),
					],
				},
			},
			steps=[
				step(
					"اختار خالد والإجازة السنوية، فتظهر تذاكره تحت التواريخ.",
					"Choose Khaled and the annual leave, and his tickets appear under the dates.",
					why=("الرقم بيتحسب من استحقاقاته، ومحدش بيكتبه. وبيظهر قبل ما تحفظ الطلب.", "The number is worked out from his entitlements, and nobody types it. It is there before you save the request."),
					screen="leave", at="type", put={"who": KHALED, "type": "Annual Leave"}, show=["mine", "three"],
				),
				step(
					"بعد ما تحفظ الإجازة، دوس **Request Ticket**.",
					"After saving the leave, press **Request Ticket**.",
					why=("الطلب بيفتح والإجازة وتواريخها مكتوبين. والـ 3 بقوا «مطلوبين»، فمحدش يطلبهم تاني.", "The request opens with the leave and its dates filled in. The 3 are now requested, so nobody can ask for them again."),
					at="ask", put={"asked": "3", "free": "0"}, hide=["ask", "three"],
				),
				step(
					"الـ HR يوافق على الطلب، فالـ 3 يبقوا مستخدمين.",
					"HR approves the request, and the 3 are used.",
					why=("الموافقة هي اللي بتخصم. لو الطلب اترفض أو اتلغى، التذاكر بترجع متاحة.", "Approving is what takes them. If the request is rejected or cancelled, the tickets are available again."),
					put={"used": "3", "asked": "0"},
				),
				step(
					"دوس **Ticket Ledger** تشوف كل حركة من أول يوم.",
					"Press **Ticket Ledger** to see every movement from the first day.",
					why=("أول تذاكر استحقت 10-03-2026، ومحدش طلبها في الـ 12 شهر صلاحيتها، فضاعت.", "The first tickets fell due on 10-03-2026. Nobody asked for them in the 12 months they were valid, so they were lost."),
					at="ledger",
				),
				step(
					"اقرا العمود الأخير: الباقي بعد كل حركة.",
					"Read the last column: what is left after each movement.",
					why=("زي كشف حساب البنك. + يعني استحق، و − يعني خرجت أو ضاعت.", "Like a bank statement: + fell due, − went out or was lost."),
					screen="ledger", show=["move1", "move2", "move3"],
				),
				step(
					"وآخر سطر هو الطلب بتاع الإجازة دي.",
					"The last line is the request of this leave.",
					why=("قدامه رقم الطلب ورقم الإجازة والتكلفة، وتدوس عليهم يفتحوا.", "Next to it are the request, the leave and the cost, and a click opens them."),
					show=["move4", "next"],
				),
			],
			remember=[
				("عدد التذاكر تحت التواريخ في طلب الإجازة", "The number of tickets is under the dates of the leave"),
				("الموافقة بتخصم، والرفض والإلغاء بيرجّعوا", "Approval takes them, a rejection or a cancellation gives them back"),
				("كل حركة وتاريخها في كشف حركة التذاكر", "Every movement and its date are in the ticket ledger"),
			],
		),
		demo(
			("إقامة سارة هتنتهي وهم مسافرين", "Sara's Iqama ends while they are away"),
			ask=(
				f"خالد وعائلته مسافرين وراجعين يوم {written(BACK)}. وإقامة سارة مراته هتنتهي يوم {written(SARA_ENDS)}، وهي برّه. مين هياخد باله قبل ما يسافروا؟",
				f"Khaled and his family travel, and come back on {written(BACK)}. The Iqama of Sara, his wife, ends on {written(SARA_ENDS)}, while she is away. Who will notice before they leave?",
			),
			plan=[
				("الطلب بيراجع إقامة وجواز كل واحد مسافر", "The request checks the Iqama and the passport of everybody who travels"),
				("اللي تاريخه ناقص، النظام بيقول عليه", "The system names whoever has no date"),
				("تجدد من نفس الصندوق، وبعدها توافق", "Renew from the same box, then approve"),
			],
			screens={
				"family": {
					"title": KHALED,
					"buttons": [button("save", SAVE, True)],
					"blocks": [
						table(
							"people",
							["Name", "Relation", "Iqama Expiry", "Passport Expiry"],
							[
								("sara", [SARA, "Spouse", {"id": "sara_ends", "value": written(SARA_ENDS)}, "14-08-2031"]),
								("omar", [OMAR, "Child", {"id": "omar_ends", "value": "—"}, "09-03-2030"]),
							],
							label="Dependents",
						),
					],
				},
				"request": {
					"title": "KSA Ticket Request",
					"buttons": [button("send", "Send for Approval", True), button("approve", "Approve", True, hidden=True)],
					"blocks": [
						box(
							"warning",
							"Renew before the travel:",
							[
								("short", filled("The Iqama of {0} ends on {1}, and the return is on {2}.", SARA, written(SARA_ENDS), written(BACK)), "renew", "Renew"),
								("unknown", filled("Not checked, because no date is entered: {0}.", filled("{0} ({1})", "Iqama", OMAR)), "enter", "Enter the Date"),
							],
						),
						field("leaves", "Departure Date"),
						field("back", "Return Date"),
						table("travellers", ["Travellers", ""], [("t1", [KHALED, "Employee"]), ("t2", [SARA, "Spouse"]), ("t3", [OMAR, "Child"])]),
						note("approved", ("الطلب اتعتمد", "The request is approved"), "green"),
					],
				},
				"phone": {
					"title": ("الوارد عند الـ HR", "HR's inbox"),
					"phone": 1,
					"blocks": [
						table("asked", [("للاعتماد", "To approve"), ""], [("a1", [KHALED, ("تذكرة سفر", "Travel ticket")])]),
						box(
							"same",
							("جدّد قبل السفر:", "Renew before the travel:"),
							[
								("s1", ("إقامة سارة تنتهي في 20 يناير 2027، والعودة في 5 فبراير 2027.", "The Iqama of Sara ends on 20 January 2027, and the return is on 5 February 2027."), None, None),
								("s2", ("لم تتم مراجعتها لأن تاريخها غير مسجل: الإقامة (عمر).", "Not checked, because no date is entered: Iqama (Omar)."), None, None),
							],
						),
						inside("yes", ("موافقة", "Approve"), True),
					],
				},
				"renewal": {
					"title": "KSA Document Renewal",
					"buttons": [button("submit", SUBMIT, True)],
					"blocks": [
						field("employee", "Employee", KHALED),
						field("document", "Document", "Iqama"),
						field("member", "For a Family Member", SARA),
						field("old", "Expired or Expires On", written(SARA_ENDS)),
						field("new", "New Expiry Date"),
						note("done", ("التاريخ الجديد نزل قدام سارة في ملف خالد", "The new date is next to Sara on Khaled's record"), "green"),
					],
				},
			},
			steps=[
				step(
					"في ملف خالد، جدول **Dependents** فيه إقامة وجواز كل فرد من عائلته.",
					"On Khaled's record, the **Dependents** table has the Iqama and the passport of each family member.",
					why=("ده اللي النظام بيراجع عليه. إقامة سارة تاريخها مكتوب، وإقامة عمر لسه، وهنشوف ده هيعمل إيه.", "This is what the system checks against. Sara's Iqama has a date and Omar's has none, and we will see what that does."),
					screen="family", mark=["sara_ends", "omar_ends"],
				),
				step(
					"خالد بيكتب في الطلب يوم السفر ويوم الرجوع، والصندوق بيظهر على طول.",
					"Khaled enters the departure and the return on the request, and the box appears at once.",
					why=(
						f"إقامة سارة هتنتهي يوم {written(SARA_ENDS)} والرجوع يوم {written(BACK)}، يعني هتخلص وهي مسافرة. وخالد عرف ده حتى قبل ما يحفظ.",
						f"Sara's Iqama ends on {written(SARA_ENDS)} and they return on {written(BACK)}, so it runs out while she is away. Khaled knows before he even saves.",
					),
					screen="request", put={"leaves": written(LEAVES), "back": written(BACK)}, show=["warning"],
				),
				step(
					"يقدر يبعت الطلب عادي.",
					"He can still send the request.",
					why=("الصندوق بينبّه ومابيمنعش، لأن التجديد ممكن يخلص قبل السفر.", "The box warns and does not stop him, because the renewal may be done before the travel."),
					at="send", hide=["send"], show=["approve"],
				),
				step(
					"الـ HR بيلاقي نفس التنبيه فوق زرار الموافقة.",
					"HR finds the same warning above the approve button.",
					why=("على الموبايل وعلى الكمبيوتر، فمحدش بيوافق وهو مش واخد باله.", "It is there on the phone and on the computer, so nobody approves without knowing."),
					screen="phone", show=["same"],
				),
				step(
					"نبدأ بعمر: دوس **Enter the Date**.",
					"Omar first: press **Enter the Date**.",
					why=("النظام مابيخمّنش. اللي مالوش تاريخ بيقولك إنه ماراجعوش، بدل ما تفتكر إن كله تمام.", "The system does not guess. It says who it could not check, so that you don't take it for all clear."),
					screen="request", at="enter",
				),
				step(
					"الزرار بيفتح جدول العائلة. اكتب تاريخ عمر واحفظ.",
					"It opens the family table. Enter Omar's date and save.",
					why=(f"{written(OMAR_ENDS)} بعد الرجوع بكتير، يبقى عمر مفيش عليه مشكلة.", f"{written(OMAR_ENDS)} is long after the return, so Omar is fine."),
					screen="family", at="omar_ends", put={"omar_ends": written(OMAR_ENDS)},
				),
				step(
					"جددت إقامة سارة في أبشر أو مقيم؟ ارجع للطلب ودوس **Renew**.",
					"Renewed Sara's Iqama in Absher or Muqeem? Go back to the request and press **Renew**.",
					why=("سطر عمر اختفى خلاص. والزرار بيفتح التجديد واسم سارة وتاريخها القديم مكتوبين.", "The line about Omar is gone. The button opens the renewal with Sara's name and the old date filled in."),
					screen="request", gone=["unknown"], at="renew",
				),
				step(
					"اكتب التاريخ الجديد ودوس **Submit**.",
					"Enter the new date and press **Submit**.",
					why=("التاريخ بينزل في ملف خالد لوحده، وتنبيهات إقامة سارة بتبدأ من جديد على 2028.", "The date goes to Khaled's record by itself, and the alerts for Sara's Iqama start again for 2028."),
					screen="renewal", at="new", put={"new": written(SARA_RENEWED)}, hide=["submit"], show=["done"],
				),
				step(
					"ارجع للطلب: مفيش صندوق. وافق وانت مطمن.",
					"Back on the request there is no box: approve with confidence.",
					why=("معنى كده إن إقامات وجوازات كل المسافرين سارية لبعد الرجوع.", "It means that the Iqamas and the passports of everybody who travels last beyond the return."),
					screen="request", gone=["warning"], at="approve", hide=["approve"], show=["approved"],
				),
			],
			remember=[
				("كل واحد مسافر بيتراجع، حتى لو العائلة مسافرة لوحدها", "Everybody who travels is checked, even when the family travels alone"),
				("تاريخ ناقص = ماتراجعش. كمّله من **Enter the Date**", "No date = not checked. Fill it in with **Enter the Date**"),
				("جدد في أبشر أو مقيم الأول، وبعدها سجّله هنا بـ **Renew**", "Renew in Absher or Muqeem first, then record it here with **Renew**"),
			],
		),
		demo(
			(f"الجواز لازم يفضل فيه أكتر من {VISA_DAYS} يوم", f"A passport needs more than {VISA_DAYS} days"),
			ask=(
				f"أحمد وبنته ليلى راجعين يوم {written(BACK)}، وجوازها صالح لحد {written(LAYLA_ENDS)}، يعني لبعد الرجوع. طيب النظام بينبّه ليه؟",
				f"Ahmed and his daughter Layla come back on {written(BACK)}, and her passport lasts until {written(LAYLA_ENDS)}, after the return. So why does the system warn?",
			),
			plan=[
				("تكتب جواز كل فرد من العائلة", "Enter the passport of each family member"),
				("تفهم الحسبة: من يوم السفر، مش من يوم الرجوع", "See the count: from the travel, not from the return"),
				("تسجّل الجواز الجديد", "Record the new passport"),
			],
			screens={
				"family": {
					"title": AHMED,
					"buttons": [button("save", SAVE, True)],
					"blocks": [
						table(
							"people",
							["Name", "Relation", "Iqama Expiry", "Passport Expiry"],
							[("layla", [LAYLA, "Child", "30-09-2027", {"id": "layla_ends", "value": "—"}])],
							label="Dependents",
						),
						note("followed", ("ومن دلوقتي جواز ليلى بيتابع، زي جواز أحمد", "From now on Layla's passport is followed, like Ahmed's"), "green"),
					],
				},
				"request": {
					"title": "KSA Ticket Request",
					"buttons": [button("approve", "Approve", True)],
					"blocks": [
						box(
							"warning",
							"Renew before the travel:",
							[
								(
									"short",
									filled(
										"The passport of {0} ends on {1}, {2} days after the travel. The exit and re-entry visa needs more than {3} days.",
										LAYLA, written(LAYLA_ENDS), str(LAYLA_LEFT), str(VISA_DAYS),
									),
									"renew", "Renew",
								),
							],
						),
						field("leaves", "Departure Date"),
						field("back", "Return Date"),
						table("travellers", ["Travellers", ""], [("t1", [AHMED, "Employee"]), ("t2", [LAYLA, "Child"])]),
						note("approved", ("الطلب اتعتمد", "The request is approved"), "green"),
					],
				},
				"count": {
					"title": ("النظام بيعدّ من يوم السفر", "The system counts from the travel"),
					"blocks": [
						bars(
							"days",
							[
								("trip", ("لحد الرجوع", "Until the return"), round(100 * AWAY / VISA_DAYS), (f"{AWAY} يوم", f"{AWAY} days")),
								("left", ("لحد ما جواز ليلى ينتهي", "Until Layla's passport ends"), round(100 * LAYLA_LEFT / VISA_DAYS), (f"{LAYLA_LEFT} يوم", f"{LAYLA_LEFT} days")),
								("visa", ("المطلوب للتأشيرة", "Needed for the visa"), 100, (f"أكتر من {VISA_DAYS} يوم", f"more than {VISA_DAYS} days")),
							],
						),
						note("from", (f"محتاجة جواز بينتهي {written(VISA_FROM)} أو بعده", f"She needs a passport that ends on {written(VISA_FROM)} or later"), "orange"),
					],
				},
				"renewal": {
					"title": "KSA Document Renewal",
					"buttons": [button("submit", SUBMIT, True)],
					"blocks": [
						field("employee", "Employee", AHMED),
						field("document", "Document", "Passport"),
						field("member", "For a Family Member", LAYLA),
						field("old", "Expired or Expires On", written(LAYLA_ENDS)),
						field("new", "New Expiry Date"),
						field("number", "Number"),
						note("done", ("التاريخ والرقم الجديد نزلوا قدام ليلى في ملف أحمد", "The new date and number are next to Layla on Ahmed's record"), "green"),
					],
				},
				"settings": {
					"title": "KSA HR Settings",
					"blocks": [
						table("alerts", ["Alert Before a Document Expires (Days, 0 = Do Not Follow It)", ""], [("a1", ["Passport", {"id": "alert", "value": str(PASSPORT_ALERT)}])]),
						field("after", "Passport Validity After the Travel (Days)", str(VISA_DAYS)),
					],
				},
			},
			steps=[
				step(
					"في ملف أحمد، جدول **Dependents**، اكتب **Passport Expiry** قدام ليلى واحفظ.",
					"On Ahmed's record, in the **Dependents** table, enter the **Passport Expiry** of Layla and save.",
					why=("مرة واحدة بس. ورقم الجواز تكتبه لما تفتح السطر، وبينزل لوحده في طلب التذكرة.", "Only once. The passport number goes in when you open the row, and the ticket request takes it from there."),
					screen="family", at="layla_ends", put={"layla_ends": written(LAYLA_ENDS)}, show=["followed"],
				),
				step(
					"أحمد بيكتب يوم السفر ويوم الرجوع، والصندوق بيظهر.",
					"Ahmed enters the departure and the return, and the box appears.",
					why=("الجواز سليم لبعد الرجوع، بس المشكلة قبل كده: التأشيرة نفسها مش هتطلع.", "The passport lasts beyond the return. The problem comes earlier: the visa itself will not be issued."),
					screen="request", put={"leaves": written(LEAVES), "back": written(BACK)}, show=["warning"],
				),
				step(
					f"عدّ من يوم السفر: جواز ليلى فاضل فيه {LAYLA_LEFT} يوم.",
					f"Count from the travel: Layla's passport has {LAYLA_LEFT} days left.",
					why=(
						f"يكفّي الرحلة، بس مايكفّيش التأشيرة: تأشيرة الخروج والعودة بتطلب أكتر من {VISA_DAYS} يوم.",
						f"Enough for the trip, and not for the visa: the exit and re-entry visa needs more than {VISA_DAYS} days.",
					),
					screen="count", show=["trip", "left", "visa", "from"],
				),
				step(
					"جددوا الجواز في السفارة وحدّثوه في أبشر؟ ارجع للطلب ودوس **Renew**.",
					"Renewed the passport at the embassy and updated it in Absher? Go back to the request and press **Renew**.",
					why=("ابدأ بدري: تجديد الجواز في السفارة ممكن ياخد أسابيع، مش زي الإقامة.", "Start early: unlike an Iqama, a passport can take the embassy weeks."),
					screen="request", at="renew",
				),
				step(
					"اكتب التاريخ الجديد ورقم الجواز الجديد، ودوس **Submit**.",
					"Enter the new date and the new passport number, and press **Submit**.",
					why=("الجواز الجديد رقمه بيتغير. والرقم القديم بيفضل محفوظ في التجديد.", "A new passport has a new number. The old number is kept on the renewal."),
					screen="renewal", at="new", put={"new": written(LAYLA_RENEWED), "number": "C7410258"}, hide=["submit"], show=["done"],
				),
				step(
					"الصندوق اختفى. وافق على الطلب.",
					"The box is gone. Approve the request.",
					why=("إقامة وجواز أحمد وليلى يكفوا الرحلة والتأشيرة.", "The Iqamas and the passports of Ahmed and Layla are enough for the trip and the visa."),
					screen="request", gone=["warning"], at="approve", hide=["approve"], show=["approved"],
				),
				step(
					f"رقم الـ {VISA_DAYS} مكتوب في **KSA HR Settings**، تاب **Insurance and Residency**، بعد **Show All Settings**.",
					f"The {VISA_DAYS} is in **KSA HR Settings**, **Insurance and Residency** tab, after **Show All Settings**.",
					why=(
						f"غيّره لو البلد اللي بيسافروا لها بتطلب أكتر، زي 180. والتنبيه العادي للجواز شغال برضو، قبل ما ينتهي بـ {PASSPORT_ALERT} يوم.",
						f"Raise it when the countries they go to ask for more, such as 180. The usual alert works too, {PASSPORT_ALERT} days before a passport ends.",
					),
					screen="settings", at="after", mark=["alert"],
				),
			],
			remember=[
				(f"سريان الجواز لحد الرجوع مش كفاية: لازم أكتر من {VISA_DAYS} يوم من يوم السفر", f"Lasting until the return is not enough: more than {VISA_DAYS} days from the travel"),
				("جوازات العائلة في جدول **Dependents**، وبيتابعوا زي الموظف", "The family's passports are in the **Dependents** table, and are followed like the employee's"),
				("ده تنبيه مش منع، بس التأشيرة هي اللي ممكن تقف", "It warns and does not stop you, but the visa may"),
			],
		),
	],
	"contract": [
		demo(
			("سجّل العقد الحالي لموظف قديم", "Record the current contract of an existing employee"),
			ask=(
				"خالد معاك من 2018 وعقده اتجدد 4 مرات. تسجّل كل العقود القديمة؟ لأ، الحالي بس.",
				"Khaled has been with you since 2018, and his contract was renewed 4 times. Do you enter all the old ones? No, only the current one.",
			),
			plan=[
				("تعرف مين لسه مالوش عقد على النظام", "See who has no contract in the system yet"),
				("تكتب الإقامة والتواريخ والراتب", "Enter the Iqama, the dates and the salary"),
				("تراجع اللي هيتغير قبل ما تعتمد", "Check what will change before you submit"),
			],
			screens={
				"report": {
					"title": "KSA Employment Contracts",
					"blocks": [
						field("show", "Show", "Ending Soon"),
						table("people", ["Employee", "Date of Joining"], [("khaled", [KHALED, "01-06-2018"], 1), ("ahmed", [AHMED, "01-03-2024"], 1)]),
					],
				},
				"employee": {
					"title": KHALED,
					"buttons": [button("contract", "Contract"), button("save", SAVE, True)],
					"blocks": [field("joined", "Date of Joining", "01-06-2018"), field("status", "Status", "Active")],
				},
				"contract": {
					"title": "KSA Employment Contract",
					"buttons": [button("submit", SUBMIT, True)],
					"blocks": [
						field("id", "National ID or Iqama Number"),
						field("iqama", "Iqama Expiry"),
						field("from", "From"),
						field("to", "To"),
						field("first", "First Contract Started On", "01-06-2018"),
						field("renewed", "Times Renewed", "0"),
						field("structure", "Salary Structure"),
						table(
							"amounts",
							["Item", "Monthly Amount", "Name on the Salary Slip"],
							[
								("basic", ["Basic Salary (Base)", {"id": "base", "value": "0"}, ("الأساسي", "Basic")]),
								("housing", [("السكن", "Housing"), {"id": "housing_amount", "value": "0"}, ("بدل سكن", "Housing allowance")]),
								("transport", [("النقل", "Transport"), {"id": "transport_amount", "value": "0"}, ("بدل نقل", "Transport allowance")]),
							],
							label="Salary Amounts",
						),
						field("policy", "Leave Policy"),
					],
				},
				"pay": {
					"title": "KSA Employment Contract",
					"blocks": [
						table("earnings", ["Earnings", ""], [("e1", [("الأساسي", "Basic"), "8,000"], 1), ("e2", [("السكن", "Housing"), "2,000"], 1), ("e3", [("النقل", "Transport"), "600"], 1), ("e4", ["Total Earnings", "10,600"], 1)]),
						table("deductions", ["Deductions", ""], [("d1", [("التأمينات", "GOSI"), "0"], 1)]),
						note("net", ("صافي الراتب 10,600", "Net salary 10,600"), "green"),
					],
				},
				"result": {
					"title": "What This Contract Changes",
					"buttons": [button("submit", SUBMIT, True)],
					"blocks": [
						table(
							"changes",
							["Item", "Now", "In the Contract"],
							[
								("c1", ["Contract End Date", "—", "31-05-2028"], 1),
								("c2", ["Salary", "—", "8,000 + 2,000 + 600"], 1),
								("c3", ["Annual Leave", ("30 يوم", "30 days"), "No change"], 1),
								("c4", ["Other Leaves", "—", "Labor Law Leaves (Men)"], 1),
							],
						),
						note("done", ("اتعمل تعيين الراتب وأرصدة الإجازات، واتحدّث ملف الموظف", "The salary and the leave balances are added, and the employee is updated"), "green"),
					],
				},
			},
			steps=[
				step(
					"افتح تقرير العقود واختار **Employees Without a Contract**.",
					"Open the contracts report and choose **Employees Without a Contract**.",
					why=("دي قايمة شغلك: كل ما تسجّل عقد، صاحبه بيخرج منها لحد ما تفضى.", "This is your to-do list: each contract you record takes a name off it, until it is empty."),
					screen="report", at="show", put={"show": "Employees Without a Contract"}, show=["khaled", "ahmed"],
				),
				step(
					"افتح خالد، راجع **Date of Joining**، ودوس **Contract**.",
					"Open Khaled, check **Date of Joining**, and press **Contract**.",
					why=("لازم يكون تاريخ التعيين الأصلي في 2018. الإجازات ومكافأة نهاية الخدمة بيتحسبوا منه، مش من العقد.", "It must be the original date in 2018. The leave and the end-of-service award are counted from it, not from the contract."),
					screen="employee", at="contract", mark=["joined"],
				),
				step(
					"راجع رقم الإقامة وتاريخ انتهائها.",
					"Check the Iqama number and its expiry date.",
					why=("بييجوا من ملفه. لو ناقصين اكتبهم هنا: بينزلوا في الملف، والتنبيهات بتشتغل عليهم. وللسعودي رقم الهوية بس.", "They come from his record. If they are missing, enter them here: they go to the record, and the alerts work on them. For a Saudi, only the ID number."),
					screen="contract", at="id", put={"id": "2xxxxxxxxx", "iqama": "01-06-2027"},
				),
				step(
					"اكتب بداية ونهاية العقد الحالي بس.",
					"Enter the start and end of the current contract only.",
					why=("العقود القديمة خلصت، وخدمته كلها محسوبة أصلاً من تاريخ التعيين.", "The old contracts are over, and all of his service is already counted from the date of joining."),
					at="from", put={"from": "01-06-2026", "to": "31-05-2028"},
				),
				step(
					"اكتب في **Times Renewed** العقد اتجدد كام مرة قبل كده.",
					"In **Times Renewed**, enter how often it was renewed so far.",
					why=("الرقم ده بيفرق للسعودي: 3 تجديدات أو 4 سنين، والعقد ممكن يبقى غير محدد المدة (المادة 55).", "It matters for a Saudi employee: after 3 renewals or 4 years the contract can become open-ended (Article 55)."),
					at="renewed", put={"renewed": "4"},
				),
				step(
					"اختار هيكل الراتب، واكتب المبالغ في الجدول.",
					"Choose the salary structure, and type the amounts in the table.",
					why=("العمود الأخير بيقولك كل مبلغ هينزل في القسيمة باسم إيه. والجدول بيجيب بس الخانات اللي معادلات الهيكل بتقراها.", "The last column says under which name each amount is on the slip. The table lists only what the formulas of the structure read."),
					at="structure", put={"structure": ("راتب شهري", "Monthly Pay"), "base": "8,000", "housing_amount": "2,000", "transport_amount": "600"},
				),
				step(
					"شوف الاستحقاقات والاستقطاعات والصافي.",
					"See the earnings, the deductions and the net salary.",
					why=("دي نفس حسبة كشف الراتب. وتأمينات خالد صفر، لأنه مقيم: الشركة هي اللي بتدفع عنه.", "This is the same sum as the salary slip. Khaled's GOSI is zero because he is a resident: the company pays for him."),
					screen="pay", show=["e1", "e2", "e3", "e4", "d1", "net"],
				),
				step(
					"راجع **Leave Policy**: المرضي والزواج والوفاة والحج.",
					"Check **Leave Policy**: sick leave, marriage, bereavement and Hajj.",
					why=("بتيجي جاهزة للرجال أو للنساء، لو ضفت الإجازات دي من تاب **Other Leaves** في الإعدادات. ورصيدها بيتجدد لوحده كل سنة.", "It is filled in, for men or for women, once you added these leaves on the **Other Leaves** tab of the settings. The balances are added again every year."),
					screen="contract", at="policy", put={"policy": "Labor Law Leaves (Men)"},
				),
				step(
					"راجع جدول «قبل وبعد».",
					"Check the table of before and after.",
					why=("لو سطر المفروض مايتغيرش ومكتوب قدامه رقم جديد، ارجع صلّحه دلوقتي. لسه مفيش حاجة اتسجلت.", "If a line should not change but shows a new value, go back and fix it now. Nothing has been recorded yet."),
					screen="result", show=["c1", "c2", "c3", "c4"],
				),
				step(
					"دوس **Submit**.",
					"Press **Submit**.",
					why=("بيعمل تعيين الراتب وأرصدة الإجازات ويحدّث ملف الموظف مرة واحدة، فمش محتاج تفتح شاشات تانية.", "It assigns the salary, adds the leave balances and updates the employee in one go, so there are no other screens to open."),
					at="submit", show=["done"], hide=["submit"],
				),
			],
			remember=[
				("العقد الحالي بس، والخدمة من تاريخ التعيين", "Only the current contract; the service counts from joining"),
				("خانة ناقصة في الجدول = مش مستخدمة في هيكل الراتب", "A missing row = the salary structure does not use it"),
				("راجع «قبل وبعد» قبل الاعتماد", "Check before and after, then submit"),
			],
		),
		demo(
			(f"كاتب أساسي {amount(BASE)} والصافي {amount(HOUSING + OTHER)} بس؟", f"A basic of {amount(BASE)}, and a net of only {amount(HOUSING + OTHER)}?"),
			ask=(
				f"كتبت لخالد أساسي {amount(BASE)} وسكن {amount(HOUSING)} وبدلات {amount(OTHER)}. ليه الصافي طالع {amount(HOUSING + OTHER)} بس؟",
				f"You typed a basic of {amount(BASE)}, a housing of {amount(HOUSING)} and other pay of {amount(OTHER)} for Khaled. Why is the net only {amount(HOUSING + OTHER)}?",
			),
			plan=[
				("تعرف أنهي مبلغ مش بيتصرف", "See which amount is not paid"),
				("تشوف مين هيتأثر، قبل أي تغيير", "See who is affected, before any change"),
				("تصلّحها بضغطة، والصافي يتظبط", "Correct it with one click, and the net is right"),
			],
			screens={
				"contract": {
					"title": "KSA Employment Contract",
					"blocks": [
						table(
							"amounts",
							["Item", "Monthly Amount", "Name on the Salary Slip"],
							[
								("a1", ["Basic Salary (Base)", amount(BASE), {"id": "paid", "value": "Not Paid"}]),
								("a2", [("السكن", "Housing"), amount(HOUSING), ("بدل سكن", "Housing allowance")]),
								("a3", ["Variable", amount(OTHER), ("بدلات أخرى", "Other pay")]),
							],
							label="Salary Amounts",
						),
						note("missing", (f"الراتب الأساسي {amount(BASE)} غير داخل في هذا الراتب", f"Basic Salary (Base) {amount(BASE)} is not in this salary"), "red"),
						inside("fix", filled("Pay It Through {0}", BASIC), True),
						table(
							"earnings",
							["Earnings", ""],
							[
								("e1", [BASIC, {"id": "basic", "value": "0"}], 1),
								("e2", [("بدل سكن", "Housing allowance"), amount(HOUSING)], 1),
								("e3", [("بدلات أخرى", "Other pay"), amount(OTHER)], 1),
								("e4", ["Net Salary", {"id": "net", "value": amount(HOUSING + OTHER)}], 1),
							],
						),
					],
				},
				"review": {
					"title": filled("Pay {0} Through {1}", "Basic Salary (Base)", BASIC),
					"buttons": [button("cancel", "Cancel"), button("correct", "Correct It", True)],
					"blocks": [
						table(
							"structures",
							["Salary Structures That Change", ""],
							[("s1", [("راتب شهري", "Monthly Pay"), "the one on this screen"]), ("s2", [("رواتب الفروع", "Branches"), "the same mistake"])],
						),
						table(
							"people",
							["Employee", "Now", "After the Correction"],
							[
								("p1", [KHALED, amount(HOUSING + OTHER), amount(BASE + HOUSING + OTHER)]),
								*((f"p{i}", [who, amount(more), amount(basic + more)]) for i, (who, basic, more) in enumerate(ALSO_SHORT, 2)),
							],
							label="Net Salary of a Full Month",
						),
						note("nothing", ("لسه مفيش حاجة اتغيرت", "Nothing has changed yet"), "orange"),
					],
				},
				"right": {
					"title": "KSA Employment Contract",
					"blocks": [
						table(
							"amounts",
							["Item", "Monthly Amount", "Name on the Salary Slip"],
							[
								("a1", ["Basic Salary (Base)", amount(BASE), {"id": "paid", "value": BASIC}]),
								("a2", [("السكن", "Housing"), amount(HOUSING), ("بدل سكن", "Housing allowance")]),
								("a3", ["Variable", amount(OTHER), ("بدلات أخرى", "Other pay")]),
							],
							label="Salary Amounts",
						),
						maths("sum", ("", amount(BASE), ("الأساسي", "basic")), ("+", amount(HOUSING), ("السكن", "housing")), ("+", amount(OTHER), ("البدلات", "other pay")), ("=", amount(BASE + HOUSING + OTHER), ("الصافي", "net"))),
						note("ready", ("قسيمة الراتب هتطلع بنفس الرقم", "The salary slip will show the same figure"), "green"),
					],
				},
			},
			steps=[
				step(
					"بص على عمود **Name on the Salary Slip**.",
					"Look at the column **Name on the Salary Slip**.",
					why=("**Not Paid** قدام الأساسي: المبلغ مكتوب في العقد، بس مفيش بند في هيكل الراتب بياخده.", "**Not Paid** next to the basic: the amount is in the contract, but no component of the salary structure takes it."),
					screen="contract", mark=["paid"], show=["missing"],
				),
				step(
					"شوف الاستحقاقات تحت: الأساسي صفر.",
					"See the earnings below: the basic is zero.",
					why=(
						f"بند الأساسي في الهيكل مبلغ ثابت قيمته صفر، ومابيبصش على اللي كتبته. لو اعتمدت كده، خالد هيقبض {amount(HOUSING + OTHER)} بدل {amount(BASE + HOUSING + OTHER)}.",
						f"The basic component is a fixed amount of zero, and never looks at what you typed. Submit it like this, and Khaled is paid {amount(HOUSING + OTHER)} instead of {amount(BASE + HOUSING + OTHER)}.",
					),
					show=["e1", "e2", "e3", "e4"], mark=["basic"],
				),
				step(
					"دوس الزرار اللي في الصندوق الأحمر.",
					"Press the button in the red box.",
					why=("مكتوب عليه اسم البند اللي المفروض يصرف المبلغ. الضغطة دي بتوريك اللي هيحصل بس، ومابتغيّرش حاجة.", "It carries the name of the component that should pay the amount. It only shows you what would happen."),
					at="fix",
				),
				step(
					"راجع **Salary Structures That Change**.",
					"Check **Salary Structures That Change**.",
					why=("هيكل خالد، ومعاه أي هيكل تاني فيه نفس الغلطة. هيكل مش عايزه يتغير؟ شيل العلامة.", "Khaled's structure, and any other with the same mistake. Untick one to leave it as it is."),
					screen="review", mark=["s1", "s2"], show=["nothing"],
				),
				step(
					"راجع صافي كل موظف: دلوقتي، وبعد التصحيح.",
					"Check the net of each employee: now, and after the correction.",
					why=(
						"التصحيح بيصرف لكل واحد الأساسي المكتوب له هو. رقم مش مظبوط؟ دوس **Cancel**، وصلّح راتبه الأول.",
						"Each one is paid the basic that is written for him or her. Is a figure wrong? Press **Cancel**, and correct that salary first.",
					),
					mark=["p1", "p2", "p3"],
				),
				step(
					"كله مظبوط؟ دوس **Correct It**.",
					"All good? Press **Correct It**.",
					why=("بيعدّل البند والهياكل اللي عليها علامة مرة واحدة، حتى المعتمد منها. والقسايم المعتمدة بتفضل زي ما هي.", "It corrects the component and the ticked structures at once, submitted ones too. Submitted salary slips stay as they are."),
					at="correct", hide=["nothing"],
				),
				step(
					"رجعت للعقد: الأساسي بقى له اسم في القسيمة، والصافي اتصلّح.",
					"You are back in the contract: the basic has a name on the slip now, and the net is right.",
					why=("ده نفس الرقم اللي هيطلع في قسيمة الراتب. دلوقتي اعتمد العقد.", "This is the figure the salary slip will show. Now submit the contract."),
					screen="right", mark=["paid"], show=["sum", "ready"],
				),
			],
			remember=[
				("**Not Paid** = المبلغ مكتوب، بس مش هيوصل للموظف", "**Not Paid** = typed, but it never reaches the employee"),
				("الزرار بيوريك الأول، ومابيغيّرش غير بعد **Correct It**", "The button shows you first, and changes only after **Correct It**"),
				("بص على الصافي قبل ما تعتمد أي عقد", "Look at the net salary before you submit any contract"),
			],
		),
	],
	"print": [
		demo(
			("من عرض العمل للعقد، من غير ما تكتب حاجة مرتين", "From the job offer to the contract, typing nothing twice"),
			ask=(
				"كريم نجح في المقابلة، واتفقتوا على الراتب. تكتب بياناته في العرض، وتاني في ملف الموظف، وتالت في العقد؟ لأ، مرة واحدة.",
				"Karim passed the interview, and you agreed on the salary. Do you type it all in the offer, again on the employee, and a third time in the contract? No, only once.",
			),
			plan=[
				("تكتب العرض وتراجع الصافي", "Write the offer, and check the net salary"),
				("تبعته مطبوع بالعربي والإنجليزي", "Send it, printed in Arabic and English"),
				("الموظف والعقد يتملوا منه", "The employee and the contract are filled from it"),
			],
			screens={
				"offer": {
					"title": "Job Offer",
					"buttons": [button("hire", "Create Employee", hidden=True), button("make", "Make the Contract", True, hidden=True), button("submit", SUBMIT, True)],
					"blocks": [
						field("candidate", "Applicant Name"),
						field("status", "Status", "Awaiting Response"),
						field("valid", "Offer Valid Till"),
						field("city", "City of Work"),
						field("nationality", "Nationality"),
						field("joined", "Date of Joining"),
						field("type", "Contract Type"),
						field("months", "Contract Length (Months)"),
						field("structure", "Salary Structure"),
						table(
							"amounts",
							["Item", "Monthly Amount"],
							[
								("basic", ["Basic Salary (Base)", {"id": "base", "value": "0"}]),
								("housing", [("السكن", "Housing"), {"id": "housing_amount", "value": "0"}]),
								("transport", [("النقل", "Transport"), {"id": "transport_amount", "value": "0"}]),
							],
							label="Salary Amounts",
						),
						maths(
							"net",
							("", amount(OFFERED[0]), ("الأساسي", "basic")), ("+", amount(OFFERED[1]), ("السكن", "housing")),
							("+", amount(OFFERED[2]), ("النقل", "transport")), ("=", amount(sum(OFFERED)), ("الصافي", "net")),
						),
					],
				},
				"paper": {
					"title": "Printed Offer",
					"buttons": [button("print", "Print", True)],
					"blocks": [
						paper(
							"sheet",
							("عرض عمل", "Job Offer"),
							[
								("p1", "العرض صالح حتى", "Valid Until", written(getdate(add_days(OFFER_DATE, VALID_DAYS))), 1),
								("p2", "اسم المرشح", "Candidate", "كريم · Karim", 1),
								("p3", "المسمى الوظيفي", "Job Title", "مهندس · Engineer", 1),
								("p4", "نوع العقد ومدته", "Contract Type and Length", "محدد المدة، سنة واحدة", 1),
								("p5", "إجمالي الأجر", "Total Wage", amount(sum(OFFERED)), 1),
								("p6", "توقيع المرشح", "Candidate's Signature", ""),
							],
						),
					],
				},
				"employee": {
					"title": KARIM,
					"buttons": [button("save", SAVE, True)],
					"blocks": [
						field("nationality", "Nationality", EGYPT),
						field("designation", "Designation", ENGINEER),
						field("joined", "Date of Joining", "01-04-2027"),
						field("gender", "Gender"),
						field("birth", "Date of Birth"),
					],
				},
				"contract": {
					"title": "KSA Employment Contract",
					"buttons": [button("submit", SUBMIT, True)],
					"blocks": [
						field("employee", "Employee", KARIM),
						field("offer", "Job Offer", (OFFER_NO, OFFER_NO)),
						field("from", "From", "01-04-2027"),
						field("to", "To", "31-03-2028"),
						table(
							"amounts",
							["Item", "Monthly Amount"],
							[
								("a1", ["Basic Salary (Base)", {"id": "base", "value": amount(OFFERED[0])}]),
								("a2", [("السكن", "Housing"), amount(OFFERED[1])]),
								("a3", [("النقل", "Transport"), amount(OFFERED[2])]),
							],
							label="Salary Amounts",
						),
						note("differs", (f"يختلف عن العرض المقبول {OFFER_NO} في: الراتب.", f"Not as in the accepted offer {OFFER_NO}: Salary."), "orange"),
					],
				},
			},
			steps=[
				step(
					"اعمل **Job Offer** جديد، واختار المرشح.",
					"Make a new **Job Offer**, and choose the applicant.",
					why=(
						f"صلاحية العرض ({VALID_DAYS} أيام) ومدينة العمل وقائمة العطل بييجوا جاهزين، وتقدر تغيّرهم.",
						f"The validity ({VALID_DAYS} days), the city and the holiday list are filled in, and you can change them.",
					),
					screen="offer", at="candidate",
					put={"candidate": KARIM, "valid": written(getdate(add_days(OFFER_DATE, VALID_DAYS))), "city": ("الرياض", "Riyadh")},
				),
				step(
					"اكتب الجنسية وتاريخ التعيين، ونوع العقد ومدته.",
					"Enter the nationality and the date of joining, and the type and length of the contract.",
					why=(
						"الجنسية بتحدد كلام الورقة. كريم مقيم، فالعرض بيقول إن رسوم الإقامة ورخصة العمل وتذكرة العودة على الشركة (المادة 40).",
						"The nationality decides what the paper says. Karim is a resident, so the offer says that the company pays the Iqama, the work permit and the return ticket (Article 40).",
					),
					at="nationality", put={"nationality": EGYPT, "joined": "01-04-2027", "type": "Fixed Term", "months": "12"},
				),
				step(
					"اختار هيكل الراتب، واكتب المبالغ.",
					"Choose the salary structure, and type the amounts.",
					why=(
						"ده نفس جدول العقد ونفس حسبة قسيمة الراتب. فالمرشح بيشوف الرقم اللي هيقبضه فعلاً.",
						"It is the table of the contract and the sum of the salary slip, so the candidate sees the figure that will really be paid.",
					),
					at="structure",
					put={
						"structure": ("راتب شهري", "Monthly Pay"), "base": amount(OFFERED[0]), "housing_amount": amount(OFFERED[1]),
						"transport_amount": amount(OFFERED[2]),
					},
					show=["net"],
				),
				step(
					"اعتمد العرض، واطبعه أو ابعته بالإيميل.",
					"Submit the offer, and print it or email it.",
					why=(
						"كل سطر بيتطبع عربي وإنجليزي. ولو خانة لسه فاضية، بتطلع نقط، والصندوق اللي فوق زرار الطباعة بيقولك عليها قبل ما تبعت.",
						"Every line prints in Arabic and English. What is still empty comes out as dots, and the box over the print button tells you before you send it.",
					),
					screen="paper", at="print", show=["p1", "p2", "p3", "p4", "p5"], mark=["p6_is"],
				),
				step(
					"رجع موقّع؟ ارفعه، وغيّر **Status** لـ **Accepted**.",
					"Is it back, signed? Attach it, and change **Status** to **Accepted**.",
					why=(
						"العقد بيبدأ من عرض مقبول بس. من غير الخطوة دي، الراتب والمدة مش هينزلوا في العقد.",
						"A contract starts only from an accepted offer. Without this step, the salary and the length do not reach the contract.",
					),
					screen="offer", at="status", put={"status": "Accepted"}, hide=["submit"], show=["hire"],
				),
				step(
					"دوس **Create Employee**، وكمّل النوع وتاريخ الميلاد.",
					"Press **Create Employee**, and add the gender and the date of birth.",
					why=(
						"الجنسية والوظيفة وتاريخ التعيين جم من العرض. الناقص بس هو اللي مابيتكتبش في عرض عمل.",
						"The nationality, the job and the date of joining came from the offer. Only what nobody writes in an offer is missing.",
					),
					screen="employee", at="gender", put={"gender": ("ذكر", "Male"), "birth": "14-05-1996"},
				),
				step(
					"ارجع للعرض، ودوس **Make the Contract**.",
					"Go back to the offer, and press **Make the Contract**.",
					why=(
						"العقد بيتفتح بالراتب والمدة وفترة التجربة والتذاكر اللي في العرض.",
						"The contract opens with the salary, the length, the probation and the tickets of the offer.",
					),
					screen="offer", mark=["make"], hide=["hire"], show=["make"],
				),
				step(
					"راجع العقد. لو غيّرت رقم عن اللي في العرض، بيقولك.",
					"Check the contract. If you change a figure from the offer, it tells you.",
					why=(
						"مسموح تغيّر. بس كريم وقّع على رقم تاني، فالتنبيه موجود عشان الفرق مايبقاش غلطة كتابة.",
						"You may change it. But Karim signed for another figure, so the note is there in case the difference is a typing mistake.",
					),
					screen="contract", at="base", put={"base": amount(OFFERED[0] - 500)}, show=["differs"],
				),
			],
			remember=[
				("العرض بيتكتب مرة، والموظف والعقد بيتملوا منه", "Write the offer once; the employee and the contract are filled from it"),
				("شروط العرض بتنزل في العقد لما يبقى **Accepted**", "The terms reach the contract once the offer is **Accepted**"),
				("العرض مش عقد: لازم بعده عقد يتوقّع", "An offer is not a contract: a contract is still signed after it"),
			],
		),
		demo(
			("اطبع العقد، ووقّعه، ووثّقه", "Print the contract, sign it and document it"),
			ask=(
				"عقد خالد متسجل على النظام. تطبعه إزاي، وإنت متأكد إن مفيش خانة هتطلع فاضية؟",
				"Khaled's contract is in the system. How do you print it, sure that no line comes out empty?",
			),
			plan=[
				("تعرف إيه الناقص على الورقة", "See what the paper still needs"),
				("تكمّله مرة واحدة، في مكانه", "Complete it once, in its own place"),
				("تطبع نسختين، وتوقّعوا، وترفع، وتوثّق", "Print two copies, sign, attach and document"),
			],
			screens={
				"contract": {
					"title": "KSA Employment Contract",
					"blocks": [
						note("empty", ("بيانات ما زالت فارغة على الورقة: 4", "Still empty on the paper: 4"), "orange"),
						table(
							"needs",
							["Printed Contract", ""],
							[
								("n1", ["Employee", ("الجنسية، العنوان الوطني المختصر", "Nationality, Short National Address")], 1),
								("n2", ["Designation", ("الاسم باللغة الأخرى", "Name in the Other Language")], 1),
								("n3", ["Company", ("الرقم الوطني الموحد", "Unified National Number")], 1),
							],
						),
						inside("fill", "Fill In", True),
					],
				},
				"window": {
					"title": "Fill In",
					"buttons": [button("save", SAVE, True)],
					"blocks": [
						field("nationality", "Nationality"),
						field("address", "Short National Address"),
						field("job", "Name in the Other Language"),
						field("unified", "Unified National Number"),
					],
				},
				"ready": {
					"title": "KSA Employment Contract",
					"buttons": [button("submit", SUBMIT, True)],
					"blocks": [
						field("employee", "Employee", KHALED),
						field("structure", "Salary Structure", ("راتب شهري", "Monthly Pay")),
						note("full", ("لا ينقص العقد المطبوع شيء.", "Nothing is missing on the printed contract."), "green"),
						field("copy", "Signed Copy"),
						field("qiwa", "Contract Number"),
					],
				},
				"after": {
					"title": "KSA Employment Contract",
					"blocks": [
						field("employee", "Employee", KHALED),
						field("structure", "Salary Structure", ("راتب شهري", "Monthly Pay")),
						note("signed", ("النسخة الموقعة مرفقة، لذلك يبقى المطبوع كما وُقّع.", "The signed copy is attached, so what is printed on it stays as it was signed."), "green"),
						field("copy", "Signed Copy"),
						field("qiwa", "Contract Number"),
					],
				},
				"paper": {
					"title": "Printed Contract",
					"buttons": [button("print", "Print", True)],
					"blocks": [
						paper(
							"sheet",
							("عقد عمل محدد المدة", "Fixed-term Employment Contract"),
							[
								("p1", "اسم المنشأة", "Establishment Name", "شركة الواحة · Alwaha", 1),
								("p2", "الرقم الوطني الموحد", "Unified National No.", "7001234567", 1),
								("p3", "اسم العامل", "Employee Name", "خالد · Khaled", 1),
								("p4", "الجنسية", "Nationality", "مصر · Egypt", 1),
								("p5", "إجمالي الأجر", "Total Wage", "10,600", 1),
								("p6", "رسوم الإقامة وتذكرة العودة", "Iqama Fees and Return Ticket", "على الطرف الأول · The First Party", 1),
								("p7", "توقيع الطرف الأول", "First Party's Signature", ""),
								("p8", "توقيع الطرف الثاني", "Second Party's Signature", ""),
							],
						),
					],
				},
			},
			steps=[
				step(
					"افتح العقد، وانزل لقسم **Printed Contract**.",
					"Open the contract, and go down to **Printed Contract**.",
					why=(
						"الصندوق بيعدّ الخانات اللي هتطلع نقط على الورقة، وبيقولك كل واحدة تبع مين: الموظف، ولا الوظيفة، ولا الشركة.",
						"The box counts the lines that would print as dots, and says where each one belongs: the employee, the job or the company.",
					),
					screen="contract", show=["empty", "n1", "n2", "n3"],
				),
				step(
					"دوس **Fill In**.",
					"Press **Fill In**.",
					why=(
						"بيجمعلك كل الناقص في شباك واحد، بدل ما تفتح ملف الموظف والوظيفة والإعدادات واحد واحد.",
						"It puts everything that is missing in one window, so you don't open the employee, the job and the settings one by one.",
					),
					at="fill",
				),
				step(
					"اكتب الناقص واحفظ.",
					"Write what is missing, and save.",
					why=(
						"كل خانة بتروح لمكانها: الجنسية لملف خالد، والرقم الموحد لإعدادات الشركة. فعقد أحمد بعده مش هيسألك عن الشركة تاني.",
						"Each value goes to its own place: the nationality to Khaled's record, the unified number to the company settings. So Ahmed's contract, the next one, won't ask about the company again.",
					),
					screen="window", at="save",
					put={"nationality": EGYPT, "address": ("RRRD2929",) * 2, "job": ("Engineer",) * 2, "unified": "7001234567"},
				),
				step(
					"الصندوق بقى أخضر. دلوقتي اعتمد العقد.",
					"The box is green now. Submit the contract.",
					why=(
						"تقدر تطبع المسودة عشان تراجعها، بس مكتوب عليها إنها مش للتوقيع. نسخة التوقيع بتتطبع بعد الاعتماد.",
						"You can print a draft to review it, but it says that it is not for signing. The one to sign is printed after submitting.",
					),
					screen="ready", at="submit", hide=["submit"], show=["full"],
				),
				step(
					"دوس **Print**، وشوف الورقة: عربي وإنجليزي جنب بعض.",
					"Press **Print**, and see the paper: Arabic and English, side by side.",
					why=(
						"نفس بنود نموذج وزارة الموارد البشرية. والكلام بيمشي مع العقد: خالد مقيم، فرسوم إقامته وتذكرة عودته على الشركة (المادة 40).",
						"It has the clauses of the form of the Ministry of Human Resources, and the words follow the contract: Khaled is a resident, so the company pays the Iqama and the return ticket (Article 40).",
					),
					screen="paper", at="print", show=["p1", "p2", "p3", "p4", "p5", "p6"],
				),
				step(
					"اطبع نسختين، والطرفين يوقّعوا على الاتنين.",
					"Print two copies, and both sides sign both of them.",
					why=(
						"كل طرف بياخد نسخة (المادة 51). وتحت كل صفحة رقمها ومكان توقيع مختصر للطرفين، عشان ماحدش يبدّل صفحة بعد كده.",
						"Each side keeps one (Article 51). At the foot of every page are its number and a place for the initials of both sides, so nobody can swap a page later.",
					),
					put={"p7_is": ("✓ الشركة", "✓ The company"), "p8_is": ("✓ خالد", "✓ Khaled")},
				),
				step(
					"صوّر نسخة موقّعة، وارفعها في **Signed Copy**.",
					"Scan a signed copy, and attach it in **Signed Copy**.",
					why=(
						"من ساعتها اللي اتطبع مش بيتغير، فاللي على النظام هو اللي اتوقّع عليه. عايز تغيّر شرط بعدها؟ **Change Terms** بيعمل ملحق يتوقّع لوحده.",
						"From then on what was printed can't change, so the system holds what was signed. To change a term later, **Change Terms** makes an amendment that is signed by itself.",
					),
					screen="after", at="copy", put={"copy": ("عقد خالد موقّع.pdf", "Khaled signed.pdf")}, show=["signed"],
				),
				step(
					"وثّق العقد على قوى، واكتب رقمه في **Contract Number**.",
					"Document the contract on Qiwa, and write its number in **Contract Number**.",
					why=(
						"الورقة الموقّعة مش بديل عن التوثيق. ولو طبعت العقد تاني، الرقم هيبقى عليه.",
						"The signed paper does not replace documenting it. If you print the contract again, the number is on it.",
					),
					at="qiwa", put={"qiwa": "10203040"},
				),
			],
			remember=[
				("صندوق أخضر = مفيش خانة فاضية على الورقة", "A green box = nothing is empty on the paper"),
				("بيانات الشركة بتتكتب مرة واحدة لكل العقود", "The company is written once, for all the contracts"),
				("نسختين موقّعين، وبعدهم التوثيق على قوى", "Two signed copies, and then Qiwa"),
			],
		),
		demo(
			("عقد بيتجدد لوحده: آخر يوم تقول فيه لأ", "A contract that renews by itself: the last day to say no"),
			ask=(
				"عقد نورة بيخلص 31-12-2027، ومكتوب فيه إنه بيتجدد لوحده. لو مش ناوي تجدد، تستنى لحد ديسمبر؟ لأ، هيكون فات الوقت.",
				"Noura's contract ends on 31-12-2027, and it renews by itself. If you don't want to renew, can you wait until December? No, it would be too late.",
			),
			plan=[
				("تعلّم إن العقد بيتجدد لوحده", "Tick that the contract renews by itself"),
				("تعرف آخر يوم للرفض", "Learn the last day to refuse"),
				("تسجّل المدة الجديدة لما يتجدد", "Record the new term when it renews"),
			],
			screens={
				"contract": {
					"title": "KSA Employment Contract",
					"buttons": [button("renew", "Renew", True, hidden=True)],
					"blocks": [
						field("employee", "Employee", NOURA),
						field("type", "Contract Type", "Fixed Term"),
						field("from", "From", "01-01-2027"),
						field("to", "To", written(RENEWS_ON)),
						tick("renews", "Renews by Itself"),
						field("notice", "Notice Before It Renews (Days)"),
						note("begun", ("تجدد عقد نورة تلقائياً في 01-01-2028. اضغط «تجديد» في العقد لتسجيل المدة الجديدة.", "The contract of Noura renewed by itself on 01-01-2028. Press Renew on it to write down the new term."), "blue"),
					],
				},
				"dates": {
					"title": NOURA,
					"blocks": [
						line(
							"year",
							[
								("t1", 12, written(getdate(add_days(REFUSE_BY, -DECIDE_DAYS))), ("تنبيه ليك", "An alert to you")),
								("t2", 48, written(REFUSE_BY), ("آخر يوم للرفض", "The last day to refuse")),
								("t3", 86, written(RENEWS_ON), ("نهاية العقد", "The end of the contract")),
							],
						),
						maths("days", ("", written(RENEWS_ON), ("النهاية", "the end")), ("−", str(NOTICE), ("يوم", "days")), ("=", written(REFUSE_BY), ("آخر يوم للرفض", "last day to refuse"))),
					],
				},
			},
			steps=[
				step(
					"في عقد محدد المدة، علّم **Renews by Itself**.",
					"In a fixed-term contract, tick **Renews by Itself**.",
					why=(
						f"البند بيتطبع في العقد: يتجدد لنفس المدة، إلا لو طرف رفض كتابةً وفي وقته. و{NOTICE} يوم هي المهلة، وبتتطبع هي كمان.",
						f"The clause is printed in the contract: it renews for the same period, unless one side refuses in writing and in time. The {NOTICE} days are how early that is, and they are printed too.",
					),
					screen="contract", at="renews", put={"renews": 1, "notice": str(NOTICE)},
				),
				step(
					"احسب آخر يوم للرفض.",
					"Work out the last day to refuse.",
					why=(
						f"نهاية العقد ناقص {NOTICE} يوم. بعد اليوم ده العقد هيتجدد، حتى لو ماكنتش عايز.",
						f"It is the end of the contract less {NOTICE} days. After that day the contract renews, even if you don't want it.",
					),
					screen="dates", show=["t2", "t3", "days"],
				),
				step(
					"مش لازم تفتكره: النظام بينبّهك قبله.",
					"You don't have to remember it: the system alerts you before it.",
					why=(
						f"التنبيه بيوصل قبل آخر يوم للرفض بـ {DECIDE_DAYS} يوم. مش عايز تجدد؟ بلّغ نورة كتابةً في الوقت ده.",
						f"The alert comes {DECIDE_DAYS} days before the last day to refuse. If you don't want to renew, tell Noura in writing in that time.",
					),
					show=["t1"], mark=["t2"],
				),
				step(
					"اتجدد؟ دوس **Renew** على العقد.",
					"Did it renew? Press **Renew** on the contract.",
					why=(
						"بيوصلك تنبيه إن المدة الجديدة بدأت. و**Renew** بيسجّلها، وبيعدّ التجديدات. الراتب والإجازات ماشيين طول الوقت.",
						"An alert tells you that the new term began. **Renew** records it and counts the renewals. The salary and the leave go on all the time.",
					),
					screen="contract", show=["begun", "renew"], mark=["renew"],
				),
			],
			remember=[
				("مش عايز تجدد؟ بلّغ كتابةً قبل آخر يوم للرفض", "Don't want to renew? Say so in writing before the last day to refuse"),
				("سعودي: بعد 3 تجديدات أو 4 سنين، العقد بيبقى غير محدد المدة (المادة 55)", "A Saudi: after 3 renewals or 4 years, the contract becomes open-ended (Article 55)"),
				("غير السعودي: عقده بيفضل محدد المدة (المادة 37)", "A non-Saudi: the contract stays fixed-term (Article 37)"),
			],
		),
	],
	"salary": [
		demo(
			("راتب قبل الإجازة: 9,000 وإجازة شهر", "Salary before a leave: 9,000 and a month off"),
			ask=(
				"خالد راتبه 9,000، ومسافر من 15 نوفمبر لـ 15 ديسمبر. ياخد كام قبل ما يسافر، وكام لما يرجع؟",
				"Khaled earns 9,000 and is away from 15 November to 15 December. How much before the trip, and how much when he is back?",
			),
			plan=[
				("أنهي رواتب بتقع وهو مسافر", "Which paydays fall during the trip"),
				("تتصرف إزاي من غير صرف مرتين", "How to pay without paying twice"),
				("الحسبة بالأرقام", "The sums"),
			],
			screens={
				"leave": {
					"title": "Leave Application",
					"buttons": [button("pay", "Pay Salary in Advance", True)],
					"blocks": [
						field("status", "Status", "Approved", flat=True),
						line(
							"trip",
							[
								("go", 23, "15-11", ("بداية الإجازة", "Leave starts")),
								("payday", 48, "30-11", ("يوم الرواتب", "Payday")),
								("back", 73, "15-12", ("رجع الشغل", "Back at work")),
							],
						),
					],
				},
				"pay": {
					"title": "Pay Salary in Advance",
					"blocks": [
						table(
							"months",
							["Salary Month", "What to Pay Early", ("المبلغ", "Amount")],
							[
								("nov", [("نوفمبر", "November"), "Whole Month", "9,000"], 1),
								("dec", [("ديسمبر", "December"), "Leave Days Only", "4,200"], 1),
							],
						),
						maths("day", ("", "9,000", ("الراتب", "salary")), ("÷", "30", ("يوم", "days")), ("=", "300", ("أجر اليوم", "a day"))),
						maths("days", ("", "300", ("أجر اليوم", "a day")), ("×", "14", ("يوم إجازة في ديسمبر", "leave days in December")), ("=", "4,200", ("يتصرفوا بدري", "paid early"))),
					],
				},
				"paid": {
					"title": ("خالد استلم إيه وإمتى", "What Khaled gets, and when"),
					"blocks": [
						bars("paid", [("before", ("قبل السفر", "Before the trip"), 100, "9,000 + 4,200 = 13,200"), ("later", ("مع رواتب ديسمبر", "With December's payroll"), 36, "9,000 − 4,200 = 4,800")]),
						note("total", ("المجموع 18,000: راتب شهرين بالظبط", "18,000 in all: exactly two months"), "green"),
					],
				},
			},
			steps=[
				step(
					"بص على التواريخ: يوم رواتب نوفمبر جه وهو مسافر.",
					"Look at the dates: November's payday falls while he is away.",
					why=("عشان كده نوفمبر كله بيتصرف بدري. أما رواتب ديسمبر فهو راجع قبلها، فبياخد منها أيام الإجازة بس.", "So all of November is paid early. He is back before December's payday, so only its leave days are paid early."),
					screen="leave", show=["go", "payday", "back"],
				),
				step(
					"من الإجازة المعتمدة، دوس **Pay Salary in Advance**.",
					"In the approved leave, press **Pay Salary in Advance**.",
					why=("الزرار بيظهر بعد ما الإجازة تتعتمد، فمفيش صرف على إجازة لسه مستنية.", "The button appears once the leave is approved, so nothing is paid for a leave still waiting."),
					at="pay",
				),
				step(
					"النظام بيقترح لكل شهر يتصرف منه إيه.",
					"The system suggests what to pay for each month.",
					why=("أجر اليوم = 9,000 ÷ 30 = 300. والإجازة في ديسمبر من 1 لـ 14، يبقى 14 يوم.", "A day is 9,000 ÷ 30 = 300. The leave in December runs from the 1st to the 14th: 14 days."),
					screen="pay", show=["nov", "dec", "day", "days"],
				),
				step(
					"قبل السفر بياخد 13,200.",
					"Before the trip he gets 13,200.",
					why=("راتب نوفمبر كامل، وعليه الـ 14 يوم بتوع ديسمبر.", "All of November, plus the 14 days of December."),
					screen="paid", show=["before"],
				),
				step(
					"ومع رواتب ديسمبر بياخد 4,800.",
					"With December's payroll he gets 4,800.",
					why=("الـ 4,200 اللي اتصرفت بدري بتتخصم لوحدها من كشف راتب ديسمبر.", "The 4,200 paid early is taken off December's salary slip by itself."),
					show=["later"],
				),
				step(
					"13,200 + 4,800 = 18,000.",
					"13,200 + 4,800 = 18,000.",
					why=("يعني راتب شهرين من غير زيادة ولا نقص. الصرف المقدم بيغيّر الميعاد بس.", "That is two months, no more and no less. Paying early only changes the date."),
					show=["total"],
				),
			],
			remember=[
				("شهر كامل لو يوم الراتب جه وهو مسافر", "A whole month if its payday falls during the trip"),
				("أيام الإجازة بس لو راجع قبل يوم الراتب", "Only the leave days if he is back before payday"),
				("مسير الرواتب بيخصم المدفوع لوحده، فمفيش صرف مرتين", "Payroll takes the early part off by itself, so nothing is paid twice"),
			],
		),
		demo(
			("الراتب طالع صفر، أو النظام رافض يصرف", "The salary is zero, or the system refuses to pay"),
			ask=(
				"إجازة فهد اتعتمدت، ودوست على صرف الراتب مقدماً، فالنظام قال مفيش راتب متسجل. ليه؟ وأعمل إيه؟",
				"Fahd's leave is approved, but paying his salary in advance says that no salary is entered. Why, and what do I do?",
			),
			plan=[
				("النظام بيقرا الراتب منين", "Where the system reads the salary from"),
				("تسجله من العقد", "Enter it from the contract"),
				("حساب الرواتب المستحقة ونوعه، مرة واحدة للشركة", "The payroll payable account and its type, once for the company"),
			],
			screens={
				"leave": {
					"title": "Leave Application",
					"buttons": [button("pay", "Pay Salary in Advance", True)],
					"blocks": [
						field("who", "Employee", FAHD, flat=True),
						field("status", "Status", "Approved", flat=True),
						box(
							"message",
							"Pay Salary in Advance",
							[("none", filled("No salary is entered for {0} on {1}, so there is nothing to pay.", FAHD, written(NO_SALARY_FROM)), "open", "KSA Employment Contract")],
						),
						table("months", ["Salary Month", "What to Pay Early", ("قبل الخصومات", "Before deductions")], [("june", [("يونيو", "June"), "Whole Month", amount(sum((BASE, HOUSING, OTHER)))], 1)]),
					],
				},
				"contract": {
					"title": "KSA Employment Contract",
					"buttons": [button("change", "Change Terms"), button("submit", SUBMIT, True, hidden=True)],
					"blocks": [
						field("from", "From"),
						field("structure", "Salary Structure"),
						field("base", "Basic Salary (Base)"),
						table("amounts", ["Salary Amounts", ("المبلغ", "Amount")], [("housing", [("بدل سكن", "Housing"), amount(HOUSING)], 1), ("other", [("بدلات أخرى", "Other allowances"), amount(OTHER)], 1)]),
						note("made", ("العقد عمل Salary Structure Assignment لوحده", "The contract made the Salary Structure Assignment by itself"), "green"),
					],
				},
				"company": {
					"title": "Company",
					"buttons": [button("save", SAVE, True)],
					"blocks": [field("payable", "Default Payroll Payable Account")],
				},
				"account": {
					"title": "Account",
					"buttons": [button("save_type", SAVE, True)],
					"blocks": [
						field("name", "Account Name", PAYABLE, flat=True),
						field("type", "Account Type"),
						note("party", ("القيد اليدوي على الحساب ده هيطلب طرف، زي الموظف", "A manual entry on this account will ask for a party, such as the employee"), "orange"),
					],
				},
			},
			steps=[
				step(
					"دوس **Pay Salary in Advance**، واقرا الرسالة.",
					"Press **Pay Salary in Advance**, and read the message.",
					why=("عقد فهد اتعمل للتذاكر بس، من غير راتب. فأجر اليوم = صفر ÷ 30 = صفر، ومفيش حاجة تتصرف.", "Fahd's contract was made for the tickets only, with no salary. A day is worth zero ÷ 30 = zero, so there is nothing to pay."),
					screen="leave", at="pay", show=["message"],
				),
				step(
					"افتح العقد من الرسالة، ودوس **Change Terms**.",
					"Open the contract from the message, and press **Change Terms**.",
					why=("العقد القديم بيفضل زي ما هو في السجل، والجديد بيكمّل عليه من التاريخ اللي تختاره.", "The old contract stays on record as it was, and the new one follows it from the date you choose."),
					screen="contract", at="change", put={"from": written(NO_SALARY_FROM)}, show=["submit"], hide=["change"],
				),
				step(
					"اختار هيكل الراتب واكتب المبالغ، ودوس **Submit**.",
					"Choose the salary structure, type the amounts and press **Submit**.",
					why=("التاريخ لازم يكون أول الشهر اللي هتصرفه أو قبله. والعقد هو اللي بيسجل الراتب للموظف.", "The date has to be the first day of the month you pay, or earlier. The contract enters the salary for the employee."),
					at="submit", put={"structure": ("أساسي وسكن وبدلات", "Basic, housing and allowances"), "base": amount(BASE)}, show=["housing", "other", "made"], hide=["submit"],
				),
				step(
					"مرة واحدة للشركة: اختار حساب الرواتب المستحقة.",
					"Once for the company: choose the payroll payable account.",
					why=("راتب الشهر بيتقيد عليه لحد ما يتدفع. ومن غيره مسير الرواتب مش هيتعمل.", "The salary of the month is booked there until it is paid. Without it no payroll can be made."),
					screen="company", at="payable", put={"payable": PAYABLE},
				),
				step(
					"افتح الحساب نفسه. على HRMS 16 لازم **Account Type** يكون **Payable**.",
					"Open the account itself. On HRMS 16 its **Account Type** has to be **Payable**.",
					why=("من غيره HRMS 16 بيرفض يعتمد المسير. أما HRMS 15 فعكسه: سيب الخانة فاضية. واختار حساب محدش بيعمل عليه قيود يدوية.", "Without it HRMS 16 refuses to submit the payroll. HRMS 15 is the opposite: leave the field empty. And choose an account that nobody uses in manual entries."),
					screen="account", at="type", put={"type": "Payable"}, show=["party"],
				),
				step(
					"ارجع للإجازة ودوس الزرار تاني.",
					"Go back to the leave and press the button again.",
					why=("4,000 + 1,000 + 500 = 5,500. ولو اختيار لسه مش هينفع، هتلاقي السبب مكتوب تحته.", "4,000 + 1,000 + 500 = 5,500. If a choice still isn't possible, the reason is written under it."),
					screen="leave", at="pay", show=["june"], hide=["message"],
				),
			],
			remember=[
				("صفر معناه: الراتب مش متسجل، مش إن الحساب غلط", "Zero means that the salary isn't entered, not that the sum is wrong"),
				("الراتب بيتسجل من العقد: Change Terms وبعدها Submit", "The salary is entered from the contract: Change Terms, then Submit"),
				("حساب الرواتب المستحقة ونوعه مرة واحدة للشركة، و**Flow Chart** بيقولك لو نوعه غلط", "The payroll payable account and its type are set once for the company, and the **Flow Chart** says if the type is wrong"),
			],
		),
	],
	"leaving": [
		demo(
			("مكافأة نهاية الخدمة: 7 سنين وأجر 10,000", "End-of-service award: 7 years and a wage of 10,000"),
			ask=(
				"موظف كمّل 7 سنين وأجره 10,000. لو مشي النهارده ياخد كام؟ ولو استقال هو؟",
				"An employee has 7 years of service and a wage of 10,000. How much if they leave today? And if they resign?",
			),
			plan=[
				("المكافأة على شريحتين", "The award in two parts"),
				("الاستقالة بتفرق إمتى", "When a resignation matters"),
				("يعني إيه مخصص شهري", "What a monthly provision is"),
			],
			screens={
				"award": {
					"title": ("مكافأة نهاية الخدمة", "End-of-service award"),
					"blocks": [
						maths("half", ("", "5", ("سنين", "years")), ("×", "5,000", ("نص شهر", "half a month")), ("=", "25,000", ("أول 5 سنين", "the first 5 years"))),
						maths("full", ("", "2", ("سنة", "years")), ("×", "10,000", ("شهر كامل", "a full month")), ("=", "20,000", ("اللي بعدهم", "the years after"))),
						bars("years", [("all", ("المكافأة كاملة", "The full award"), 100, "45,000"), ("resigned", ("لو استقال بعد 7 سنين", "After a resignation at 7 years"), 67, "30,000")]),
					],
				},
				"provision": {
					"title": "EOSB Provision",
					"blocks": [
						table(
							"booked",
							[("المستحق لحد", "Due up to"), ("المبلغ", "Amount"), ("القيد", "Entry")],
							[("m1", [("آخر مايو", "End of May"), "45,000", "—"], 1), ("m2", [("آخر يونيو", "End of June"), "45,833.33", "833.33"], 1)],
						),
						maths("monthly", ("", "10,000", ("شهر عن كل سنة", "a month for each year")), ("÷", "12", ("شهر", "months")), ("=", "833.33", ("قيد الشهر", "this month's entry"))),
					],
				},
			},
			steps=[
				step(
					"أول 5 سنين: نص شهر عن كل سنة.",
					"The first 5 years: half a month for each year.",
					why=("نص الـ 10,000 هو 5,000، في 5 سنين = 25,000. دي المادة 84.", "Half of 10,000 is 5,000, times 5 years = 25,000. This is Article 84."),
					screen="award", show=["half"],
				),
				step(
					"اللي بعدهم: شهر كامل عن كل سنة.",
					"After them: a full month for each year.",
					why=("فاضل سنتين، في 10,000 = 20,000. ولو فيه كسر سنة، بيتحسب بنسبته.", "2 years are left, times 10,000 = 20,000. A part of a year counts by its share."),
					show=["full"],
				),
				step(
					"المجموع 45,000.",
					"45,000 in all.",
					why=("الأجر هنا هو الأساسي ومعاه البنود اللي اخترتها في **Gratuity Rule**، زي السكن والنقل.", "The wage is the basic salary plus the earnings you chose in the **Gratuity Rule**, such as housing and transport."),
					show=["all"],
				),
				step(
					"لو هو اللي استقال: التلتين بس، 30,000.",
					"If they resign: two thirds only, 30,000.",
					why=("المادة 85: من سنتين لـ 5 سنين التلت، وأكتر من 5 وأقل من 10 التلتين، ومن 10 كاملة. النظام بيطبّقها لو اخترت **By the Reason for Leaving**.", "Article 85: a third from 2 to 5 years, two thirds above 5 and below 10, and all from 10. The system applies it if you choose **By the Reason for Leaving**."),
					show=["resigned"],
				),
				step(
					"كل شهر، **EOSB Provision** بيقيّد الزيادة بس.",
					"Every month, **EOSB Provision** books only the increase.",
					why=("المخصص فلوس بتتسجل على الشركة شهر بشهر، عشان ماتتفاجئش بـ 45,000 مرة واحدة يوم ما يمشي.", "A provision records the cost month by month, so 45,000 is no surprise on the day they leave."),
					screen="provision", show=["m1", "m2", "monthly"],
				),
			],
			remember=[
				("نص شهر لأول 5 سنين، وشهر لكل سنة بعدهم", "Half a month for the first 5 years, a month for each one after"),
				("الاستقالة ممكن تقلل المكافأة. وإنهاء الشركة للعقد مابيقللهاش، إلا في حالات المادة 80", "A resignation can lower the award. Ending by the company does not, except in the cases of Article 80"),
				("المخصص بيتقيّد كل شهر، والمكافأة بتتصرف وقت الخروج", "The provision is booked monthly, the award is paid on leaving"),
			],
		),
		demo(
			("تصفية حساب الموظف: السلفة والعهدة والصافي", "Settling the employee's account: advance, custody and net"),
			ask=(
				"فهد استقال بعد 7 سنين، ومكافأته 30,000. بس عليه سلفة وعهدة. ياخد كام فعلاً؟",
				"Fahd resigned after 7 years, with an award of 30,000. But an advance and a custody are still on Fahd's name. What is really paid?",
			),
			plan=[
				("أرصدة الموظف بتظهر لوحدها", "The balances show by themselves"),
				("هتسوّي كام من كل رصيد", "How much of each one to settle"),
				("الصرف: Payment Entry أو مع الراتب", "Paying it: a Payment Entry, or with the salary"),
			],
			screens={
				"gratuity": {
					"title": "Gratuity",
					"buttons": [button("submit", SUBMIT, True, hidden=True), button("pay", "Create Payment Entry", True, hidden=True)],
					"blocks": [
						field("who", "Employee", FAHD, flat=True),
						field("reason", "Reason for Leaving"),
						field("due", "Award to Pay"),
						table(
							"account",
							["Account", "Owed", "Current Balance", "Settle Now"],
							[
								("advance", [("سلف الموظفين", "Employee advances"), "By the Employee", amount(OWES["advance"]), {"id": "take1", "value": "0"}], 1),
								("custody", [("عهد الموظفين", "Employee custody"), "By the Employee", amount(OWES["custody"]), {"id": "take2", "value": "0"}], 1),
							],
						),
						maths(
							"net",
							("", amount(RESIGNED), ("المكافأة", "the award")),
							("−", amount(OWES["advance"]), ("السلفة", "the advance")),
							("−", amount(OWES["custody"]), ("العهدة", "the custody")),
							("=", amount(NET), ("الصافي", "net to pay")),
						),
						field("by", "How It Is Paid", hidden=True),
						note("closed", ("السلفة والعهدة اتقفلوا في الحسابات", "The advance and the custody are closed in the accounts"), "green"),
					],
				},
				"payment": {
					"title": "Payment Entry",
					"blocks": [field("to", ("مدفوع لـ", "Paid to"), FAHD, flat=True), field("paid", ("المبلغ", "Amount"))],
				},
				"slip": {
					"title": "Salary Slip",
					"blocks": [
						table(
							"lines",
							[("البند", "Line"), "Earning", "Deduction"],
							[
								("salary", [("راتب آخر شهر", "The last month's salary"), amount(GOSI_WAGE), ""], 1),
								("award", [("مكافأة نهاية الخدمة", "End-of-service award"), amount(RESIGNED), ""], 1),
								("owed", ["Balance Owed by the Employee", "", amount(sum(OWES.values()))], 1),
								("total", [("الصافي", "Net pay"), {"id": "all", "value": amount(GOSI_WAGE + NET)}, ""], 1),
							],
						),
					],
				},
			},
			steps=[
				step(
					"اعمل **Gratuity** واختار فهد. اللي على حسابه بيظهر على طول.",
					"Make a **Gratuity** and choose Fahd. What is on the account shows at once.",
					why=("بيتقرا من الحسابات نفسها: أي قيد متسجل باسم الموظف، حتى لو قيد يومية.", "It is read from the accounts themselves: every entry on the employee's name, a Journal Entry too."),
					screen="gratuity", show=["advance", "custody"],
				),
				step(
					"اختار سبب ترك العمل.",
					"Choose the reason for leaving.",
					why=("استقالة بعد 7 سنين = التلتين: 45,000 × 2 ÷ 3 = 30,000.", "A resignation after 7 years gives two thirds: 45,000 × 2 ÷ 3 = 30,000."),
					at="reason", put={"reason": ("استقالة", "Resignation"), "due": amount(RESIGNED)},
				),
				step(
					"**Settle Now** بيتملي لوحده، والصافي 24,500.",
					"**Settle Now** fills in by itself, and the net is 24,500.",
					why=("تقدر تغيّره. لو العهدة رجعت عين مثلاً، سجّل رجوعها الأول أو اكتب 0.", "You can change it. If the custody came back as a thing, book its return first, or write 0."),
					at="take1", put={"take1": amount(OWES["advance"]), "take2": amount(OWES["custody"])}, show=["net", "submit"],
				),
				step(
					"اختار **Payment Entry**، ودوس **Submit**.",
					"Choose **Payment Entry**, and press **Submit**.",
					why=("المكافأة بتتقيد مصروف كاملة، والسلفة والعهدة بيتقفلوا في نفس القيد.", "The whole award is booked as an expense, and the same entry closes the advance and the custody."),
					at="submit", put={"by": "Payment Entry"}, show=["by", "pay", "closed"], hide=["submit"],
				),
				step(
					"زرار **Create Payment Entry** بيصرف الصافي بالظبط.",
					"The **Create Payment Entry** button pays exactly the net.",
					why=("مش محتاج تخصم حاجة بإيدك: المبلغ جاي مخصوم جاهز.", "There is nothing to take off by hand: the amount comes with everything deducted."),
					screen="payment", at="paid", put={"paid": amount(NET)},
				),
				step(
					"أو تختار **Salary Slip**، وكله ينزل مع آخر راتب.",
					"Or choose **Salary Slip**, and all of it comes with the last salary.",
					why=("10,000 + 30,000 − 5,500 = 34,500. ودي الطريقة لو عليه أكتر من المكافأة: الباقي يتخصم من الراتب.", "10,000 + 30,000 − 5,500 = 34,500. This is also the way when more is owed than the award: the rest comes off the salary."),
					screen="slip", show=["salary", "award", "owed", "total"],
				),
			],
			remember=[
				("اللي على الموظف بيظهر ويتخصم لوحده، وتقدر تغيّره", "What the employee owes shows and is deducted by itself, and you can change it"),
				("اللي للموظف عند الشركة بيظهر بس، ومابيتصرفش غير لما تكتبه", "What the company owes the employee only shows, and is paid when you write it"),
				("طريقتين للصرف: Payment Entry لوحده، أو مع آخر راتب", "Two ways to pay: a Payment Entry of its own, or with the last salary"),
			],
		),
	],
	"insurance": [
		demo(
			(f"الـ {HAZARDS}% دي إيه؟ مين بيدفع إيه في التأمينات", f"What is the {HAZARDS}%? Who pays what to GOSI"),
			ask=(
				f"أحمد سعودي وخالد مقيم، وأجر كل واحد {amount(GOSI_WAGE)}. مين بيتخصم من راتبه، ومين الشركة بتدفع عنه، والـ {HAZARDS}% جت منين؟",
				f"Ahmed is Saudi and Khaled is a resident, each on {amount(GOSI_WAGE)}. Whose salary is deducted, what does the company pay, and where does the {HAZARDS}% come from?",
			),
			plan=[
				("السعودي: نصيب عليه ونصيب على الشركة", "A Saudi: a share of their own and one of the company"),
				(f"المقيم: {HAZARDS}% على الشركة بس", f"A resident: {HAZARDS}%, on the company alone"),
				("لو اتخصمت من موظف بالغلط، تعرف إزاي", "How to notice it if an employee was charged by mistake"),
			],
			screens={
				"saudi": {
					"title": ("أحمد: سعودي", "Ahmed: Saudi"),
					"blocks": [
						branches(SAUDI),
						maths("his", ("", amount(GOSI_WAGE), ("الأساسي + السكن", "basic + housing")), ("×", percent(RATES[SAUDI][0]), AHMED), ("=", amount(share(SAUDI, 0)), ("من راتبه", "from his salary"))),
						maths("ours", ("", amount(GOSI_WAGE), ("نفس الأجر", "the same wage")), ("×", percent(RATES[SAUDI][1]), ("الشركة", "the company")), ("=", amount(share(SAUDI, 1)), ("على الشركة", "paid by the company"))),
					],
				},
				"resident": {
					"title": ("خالد: مقيم", "Khaled: a resident"),
					"blocks": [
						branches(NON_SAUDI),
						maths("ours", ("", amount(GOSI_WAGE), ("الأساسي + السكن", "basic + housing")), ("×", percent(HAZARDS), ("الشركة", "the company")), ("=", amount(share(NON_SAUDI, 1)), ("على الشركة", "paid by the company"))),
						note("free", ("من راتب خالد: صفر", "From Khaled's salary: zero"), "green"),
					],
				},
				"report": {
					"title": "KSA Social Insurance",
					"blocks": [
						table(
							"check",
							["Employee", ("المفروض يتخصم", "Should be deducted"), ("اتخصم فعلاً", "Was deducted")],
							[("ok", [AHMED, amount(share(SAUDI, 0)), amount(share(SAUDI, 0))], 1), ("bad", [KHALED, "0", {"id": "wrong", "value": amount(share(NON_SAUDI, 1))}], 1)],
						),
						note("fix", ("غلط: دي على الشركة. شيل البند من هيكل راتب خالد", "Wrong: the company pays this. Take the component out of Khaled's salary structure"), "orange"),
					],
				},
			},
			steps=[
				step(
					"أحمد: المعاش وساند، نصهم عليه ونصهم على الشركة.",
					"Ahmed: pension and SANED are shared, half his and half the company's.",
					why=(
						f"يعني عليه {percent(RATES[SAUDI][0])}. ساند هو التأمين ضد التعطل عن العمل.",
						f"So his part is {percent(RATES[SAUDI][0])}. SANED is the insurance against losing a job.",
					),
					screen="saudi", show=["pension", "saned"],
				),
				step(
					f"وفوقهم {HAZARDS}% أخطار مهنية، على الشركة لوحدها.",
					f"On top there is {HAZARDS}% for occupational hazards, on the company alone.",
					why=(
						f"دي تأمين إصابات العمل. وعشان كده الشركة بتدفع {percent(RATES[SAUDI][1])} والموظف {percent(RATES[SAUDI][0])}: الفرق هو الـ {HAZARDS}%.",
						f"It insures injuries at work. That is why the company pays {percent(RATES[SAUDI][1])} and the employee {percent(RATES[SAUDI][0])}: the difference is the {HAZARDS}%.",
					),
					show=["hazards", "total"], mark=["theirs"],
				),
				step(
					f"بالفلوس: {amount(share(SAUDI, 0))} من راتب أحمد، و {amount(share(SAUDI, 1))} على الشركة.",
					f"In money: {amount(share(SAUDI, 0))} from Ahmed's salary, and {amount(share(SAUDI, 1))} from the company.",
					why=("الأجر هنا الأساسي والسكن بس. النقل وباقي البدلات مابيدخلوش.", "The wage here is basic and housing only. Transport and other allowances are not in it."),
					show=["his", "ours"],
				),
				step(
					f"خالد مقيم، فعليه الأخطار المهنية بس: {HAZARDS}%، والشركة بتدفعها.",
					f"Khaled is a resident, so only occupational hazards apply: {HAZARDS}%, paid by the company.",
					why=("غير السعودي مالوش اشتراك في المعاش ولا ساند، فمفيش أي خصم من راتبه.", "A non-Saudi has no pension or SANED here, so nothing is deducted from the salary."),
					screen="resident", mark=["theirs"], show=["pension", "saned", "hazards", "total", "ours", "free"],
				),
				step(
					"افتح تقرير **KSA Social Insurance** وقارن.",
					"Open **KSA Social Insurance** and compare.",
					why=(
						f"لو هيكل راتب قديم بيخصم الـ {HAZARDS}% من مقيم، التقرير بيعلّم على الموظف ويقولك المبلغ. بس حدد البند الأول في **Salary Component of the Employee Share**.",
						f"If an old salary structure deducts the {HAZARDS}% from a resident, the report flags the employee and shows the amount. Set the component in **Salary Component of the Employee Share** first.",
					),
					screen="report", mark=["wrong"], show=["ok", "bad", "fix"],
				),
			],
			remember=[
				(f"الـ {HAZARDS}% على الشركة دايماً، وعمرها ما تتخصم من موظف", f"The {HAZARDS}% is always on the company, never on an employee"),
				("المقيم: صفر من راتبه", "A resident: zero from the salary"),
				("سعودي أول اشتراك ليه من 3-7-2024: نسبته بتزيد نص في المية كل يوليو لحد 2028، والجدول جاهز بيها", "A Saudi first insured from 3-7-2024: half a point more every July until 2028, already in the table"),
			],
		),
		demo(
			("تأمينات الشهر، من الإعداد للقيد", "The insurance of a month, from setup to entry"),
			ask=(
				"آخر الشهر المحاسب بيسألك: التأمينات كام، ولحد إمتى ندفعها؟ تجاوبه في دقيقة.",
				"At the end of the month the accountant asks: how much is GOSI, and until when do we pay? Answer in a minute.",
			),
			plan=[
				("تقول للنظام يحسب على إيه (مرة واحدة)", "Say what it is calculated on (once)"),
				("تحدد فئة كل موظف (مرة واحدة)", "Set the group of each employee (once)"),
				("كل شهر: تقرير وزرار", "Every month: a report and a button"),
			],
			screens={
				"settings": {
					"title": "KSA HR Settings",
					"buttons": [button("save", SAVE, True)],
					"blocks": [field("wage", "Components GOSI Is Calculated On"), inside("find", "Find Them for Me")],
				},
				"employee": {
					"title": AHMED,
					"buttons": [button("save", SAVE, True)],
					"blocks": [field("id", ("رقم الهوية", "ID number")), field("group", "Nationality Group")],
				},
				"report": {
					"title": "KSA Social Insurance",
					"buttons": [button("entry", "Entry for the Employer Share", True)],
					"blocks": [
						table(
							"shares",
							["Employee", ("الأجر", "Wage"), ("نصيب الموظف", "Employee's share"), ("نصيب الشركة", "Company's share")],
							[
								("s1", [AHMED, amount(GOSI_WAGE), amount(share(SAUDI, 0)), amount(share(SAUDI, 1))], 1),
								("s2", [KHALED, amount(GOSI_WAGE), "0", amount(share(NON_SAUDI, 1))], 1),
								("s3", ["Total", amount(2 * GOSI_WAGE), amount(share(SAUDI, 0)), amount(share(SAUDI, 1) + share(NON_SAUDI, 1))], 1),
							],
						),
						note("due", ("آخر يوم للسداد: 15 في الشهر الجاي", "The last day to pay: the 15th of the next month"), "orange"),
						note("draft", ("اتعمل قيد مسودة لنصيب الشركة", "A draft entry was made for the company's share"), "green"),
					],
				},
			},
			steps=[
				step(
					"اختار المكونات اللي التأمينات بتتحسب عليها. **Find Them for Me** بيدوّر عليهم.",
					"Choose the components GOSI is calculated on. **Find Them for Me** looks for them.",
					why=("عادةً الأساسي والسكن. لو عندك أكتر من بند للسكن، اختارهم كلهم.", "Normally basic and housing. If you have more than one housing component, choose all of them."),
					screen="settings", at="find", put={"wage": ("الأساسي + السكن", "Basic + Housing")},
				),
				step(
					"اكتب رقم الهوية في ملف الموظف، والفئة بتتحدد لوحدها.",
					"Enter the ID number on the employee, and the group fills in by itself.",
					why=("اللي أوله 1 سعودي، واللي أوله 2 مقيم. من غير الفئة الموظف مش بيتحسب، والتقرير بيقولك اسمه.", "A number that starts with 1 is Saudi, and with 2 a resident. Without a group the employee is not counted, and the report tells you who."),
					screen="employee", at="id", put={"id": "1xxxxxxxxx", "group": "Saudi"},
				),
				step(
					"آخر الشهر، افتح **KSA Social Insurance**.",
					"At the end of the month, open **KSA Social Insurance**.",
					why=(
						f"نصيب الموظف بيتخصم من راتبه، ونصيب الشركة مصروف عليها. اللي بيتدفع للتأمينات هو الاتنين: {amount(share(SAUDI, 0))} + {amount(share(SAUDI, 1) + share(NON_SAUDI, 1))} = {amount(share(SAUDI, 0) + share(SAUDI, 1) + share(NON_SAUDI, 1))}.",
						f"The employee's share comes off the salary, and the company's share is its own cost. GOSI gets both: {amount(share(SAUDI, 0))} + {amount(share(SAUDI, 1) + share(NON_SAUDI, 1))} = {amount(share(SAUDI, 0) + share(SAUDI, 1) + share(NON_SAUDI, 1))}.",
					),
					screen="report", show=["s1", "s2", "s3", "due"],
				),
				step(
					"دوس **Entry for the Employer Share**.",
					"Press **Entry for the Employer Share**.",
					why=("بيعمل قيد لنصيب الشركة بس، لأن نصيب الموظف بيتقيّد مع مسير الرواتب. القيد مسودة، والمحاسب يراجعه ويعتمده.", "It books only the company's share, because the employee's share is booked with the payroll. It is a draft for the accountant to check and submit."),
					at="entry", show=["draft"],
				),
			],
			remember=[
				("المكونات والفئات مرة واحدة، والتقرير كل شهر", "Components and groups once, the report every month"),
				("السداد لحد 15 في الشهر اللي بعده", "Pay by the 15th of the next month"),
				("غرامة التأخير 2% عن كل شهر، ودي غير الـ 2% بتاعة الأخطار المهنية", "Paying late costs 2% a month, which is not the 2% of occupational hazards"),
			],
		),
		demo(
			("تظهر نصيب الشركة في القسيمة من غير ما ينقص الراتب", "Show the company's share on the slip without lowering the pay"),
			ask=(
				f"عايز خالد يشوف في قسيمته إن الشركة بتدفع عنه {HAZARDS}%، وراتبه يفضل {amount(GOSI_WAGE)} زي ما هو. تعملها إزاي؟",
				f"You want Khaled to see on the salary slip that the company pays {HAZARDS}% for him, and his pay to stay {amount(GOSI_WAGE)}. How?",
			),
			plan=[
				("مكوّن راتب باسم واضح، وعليه علامتين ومعادلة", "A salary component with a clear name, two ticks and a formula"),
				("تختاره في هيكل الراتب", "Choose it in the salary structure"),
				("تراجع القسيمة: ظهر، والصافي زي ما هو", "Check the slip: it is there, and the net is the same"),
			],
			screens={
				"component": {
					"title": "Salary Component",
					"buttons": [button("save", SAVE, True)],
					"blocks": [
						field("name", "Name"),
						field("type", "Type"),
						tick("days", "Depends on Payment Days", 1),
						tick("total", "Do Not Include in Total"),
						tick("books", "Do Not Include in Accounting Entries", hidden=True),  # HRMS shows it after the first
						table(
							"entry",
							[("قيد الراتب", "The payroll entry"), ("المستحق لخالد", "Owed to Khaled")],
							[
								("without", [("من غير العلامة دي", "Without this tick"), {"id": "short", "value": amount(GOSI_WAGE - share(NON_SAUDI, 1))}], 1),
								("with", [("بالعلامة دي", "With it"), amount(GOSI_WAGE)], 1),
							],
						),
					],
				},
				"formula": {
					"title": "Salary Component",
					"buttons": [button("save", SAVE, True)],
					"blocks": [
						field("condition", "Condition"),
						tick("based", "Amount based on formula"),
						field("formula", "Formula"),
						maths("sum", ("", amount(GOSI_WAGE / 1.25), ("الأساسي", "basic")), ("×", "1.25", ("ومعاه السكن", "with housing")), ("×", percent(HAZARDS), ("الشركة", "the company")), ("=", amount(share(NON_SAUDI, 1)), ("للعرض", "to show"))),
					],
				},
				"structure": {
					"title": "Salary Structure",
					"buttons": [button("submit", SUBMIT, True)],
					"blocks": [
						table("deductions", ["Deductions", "Formula"], [("ours", [COMPANY_SHARE, SHOWN_FORMULA], 1)]),
						note("copy", ("هيكل معتمد وشغال؟ ضيف البند في نسخة منه", "Submitted and in use? Add it to a copy of the structure"), "orange"),
					],
				},
				"slip": {
					"title": "Salary Slip",
					"blocks": [
						table("deductions", ["Deductions", ""], [("ours", [COMPANY_SHARE, amount(share(NON_SAUDI, 1))], 1)]),
						maths("net", ("", amount(GOSI_WAGE), "Total Earnings"), ("−", "0", "Total Deductions"), ("=", amount(GOSI_WAGE), "Net Salary")),
					],
				},
			},
			steps=[
				step(
					"اعمل **Salary Component** جديد نوعه **Deduction**، وشيل علامة **Depends on Payment Days**.",
					"Make a new **Salary Component** of type **Deduction**, and untick **Depends on Payment Days**.",
					why=(
						"سمّيه «تأمينات على الشركة»، عشان الموظف هيشوف الاسم ده وسط الاستقطاعات. والتأمينات مابتقلّش مع أيام الغياب.",
						"Call it \"GOSI paid by the company\", because the employee reads this name among the deductions. And GOSI does not go down with days of absence.",
					),
					screen="component", at="days", put={"name": COMPANY_SHARE, "type": "Deduction", "days": 0},
				),
				step(
					"علّم **Do Not Include in Total**.",
					"Tick **Do Not Include in Total**.",
					why=(
						f"دي اللي بتخلّيه يظهر من غير ما يتخصم. من غيرها خالد هيقبض {amount(GOSI_WAGE - share(NON_SAUDI, 1))}، وده غلط.",
						f"This is what shows it without deducting it. Without it Khaled is paid {amount(GOSI_WAGE - share(NON_SAUDI, 1))}, which is wrong.",
					),
					at="total", put={"total": 1},
				),
				step(
					"هتظهر علامة تانية: **Do Not Include in Accounting Entries**. علّمها كمان.",
					"A second tick appears: **Do Not Include in Accounting Entries**. Tick it as well.",
					why=(
						f"من غيرها القسيمة بتقول {amount(GOSI_WAGE)}، لكن قيد الراتب بيسجّل لخالد {amount(GOSI_WAGE - share(NON_SAUDI, 1))} بس. نصيب الشركة ليه قيده من زرار **Entry for the Employer Share**.",
						f"Without it the slip says {amount(GOSI_WAGE)}, but the payroll entry records only {amount(GOSI_WAGE - share(NON_SAUDI, 1))} for Khaled. The company's share has its own entry, from **Entry for the Employer Share**.",
					),
					at="books", put={"books": 1}, show=["books", "without", "with"], mark=["short"],
				),
				step(
					"تحت في نفس الشاشة، علّم **Amount based on formula** واكتب الشرط والمعادلة.",
					"Further down the same screen, tick **Amount based on formula** and write the condition and the formula.",
					why=(
						"base هو الأساسي، و 1.25 يعني معاه سكن 25%، فالرقم ثابت حتى مع الغياب. والشرط بيخلّيها لغير السعودي بس، لأن نسبة السعودي مختلفة.",
						"base is the basic, and 1.25 adds a housing of 25%, so the figure stays the same with absence. The condition keeps it to non-Saudis, because the rate of a Saudi is different.",
					),
					screen="formula", at="based",
					put={"based": 1, "condition": ('ksa_nationality_group == "Non-Saudi"',) * 2, "formula": SHOWN_FORMULA},
					show=["sum"],
				),
				step(
					"في **Salary Structure**، اختاره في جدول **Deductions** واعتمد الهيكل.",
					"In the **Salary Structure**, choose it in the **Deductions** table and submit the structure.",
					why=(
						"المعادلة والعلامات بييجوا لوحدهم من المكوّن. والهيكل المعتمد مابيقبلش سطر جديد: من قايمة ⋯ اختار **Duplicate**، وعيّن النسخة للموظف من أول شهر.",
						"The formula and the ticks come from the component. A submitted structure takes no new row: choose **Duplicate** in the ⋯ menu, and assign the copy to the employee from the first of a month.",
					),
					screen="structure", at="submit", show=["ours", "copy"],
				),
				step(
					f"القسيمة: الـ {amount(share(NON_SAUDI, 1))} ظاهرة، والصافي {amount(GOSI_WAGE)}.",
					f"The slip: the {amount(share(NON_SAUDI, 1))} is there, and the net is {amount(GOSI_WAGE)}.",
					why=(
						"إجمالي الاستقطاعات صفر، لأن البند للعرض بس. في الموبايل مكتوب تحته إنه مش محسوب في الإجمالي.",
						"The deductions add up to zero, because the line is only shown. The phone says under it that it is not in the total.",
					),
					screen="slip", show=["ours", "net"],
				),
			],
			remember=[
				("العلامتين مع بعض: **Do Not Include in Total** و **Do Not Include in Accounting Entries**", "Both ticks together: **Do Not Include in Total** and **Do Not Include in Accounting Entries**"),
				(f"ده لنصيب الشركة بس. نصيب الموظف السعودي ({percent(RATES[SAUDI][0])}) بيتخصم بجد، فمكوّنه من غير العلامتين", f"This is for the company's share only. The share of a Saudi employee ({percent(RATES[SAUDI][0])}) is really deducted, so its component has neither tick"),
				("ماتختاروش في **Salary Component of the Employee Share**، ده مكان نصيب الموظف", "Do not choose it in **Salary Component of the Employee Share**, which is for the employee's share"),
			],
		),
	],
	"residency": [
		demo(
			("إقامة بتنتهي 01-06-2027: من التنبيه للتجديد", "An Iqama that ends on 01-06-2027: from the alert to the renewal"),
			ask=(
				"إقامة خالد هتنتهي 01-06-2027. مين هيفتكر يجددها في وسط 200 موظف؟",
				"Khaled's Iqama ends on 01-06-2027. Among 200 employees, who will remember to renew it?",
			),
			plan=[
				("تكتب التاريخ مرة واحدة", "Enter the date once"),
				("النظام بينبّهك 3 مرات", "The system tells you 3 times"),
				("تجدد وتحفظ التكلفة", "Renew it, and keep the cost"),
			],
			screens={
				"employee": {
					"title": KHALED,
					"buttons": [button("save", SAVE, True)],
					"blocks": [
						field("iqama", "Iqama Expiry"),
						field("permit", "Work Permit Expiry"),
						field("medical", "Medical Insurance Expiry"),
						table(
							"documents",
							["Document", "Expiry Date", "Status"],
							[
								("d1", ["Iqama", {"id": "date1", "value": "—"}, {"id": "state1", "value": "No Date"}]),
								("d2", ["Work Permit", {"id": "date2", "value": "—"}, {"id": "state2", "value": "No Date"}]),
								("d3", ["Medical Insurance", {"id": "date3", "value": "—"}, {"id": "state3", "value": "No Date"}]),
							],
						),
					],
				},
				"alerts": {
					"title": ("تنبيهات إقامة خالد", "The alerts for Khaled's Iqama"),
					"blocks": [
						line("time", [("one", 14, "02-04-2027", ("قبلها بـ 60 يوم", "60 days before")), ("two", 47, "18-05-2027", ("قبلها بـ 14 يوم", "14 days before")), ("three", 80, "01-06-2027", ("يوم الانتهاء", "Last day"))]),
						note("bell", ("إقامة خالد هتنتهي يوم 01-06-2027", "The Iqama of Khaled ends on 01-06-2027"), "orange"),
						note("late", ("كتبت تاريخ فاضل عليه 3 أيام؟ التنبيه بيوصل تاني يوم", "Entered a date that is 3 days away? You are told the next day"), "red"),
					],
				},
				"renewal": {
					"title": "KSA Document Renewal",
					"buttons": [button("submit", SUBMIT, True)],
					"blocks": [
						field("employee", "Employee", KHALED),
						field("document", "Document", "Iqama"),
						field("old", "Expired or Expires On", "01-06-2027"),
						field("new", "New Expiry Date"),
						field("cost", "Cost"),
						note("done", ("التاريخ الجديد نزل في ملف الموظف", "The new date is on the employee's record"), "green"),
					],
				},
			},
			steps=[
				step(
					"في ملف الموظف، تاب **Saudi HR**، بص على جدول المستندات.",
					"On the employee, **Saudi HR** tab, look at the table of documents.",
					why=("**No Date** يعني مفيش تاريخ، فمفيش حد هيتنبّه. وتقرير الإقامات بيوريك كل اللي ناقصهم تاريخ.", "**No Date** means that nobody will be alerted. The residency report lists everybody with a missing date."),
					screen="employee", mark=["state1", "state2", "state3"],
				),
				step(
					"اكتب تواريخ الانتهاء بالميلادي.",
					"Enter the expiry dates, in the Gregorian calendar.",
					why=("التأمين الطبي مطلوب لكل الموظفين، والسعودي كمان. والجواز ليه خانته في تاب **Personal Details**.", "Every employee needs medical insurance, Saudis too. The passport has its own field in the **Personal Details** tab."),
					at="iqama",
					put={
						"iqama": "01-06-2027", "permit": "01-06-2027", "medical": "31-12-2027",
						"date1": "01-06-2027", "state1": "Valid", "date2": "01-06-2027", "state2": "Valid", "date3": "31-12-2027", "state3": "Valid",
					},
				),
				step(
					"قبلها بـ 60 يوم، كل **HR Manager** بيوصله تنبيه.",
					"60 days before, every **HR Manager** gets an alert.",
					why=("60 يوم للإقامة ورخصة العمل، و 30 للتأمين الطبي، و 180 للجواز. وتقدر تغيّرهم من الإعدادات.", "60 days for the Iqama and the work permit, 30 for medical insurance and 180 for the passport. You can change them in the settings."),
					screen="alerts", show=["one", "bell"],
				),
				step(
					"لو ماتجددتش: تنبيه قبلها بـ 14 يوم، وأخير يوم ما تنتهي.",
					"Not renewed? Another 14 days before, and the last on the day it ends.",
					why=("3 تنبيهات بس لكل مستند، عشان ماتتعودش تتجاهلهم.", "Only 3 for each document, so you don't learn to ignore them."),
					show=["two", "three"],
				),
				step(
					"كتبت التاريخ متأخر؟ التنبيه بيوصل تاني يوم.",
					"Entered the date late? You are told the next day.",
					why=("مابيستناش الميعاد اللي بعده. واللي انتهى أو فاضله 14 يوم أو أقل بيظهر بالأحمر في ملف الموظف.", "It does not wait for the next of the three dates. What ended, or has 14 days or less, is red on the employee."),
					show=["late"],
				),
				step(
					"جددتها في أبشر أو مقيم؟ دوس **Renew**، واكتب التاريخ الجديد والتكلفة.",
					"Renewed it in Absher or Muqeem? Press **Renew** and enter the new date and the cost.",
					why=("النظام مابيجددش في الجهات الحكومية، هو بيسجّل بس. جدد هناك الأول.", "The system does not renew anything with the government, it only records. Renew there first."),
					screen="renewal", at="new", put={"new": "01-06-2028", "cost": "650"},
				),
				step(
					"دوس **Submit**.",
					"Press **Submit**.",
					why=("التاريخ بيتحدّث في ملف الموظف، والتنبيهات بتبدأ من جديد على 2028. وتكلفة السنة بتتجمع في التقرير.", "The date is updated on the employee, and the alerts start again for 2028. The report adds up the cost of the year."),
					at="submit", show=["done"], hide=["submit"],
				),
			],
			remember=[
				("تاريخ مكتوب = تنبيه. تاريخ ناقص = مفيش حد هيفكّرك", "A date = an alert. No date = nobody reminds you"),
				("جدد في أبشر أو مقيم، وبعدها سجّل هنا", "Renew in Absher or Muqeem, then record it here"),
				("استخدم **Renew** بدل تعديل التاريخ بإيدك، عشان التكلفة تتحفظ", "Use **Renew** instead of editing the date, so the cost is kept"),
				("العائلة زي الموظف: اكتب إقامة وجواز كل فرد في جدول **Dependents**", "The family too: enter each Iqama and passport in the **Dependents** table"),
			],
		),
	],
	"board": [
		demo(
			("يومك في 4 أرقام: لوحة الموظفين", "Your day in 4 numbers: People Board"),
			ask=(
				"أول ما تفتح الصبح: مين غايب، وإيه اللي هينتهي، ومين مستنيك؟ كله في صفحة واحدة.",
				"First thing in the morning: who is away, what is about to end, and who is waiting for you? It is all on one page.",
			),
			plan=[
				("4 أرقام بتلخص اليوم", "4 numbers that sum up the day"),
				("دوس على أي رقم تشوف الأسماء", "Press a number to see the names"),
				("تتصرف من نفس الصفحة", "Act from the same page"),
			],
			screens={
				"board": {
					"title": "People Board",
					"blocks": [
						field("away", "On Leave", "6"),
						field("documents", "Documents to Renew", "3"),
						field("insurance", "Insurance", amount(share(SAUDI, 0) + share(SAUDI, 1) + share(NON_SAUDI, 1))),
						field("tickets", "Tickets Ready", "4"),
					],
				},
				"away": {
					"title": "On Leave",
					"blocks": [
						table(
							"departments",
							["Department", "On Leave", ("موجود", "At work")],
							[("d1", [("المبيعات", "Sales"), "4", "3"], 1), ("d2", [("الحسابات", "Accounts"), "1", "5"], 1), ("d3", [("المخازن", "Stores"), "1", "28"], 1)],
						),
						note("short", ("المبيعات: أكتر من نص القسم في إجازة", "Sales: more than half the department is away"), "orange"),
					],
				},
				"documents": {
					"title": "Documents to Renew",
					"blocks": [
						table("soon", ["Employee", "Document", ("باقي", "Left")], [("x1", [KHALED, "Iqama", ("12 يوم", "12 days")], 1), ("x2", [NOURA, "Passport", ("5 شهور", "5 months")], 1)]),
						inside("renew", "Renew", True),
					],
				},
				"tickets": {
					"title": "Tickets Ready",
					"blocks": [
						table("ready", ["Employee", "Tickets For", ("مستني من", "Waiting for")], [("t1", [KHALED, "Employee and Family", ("موافقتك", "Your approval")], 1), ("t2", [FAHD, "Employee Only", ("هو لسه ماطلبش", "Not asked for yet")], 1)]),
					],
				},
			},
			steps=[
				step(
					"افتح **People Board**. الأربع أرقام فوق هم ملخص اليوم.",
					"Open **People Board**. The four numbers at the top sum up the day.",
					why=("بتتحدّث لوحدها كل 5 دقايق، فتقدر تسيبها مفتوحة على شاشة.", "They refresh every 5 minutes, so the page can stay open on a screen."),
					screen="board", mark=["away", "documents", "insurance", "tickets"],
				),
				step(
					"دوس على **On Leave**: مين في إجازة، قسم قسم.",
					"Press **On Leave**: who is away, by department.",
					why=("6 من الشركة كلها عادي، بس 4 من 7 في المبيعات مشكلة. شوفها قبل ما توافق على إجازة جديدة هناك.", "6 in the whole company is fine, but 4 of 7 in Sales is a problem. See it before you approve another leave there."),
					screen="away", show=["d1", "d2", "d3", "short"],
				),
				step(
					"دوس على **Documents to Renew**: الأقرب للانتهاء فوق.",
					"Press **Documents to Renew**: what ends first is at the top.",
					why=("ابدأ من فوق. زرار **Renew** بيفتح التجديد واسم الموظف والمستند مكتوبين.", "Start at the top. **Renew** opens the renewal with the employee and the document filled in."),
					screen="documents", at="renew", show=["x1", "x2"],
				),
				step(
					"دوس على **Tickets Ready**: مين ليه تذكرة، وواقفة عند مين.",
					"Press **Tickets Ready**: who has a ticket, and who it is waiting for.",
					why=("فيه فرق بين اللي مستني موافقتك واللي لسه ماطلبش. نبّه التاني قبل ما الصلاحية تخلص.", "Some wait for your approval, others have not asked yet. Remind those before the ticket runs out."),
					screen="tickets", show=["t1", "t2"],
				),
				step(
					"رقم **Insurance** هو المطلوب للتأمينات الشهر ده.",
					"The **Insurance** number is what GOSI gets this month.",
					why=("من الموظفين ومن الشركة مع بعض، وتحته آخر يوم للسداد.", "From the employees and the company together, with the last day to pay under it."),
					screen="board", at="insurance",
				),
			],
			remember=[
				("افتحها أول حاجة الصبح", "Open it first thing in the morning"),
				("كل رقم بيفتح أسماءه", "Every number opens its names"),
				("غيّر التاريخ فوق تشوف أي يوم فات أو جاي", "Change the date at the top to see any other day"),
			],
		),
		demo(
			("رصيد كل الموظفين، ورصيد أحمد في أغسطس", "Everyone's balance, and Ahmed's in August"),
			ask=(
				f"أحمد عايز {WANTED} أيام في أغسطس، ورصيده النهارده {left_of('ahmed')[0]} بس. هيكفي ولا لأ؟ والباقيين أرصدتهم عاملة إيه؟",
				f"Ahmed wants {WANTED} days in August and has only {left_of('ahmed')[0]} today. Will it be enough? And how is everyone else?",
			),
			plan=[
				("كل الأرصدة في شاشة واحدة", "Every balance on one screen"),
				("مين محتاج تتصرف معاه", "Who needs you to act"),
				("رصيد أي موظف في تاريخ لسه جاي", "Anyone's balance on a date ahead"),
			],
			screens={
				"report": {
					"title": "KSA Leave Balances",
					"blocks": [
						field("show", "Show", "Everyone"),
						field("on", "As On", written(BALANCES_ON)),
						table(
							"rows",
							["Employee", "Leave Balance", "Left to Book", "Needs Attention"],
							[
								(who, [name, {"id": f"{who}_has", "value": days_text(left_of(who)[0])}, {"id": f"{who}_left", "value": days_text(left_of(who)[1])}, {"id": f"{who}_look", "value": why}])
								for who, name, why in (  # the two that need nothing are last, so that no gap is left when they go
									("khaled", KHALED, ("أكثر من استحقاق سنة | بلا إجازة منذ سنة", "More than a year's days | No leave for a year")),
									("noura", NOURA, ("الرصيد بالسالب: 3 يوم", "3 days below zero")),
									("ahmed", AHMED, ""),
									("fahd", FAHD, ""),
								)
							],
						),
					],
				},
				"made": {
					"title": ("رصيد أحمد جه منين", "What Ahmed's balance is made of"),
					"blocks": [
						maths(
							"today",
							("", str(BALANCES["ahmed"][0]), "Carried Forward"), ("+", str(BALANCES["ahmed"][1]), "Days Added"),
							("−", str(BALANCES["ahmed"][2]), "Days Taken"), ("=", str(left_of("ahmed")[0]), "Leave Balance"),
						),
					],
				},
				"ahead": {
					"title": ("رصيد أحمد في أغسطس", "Ahmed's balance in August"),
					"blocks": [
						field("day", "As On", written(BALANCES_ON)),
						maths(
							"then",
							("", str(left_of("ahmed")[0]), "Leave Balance"), ("+", str(TO_COME), "To Be Added by Then"),
							("=", str(left_of("ahmed")[0] + TO_COME), "Expected Balance"),
						),
						note("enough", (f"{WANTED} أيام في أغسطس هيكفوا، وهيفضل {left_of('ahmed')[0] + TO_COME - WANTED}", f"{WANTED} days in August fit, and {left_of('ahmed')[0] + TO_COME - WANTED} are left"), "green"),
					],
				},
			},
			steps=[
				step(
					"افتح **KSA Leave Balances** من القايمة. كل موظف في سطر.",
					"Open **KSA Leave Balances** from the menu. Each employee has a row.",
					why=("بدل ما تفتح الموظفين واحد واحد. والأرقام هي نفسها اللي النظام بيراجع عليها طلب الإجازة.", "Otherwise you would open the employees one by one. The figures are the ones the system checks a leave request against."),
					screen="report", mark=["ahmed_has", "khaled_has", "noura_has", "fahd_has"],
				),
				step(
					f"فهد رصيده {left_of('fahd')[0]}، بس **Left to Book** عنده {left_of('fahd')[1]}.",
					f"Fahd has {left_of('fahd')[0]}, but **Left to Book** says {left_of('fahd')[1]}.",
					why=(
						f"عنده {BALANCES['fahd'][3]} أيام معتمدين الشهر الجاي. لما موظف يطلب إجازة، بص على **Left to Book** مش على الرصيد.",
						f"{BALANCES['fahd'][3]} days are approved for next month. When somebody asks for a leave, look at **Left to Book**, not at the balance.",
					),
					mark=["fahd_has", "fahd_left"],
				),
				step(
					"من **Show** اختار **Needs Attention**.",
					"In **Show**, choose **Needs Attention**.",
					why=("بيسيب اللي محتاجين تصرّف بس، والسبب مكتوب قدامهم: خالد رصيده بيتراكم، ونورة أخدت أكتر من رصيدها.", "Only the ones to act on stay, with the reason next to them: Khaled's days pile up, and Noura took more than she had."),
					at="show", put={"show": "Needs Attention"}, hide=["ahmed", "fahd"], mark=["khaled_look", "noura_look"],
				),
				step(
					"عايز تعرف رقم جه منين؟ كمّل في نفس السطر.",
					"Where does a balance come from? Read on in the same row.",
					why=("ودوس على **Days Added** تشوفها شهر بشهر، أو على **Days Taken** تفتح الإجازات نفسها.", "Press **Days Added** to see them month by month, or **Days Taken** to open the leaves themselves."),
					screen="made", show=["today"],
				),
				step(
					f"نرجع لسؤال أحمد: غيّر **As On** لـ {written(AHEAD_ON)}.",
					f"Back to Ahmed's question: change **As On** to {written(AHEAD_ON)}.",
					why=(f"التقرير بيزوّد اللي هينزل لحد التاريخ ده: مايو ويونيو ويوليو، 1.75 × 3 = {TO_COME}.", f"The report adds what he earns until then: May, June and July, 1.75 × 3 = {TO_COME}."),
					screen="ahead", at="day", put={"day": written(AHEAD_ON)}, show=["then"],
				),
				step(
					"يبقى تقدر توعده من دلوقتي.",
					"So you can promise it now.",
					why=("أما الطلب نفسه، فالنظام بيقبله لما الأيام تنزل فعلاً. هنا يقدّمه من أول يوليو.", "The request itself is accepted once the days are really there. Here he can send it from 1 July."),
					show=["enough"],
				),
			],
			remember=[
				("**Left to Book** هو اللي توافق على أساسه", "**Left to Book** is what you approve on"),
				("افتح **Needs Attention** مرة كل شهر", "Open **Needs Attention** once a month"),
				("تاريخ جاي في **As On** = الرصيد المتوقع يومها", "A date ahead in **As On** shows the balance expected then"),
			],
		),
	],
	"pages": [
		demo(
			("إجازة من الموبايل: من الموظف لمديره", "A leave from the phone: from employee to manager"),
			ask=(
				"أحمد عايز إجازة وهو مش على مكتبه. يطلبها إزاي، ومديره يوافق منين؟",
				"Ahmed wants a leave and is not at his desk. How does he ask, and where does his manager approve?",
			),
			plan=[
				("الموظف يشوف رصيده ويطلب", "The employee sees the balance and asks"),
				("المدير يوافق من موبايله", "The manager approves on the phone"),
				("الـ HR يشوفها على طول", "HR sees it right away"),
			],
			screens={
				"home": {
					"title": ("تطبيق الموظفين", "The employee app"),
					"phone": 1,
					"blocks": [
						field("balance", ("رصيد الإجازات", "Leave balance"), "12.5"),
						inside("apply", ("تقديم طلب إجازة", "Apply for leave"), True),
					],
				},
				"apply": {
					"title": ("تقديم طلب إجازة", "Apply for leave"),
					"phone": 1,
					"blocks": [
						field("type", ("نوع الإجازة", "Leave type"), ("إجازة سنوية", "Annual Leave")),
						field("from", ("من", "From")),
						field("to", ("إلى", "To")),
						field("after", ("الرصيد بعد الطلب", "Balance after")),
						inside("send", ("إرسال الطلب", "Send request"), True),
					],
				},
				"inbox": {
					"title": ("الوارد عند المدير", "The manager's inbox"),
					"phone": 1,
					"blocks": [
						table("asked", [("للاعتماد", "To approve"), ""], [("a1", [AHMED, ("5 أيام", "5 days")], 1)]),
						inside("approve", ("اعتماد", "Approve"), True),
						note("ok", ("تم الاعتماد", "Approved"), "green"),
					],
				},
				"board": {
					"title": "People Board",
					"blocks": [
						table("leaving", ["Leaving Within 14 Days", ("من", "From"), ("راجع", "Back")], [("b1", [AHMED, "07-02-2027", "12-02-2027"], 1)]),
					],
				},
			},
			steps=[
				step(
					"أحمد بيفتح التطبيق، وأول حاجة قدامه رصيده.",
					"Ahmed opens the app, and the first thing he sees is his balance.",
					why=("ده نفس الرصيد اللي على النظام، فمش محتاج يسأل الـ HR «فاضلي كام؟».", "It is the same balance as in the system, so he need not ask HR how much is left."),
					screen="home", mark=["balance"],
				),
				step(
					"بيدوس «تقديم طلب إجازة».",
					"He presses Apply for leave.",
					at="apply",
				),
				step(
					"بيختار التواريخ، والرصيد بعد الطلب بيظهر قبل ما يبعت.",
					"He picks the dates, and sees the balance after it before sending.",
					why=("12.5 − 5 = 7.5. لو الرصيد مايكفيش، التطبيق بيقوله ده على طول.", "12.5 − 5 = 7.5. If the balance is not enough, the app says so right away."),
					screen="apply", at="from", put={"from": "07-02-2027", "to": "11-02-2027", "after": "7.5"},
				),
				step(
					"بيبعت الطلب.",
					"He sends the request.",
					why=("بيروح للشخص المكتوب كموافق على إجازاته في ملف الموظف. لو الخانة فاضية، كمّلها الأول.", "It goes to the leave approver on his employee record. If that field is empty, fill it in first."),
					at="send",
				),
				step(
					"المدير بيلاقي الطلب في «الوارد» ويعتمده.",
					"The manager finds it in the Inbox and approves it.",
					why=("بيشوف طلبات اللي هو مسؤول عنهم بس. وأحمد بيعرف الرد من نفس التطبيق.", "He sees only the requests he is responsible for, and Ahmed gets the answer in the same app."),
					screen="inbox", at="approve", show=["a1", "ok"], hide=["approve"],
				),
				step(
					"الـ HR بيلاقيها في **People Board** على الكمبيوتر.",
					"HR finds it in **People Board** on the computer.",
					why=("الموبايل والكمبيوتر نفس النظام ونفس البيانات. الرصيد اتخصم، والإجازة ظهرت، ومحدش نقل حاجة بإيده.", "The phone and the computer are one system with the same data. The balance is lower, the leave is there, and nobody copied anything."),
					screen="board", show=["b1"],
				),
			],
			remember=[
				("الموظف محتاج حساب مربوط بملفه في خانة User ID", "The employee needs a user, linked in User ID on the record"),
				("الرابط: موقعك/ess، وتلاقيه جاهز للنسخ في تاب **Mobile App**", "The link: your site/ess, ready to copy on the **Mobile App** tab"),
				("إنت اللي بتحدد الشاشات اللي تظهر من جدول **Screens**", "You decide which screens appear, in the **Screens** table"),
			],
		),
	],
	"help": [
		demo(
			("رصيد موظف شكله غلط؟ اعرف السبب", "A balance looks wrong? Find out why"),
			ask=(
				"أحمد بيقولك: أبريل نزلي 1.458 مش 1.75. ليه؟ بدل ما تحسبها بإيدك، خلي النظام يشرح.",
				"Ahmed says: April gave me 1.458, not 1.75. Why? Instead of working it out by hand, let the system explain.",
			),
			plan=[
				("النظام يشرح حساب موظف وشهر", "The system explains one employee and month"),
				("مفيش حد نزله رصيد: تبص على إيه", "Nobody got any days: what to look at"),
				("واحد بس مانزلوش: تبص على إيه", "Only one got none: what to look at"),
			],
			screens={
				"explain": {
					"title": "Explain One Employee",
					"blocks": [
						field("employee", "Employee"),
						field("day", "Any Day of the Month"),
						inside("calculate", "Calculate", True),
						table(
							"why",
							["Month", "2027-04"],
							[("w1", ["Calculated", "1.458"], 1), ("w2", ["Unpaid days", "5"], 1)],
						),
						maths("sum", ("", "1.75", ("شهر كامل", "a full month")), ("×", "25 ÷ 30", ("أيام محسوبة", "days that count")), ("=", "1.458", ("أبريل", "April"))),
					],
				},
				"settings": {
					"title": "KSA HR Settings",
					"buttons": [button("save", SAVE, True)],
					"blocks": [tick("enabled", "Enabled", 1), field("mode", "Mode", "Preview")],
				},
				"checks": {
					"title": ("مراجعة قبل التشغيل", "The checks before going live"),
					"blocks": [
						table(
							"kinds",
							["Employee", "Kind", ("النظام بيضيف عليه؟", "Does the system add to it?")],
							[("n1", [AHMED, "KSA accrual", "✓"], 1), ("n2", [NOURA, "Leave Policy (skipped)", "✗"], 1), ("n3", [FAHD, "Manual", "✗"], 1)],
						),
						tick("adopt", "Add accrual to existing manual allocations"),
					],
				},
			},
			steps=[
				step(
					"من شاشة الإعدادات، قايمة **Accrual**، دوس **Explain One Employee**. اختار أحمد وأي يوم في أبريل.",
					"In the settings, **Accrual** menu, press **Explain One Employee**. Choose Ahmed and any day of April.",
					why=("الزرار ده للشرح بس، ومابيغيّرش أي رصيد.", "This button only explains. It changes no balance."),
					screen="explain", at="calculate", put={"employee": AHMED, "day": "15-04-2027"}, show=["w1", "w2"],
				),
				step(
					"السبب ظهر: 5 أيام بدون راتب.",
					"There is the reason: 5 unpaid days.",
					why=("أحمد أخد 35 يوم بدون راتب من 6 أبريل. أول 20 يوم من الإجازة بيتحسبوا (المادة 116)، فمن الـ 25 بتوع أبريل وقف 5 بس.", "He took 35 unpaid days from 6 April. The first 20 of the leave still count (Article 116), so of the 25 in April only 5 stopped."),
					show=["sum"], mark=["w2"],
				),
				step(
					"مفيش ولا موظف نزله رصيد؟ بص على **Enabled** و **Mode**.",
					"Nobody got any days? Look at **Enabled** and **Mode**.",
					why=("**Preview** بيحسب ومابينزّلش. حوّلها **Live** لما تتأكد من الأرقام.", "**Preview** calculates but adds nothing. Set it to **Live** once the numbers are right."),
					screen="settings", at="mode", put={"mode": "Live"},
				),
				step(
					"واحد بس مانزلوش؟ بص على نوع رصيده في المراجعة.",
					"Only one got none? Look at the kind of balance they have.",
					why=("النظام مابيضيفش على رصيد حد عمله بإيده، ولا على رصيد جاي من سياسة إجازة في HRMS، عشان الأيام ماتتحسبش مرتين.", "The system does not add to a balance somebody made by hand or one from an HRMS leave policy, so that no day is counted twice."),
					screen="checks", show=["n1", "n2", "n3"],
				),
				step(
					"الرصيد اليدوي صح وعايز النظام يكمّل عليه؟ علّم الخيار ده.",
					"Is the manual balance right, and should the system go on from it? Tick this.",
					why=("مناسب لو سجّلت الأرصدة القديمة بإيدك أول مرة. راجع الأسماء في القايمة الأول.", "This suits old balances you entered by hand at the start. Check the names in the list first."),
					at="adopt", put={"adopt": 1},
				),
			],
			remember=[
				("**Explain One Employee** بيجاوب «ليه الرقم ده»", "**Explain One Employee** answers why it is this number"),
				("محدش نزله؟ الإعدادات. واحد بس؟ رصيده هو", "Nobody? The settings. Only one? Their own balance"),
				("باقي المشاكل ورسايلها في الجدول تحت", "Other problems and messages are in the table below"),
			],
		),
	],
}

NAMES = ("title", "label", "value", "text")  # keys whose value is a text


def for_topic(name: str, lang: str, as_on_the_screen) -> list[dict]:
	"""The demos of a topic with their texts in one language."""

	def text(value):
		if isinstance(value, tuple):
			return value[0] if lang == "ar" else value[1]
		return as_on_the_screen(value) if isinstance(value, str) else value

	def words(value, key=None):
		if isinstance(value, dict):
			if key == "put":
				return {k: text(v) for k, v in value.items()}
			if "of" in value:
				return text(value["text"]).format(*(words(v) if isinstance(v, dict) else text(v) for v in value["of"]))
			return {k: words(v, k) for k, v in value.items()}
		if isinstance(value, list) and key in ("head", "cells", "title"):
			return [words(v) if isinstance(v, dict) else text(v) for v in value]
		if isinstance(value, list):
			return [words(v) for v in value]
		if key in ("say", "why"):
			return caption(text(value))
		return text(value) if key in NAMES else value

	def caption(value):
		"""``**name**`` is a name on the screen, as in the guide's own text. A date stays on one line."""
		parts = value.split("**")
		html = "".join(f"<strong>{escape_html(text(p))}</strong>" if i % 2 else escape_html(p) for i, p in enumerate(parts))
		return re.sub(r"\d\d-\d\d-\d{4}", r'<span style="white-space:nowrap">\g<0></span>', html)

	return [words(demo) for demo in DEMOS.get(name, [])]
