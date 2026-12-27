"""The animations of the settings guide: a small screen that fills in by itself, step by step.

A demo is data only; ``public/js/settings_guide/player.js`` plays it. Its screens are made of blocks
with an id, and a step says what happens to them:

- ``say``: the caption, ``at``: where the pointer clicks, ``screen``: the screen it happens on
- ``put``: {id: value} typed, chosen or ticked, ``show`` / ``hide``: blocks that appear or go

A text is either (Arabic, English), or one English name that is on the desk: whoever has the desk in
Arabic reads that name as their screen writes it, like the rest of the guide."""

from frappe.utils import escape_html

# ---------------------------------------------------------------------------------- the blocks


def field(id, label, value="", **more):
	return {"kind": "field", "id": id, "label": label, "value": value, **more}


def tick(id, label, value=0, **more):
	return {"kind": "tick", "id": id, "label": label, "value": value, **more}


def table(id, head, rows, **more):
	"""``rows``: [(row id, cells, hidden)]"""
	return {"kind": "table", "id": id, "head": head, "rows": [{"id": r[0], "cells": r[1], "hidden": len(r) > 2} for r in rows], **more}


def bars(id, items, **more):
	"""``items``: [(id, label, percent of the longest, text)], hidden until a step shows them"""
	return {"kind": "bars", "id": id, "items": [dict(zip(("id", "label", "size", "text"), i, strict=True)) for i in items], **more}


def line(id, points, **more):
	"""A line of time. ``points``: [(id, place in percent, title, text)], hidden until shown"""
	return {"kind": "line", "id": id, "points": [dict(zip(("id", "place", "label", "text"), p, strict=True)) for p in points], **more}


def note(id, text, color="blue", **more):
	return {"kind": "note", "id": id, "text": text, "color": color, "hidden": True, **more}


def button(id, label, main=False, **more):
	return {"id": id, "label": label, "main": main, **more}


def step(ar, en, **what):
	return {"say": (ar, en), **what}


AHMED, SARA, OMAR, KHALED = ("أحمد", "Ahmed"), ("سارة", "Sara"), ("عمر", "Omar"), ("خالد", "Khaled")
SAVE, SUBMIT = "Save", "Submit"

# ----------------------------------------------------------------------------------- the demos
# topic -> demos. ``section`` puts one inside the section with that anchor, instead of above them all

DEMOS = {
	"start": [
		{
			"title": ("شغّل رصيد الإجازات", "Turn the leave balance on"),
			"screens": {
				"settings": {
					"title": "KSA HR Settings",
					"buttons": [button("run", "Run Now"), button("save", SAVE, True)],
					"blocks": [
						tick("enabled", "Enabled"),
						field("type", "Annual Leave Type"),
						field("month", "Accrue From Month"),
						field("timing", "Add the Days", "End of the Month"),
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
						note("ok", ("21 ÷ 12 = 1.75، وبعد 5 سنين 30 ÷ 12 = 2.5", "21 ÷ 12 = 1.75, and after 5 years 30 ÷ 12 = 2.5"), "green"),
					],
				},
			},
			"steps": [
				step(
					"من **KSA HR Settings**، علّم **Enabled**، واختار **Annual Leave Type**، واكتب أول شهر النظام يحسبه.",
					"In **KSA HR Settings**, tick **Enabled**, choose the **Annual Leave Type** and enter the first month to calculate.",
					screen="settings", at="enabled", put={"enabled": 1, "type": ("إجازة سنوية", "Annual Leave"), "month": "01-01-2027"},
				),
				step(
					"أيام السنة جاهزة حسب نظام العمل: 21 يوم، و 30 بعد 5 سنين.",
					"The days of a year are filled in from the Labor Law: 21, and 30 after 5 years.",
					at="first", mark=["first", "after"],
				),
				step(
					"اختار الأيام تنزل إمتى من **Add the Days**.",
					"Choose when the days are added in **Add the Days**.",
					at="timing", put={"timing": "End of the Month"},
				),
				step(
					"سيب **Mode** على **Preview** واحفظ، ودوس **Run Now**. مفيش رصيد بيتغير لسه.",
					"Leave **Mode** on **Preview**, save, and press **Run Now**. No balance changes yet.",
					at="run", mark=["mode"],
				),
				step(
					"راجع الأرقام في **Accrual Statement**.",
					"Check the numbers in the **Accrual Statement**.",
					screen="statement", show=["r1", "r2", "ok"],
				),
				step(
					"مظبوطة؟ حوّل **Mode** لـ **Live** واحفظ. من هنا النظام بيضيف الأيام لوحده.",
					"All correct? Set **Mode** to **Live** and save. From now on the days are added by themselves.",
					screen="settings", at="mode", put={"mode": "Live"},
				),
			],
		},
		{
			"section": "email",
			"title": ("اختار الإيميل اللي بيبعت", "Choose the email that sends"),
			"screens": {
				"settings": {
					"title": "KSA HR Settings",
					"buttons": [button("save", SAVE, True)],
					"blocks": [
						field("account", "Send From"),
						field("to", ("بيوصل لـ", "Sent to"), ("كل مدير موارد بشرية", "Every HR Manager"), flat=True),
						tick("contracts", "Contracts and Probations"),
						tick("documents", "Residency and Documents"),
						{"kind": "button", **button("test", "Send Me a Test Email")},
						note("sent", ("رسالة التجربة وصلت من: HR Alerts", "The test email arrived from: HR Alerts"), "green"),
					],
				},
			},
			"steps": [
				step("في تاب **Email**، اختار الحساب المرسل من **Send From**.", "On the **Email** tab, choose the sender in **Send From**.", screen="settings", at="account", put={"account": "HR Alerts"}),
				step("علّم على التنبيهات اللي عايزها توصل بالإيميل كمان.", "Tick the alerts that should also arrive by email.", at="contracts", put={"contracts": 1, "documents": 1}),
				step("احفظ.", "Save.", at="save"),
				step("دوس **Send Me a Test Email** واتأكد إن الرسالة وصلت.", "Press **Send Me a Test Email** and check that it arrives.", at="test", show=["sent"]),
			],
		},
	],
	"leave": [
		{
			"title": ("إمتى الأيام بتنزل؟ الأربع اختيارات", "When are the days added? The four choices"),
			"screens": {
				"balance": {
					"title": ("الرصيد يوم 20 فبراير", "The balance on 20 February"),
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
						note("same", ("المجموع في السنة واحد في الأربعة: 21 يوم", "The total of the year is the same in all four: 21 days"), "green"),
					],
				},
			},
			"steps": [
				step("موظف ليه 21 يوم في السنة، ومتعين يوم 15، ورصيده صفر يوم 1 يناير. رصيده كام يوم 20 فبراير؟", "An employee with 21 days a year, who joined on a 15th, starts January with zero. What is the balance on 20 February?", screen="balance"),
				step("**End of the Month**: يناير بس، لأن فبراير لسه ماخلصش.", "**End of the Month**: January only, because February has not ended.", show=["end"]),
				step("**Start of the Month**: يناير وفبراير، من أول يوم فيهم.", "**Start of the Month**: January and February, from their first day.", show=["start"]),
				step("**Joining Day of Each Month**: من 1 يناير لـ 14 فبراير.", "**Joining Day of Each Month**: 1 January to 14 February.", show=["joining"]),
				step("**Every Day**: من 1 يناير لـ 19 فبراير، كل ليلة نصيب يومها.", "**Every Day**: 1 January to 19 February, a share every night.", show=["daily"]),
				step("اختار اللي يناسبك. آخر السنة الرصيد واحد.", "Choose what suits you. At the end of the year the balance is the same.", show=["same"]),
			],
		},
	],
	"tickets": [
		{
			"title": ("تذكرة للموظف وعائلته، من السياسة للحجز", "A ticket for the family, from policy to booking"),
			"screens": {
				"policy": {
					"title": "KSA Ticket Policy",
					"buttons": [button("save", SAVE, True)],
					"blocks": [
						field("years", "Every N Years"),
						field("valid", "Valid For (Months)", "12"),
						tick("spouse", "Covers Spouse"),
						tick("children", "Covers Children"),
						table("fares", ["Destination", ("بالغ", "Adult"), ("طفل", "Child")], [("fare", [("القاهرة", "Cairo"), "2,000", "1,500"], 1)]),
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
			"steps": [
				step("السياسة بتقول: تذكرة كل كام سنة، ولمين، وبكام.", "The policy says how often there is a ticket, for whom, and at what fare.", screen="policy", at="years", put={"years": "1", "spouse": 1, "children": 1}, show=["fare"]),
				step("في ملف الموظف: السياسة، والوجهة، وأفراد العائلة. الاستحقاق بيظهر لوحده في ميعاده.", "On the employee: the policy, the destination and the family. The entitlement appears by itself on its date.", screen="employee", at="policy", put={"policy": ("الموظفين - سنوي", "Staff - Yearly"), "destination": ("القاهرة", "Cairo")}, show=["sara", "omar"]),
				step("الموظف بيطلب التذكرة ويختار **Who Is Travelling**، والمسافرين والتكلفة بيتحسبوا لوحدهم.", "The employee requests the ticket and chooses **Who Is Travelling**. The travellers and the cost follow.", screen="request", at="who", put={"who": "Employee and Family", "total": "5,500"}, show=["t1", "t2", "t3"]),
				step("بيبعت الطلب للموافقة.", "The request goes for approval.", at="send", put={"status": "Pending Approval"}, hide=["send"], show=["approve"]),
				step("**HR Manager** بيوافق.", "The **HR Manager** approves it.", at="approve", put={"status": "Approved"}, hide=["approve"]),
				step("بعد الحجز، HR بتكتب رقم التذكرة.", "After booking, HR writes the ticket number.", at="booking", put={"booking": "SV-305-7721", "status": "Issued"}),
			],
		},
	],
	"contract": [
		{
			"title": ("سجّل العقد الحالي لموظف قديم", "Record the current contract of an existing employee"),
			"screens": {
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
						field("from", "From"),
						field("to", "To"),
						field("first", "First Contract Started On", "01-06-2018"),
						field("renewed", "Times Renewed", "0"),
						field("structure", "Salary Structure"),
						table(
							"amounts",
							["Item", "Monthly Amount"],
							[("basic", ["Basic Salary (Base)", {"id": "base", "value": "0"}]), ("housing", [("السكن", "Housing"), {"id": "housing_amount", "value": "0"}]), ("transport", [("النقل", "Transport"), {"id": "transport_amount", "value": "0"}])],
							label="Salary Amounts",
						),
					],
				},
				"pay": {
					"title": "KSA Employment Contract",
					"blocks": [
						table("earnings", ["Earnings", ""], [("e1", [("الأساسي", "Basic"), "8,000"], 1), ("e2", [("السكن", "Housing"), "2,000"], 1), ("e3", [("النقل", "Transport"), "600"], 1), ("e4", ["Total Earnings", "10,600"], 1)]),
						table("deductions", ["Deductions", ""], [("d1", [("التأمينات (على الشركة بس للمقيم)", "GOSI (paid by the company for a resident)"), "0"], 1)]),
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
							],
						),
						note("done", ("اتعمل تعيين الراتب، واتحدّث ملف الموظف", "The salary is assigned and the employee is updated"), "green"),
					],
				},
			},
			"steps": [
				step("افتح تقرير العقود واختار **Employees Without a Contract**.", "Open the contracts report and choose **Employees Without a Contract**.", screen="report", at="show", put={"show": "Employees Without a Contract"}, show=["khaled", "ahmed"]),
				step("افتح الموظف. اتأكد إن **Date of Joining** هو التعيين الأصلي، ودوس **Contract**.", "Open the employee. Check that **Date of Joining** is the original one, and press **Contract**.", screen="employee", at="contract", mark=["joined"]),
				step("اكتب تواريخ العقد الحالي بس. العقود القديمة مابتتسجلش.", "Enter the dates of the current contract only. The old contracts are not entered.", screen="contract", at="from", put={"from": "01-06-2026", "to": "31-05-2028"}),
				step("اكتب **Times Renewed**: اتجدد كام مرة قبل كده.", "Enter **Times Renewed**: how often it was renewed so far.", at="renewed", put={"renewed": "4"}),
				step("مالوش راتب على النظام؟ اختار هيكل الراتب، والجدول بيجيب المبالغ اللي الهيكل محتاجها. اكتبها.", "No salary in the system yet? Choose the salary structure. The table lists the amounts it needs, and you type them.", at="structure", put={"structure": ("راتب شهري", "Monthly Pay"), "base": "8,000", "housing_amount": "2,000", "transport_amount": "600"}),
				step("الاستحقاقات والاستقطاعات والصافي بيتحسبوا قدامك.", "The earnings, the deductions and the net salary are calculated in front of you.", screen="pay", show=["e1", "e2", "e3", "e4", "d1", "net"]),
				step("راجع اللي هيتغير قبل ما تعتمد.", "Check what will change before you submit.", screen="result", show=["c1", "c2", "c3"]),
				step("دوس **Submit**، وكل السجلات بتتعمل مرة واحدة.", "Press **Submit**, and every record is made at once.", at="submit", show=["done"], hide=["submit"]),
			],
		},
	],
	"salary": [
		{
			"title": ("مثال: راتب 9,000 وإجازة شهر", "Example: a wage of 9,000 and a month of leave"),
			"screens": {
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
								("dec", [("ديسمبر", "December"), "Leave Days Only", "14 × 300 = 4,200"], 1),
							],
						),
						bars("paid", [("before", ("قبل السفر", "Before the trip"), 100, "9,000 + 4,200 = 13,200"), ("later", ("مع رواتب ديسمبر", "With December's payroll"), 36, "9,000 − 4,200 = 4,800")]),
						note("total", ("المجموع 18,000: راتب شهرين بالظبط، ومفيش صرف مرتين", "18,000 in all: exactly two months, and nothing is paid twice"), "green"),
					],
				},
			},
			"steps": [
				step("الموظف مسافر يوم صرف رواتب نوفمبر، وراجع قبل رواتب ديسمبر.", "The employee is away on November's payday and back before December's.", screen="leave", show=["go", "payday", "back"]),
				step("من الإجازة المعتمدة، دوس **Pay Salary in Advance**.", "In the approved leave, press **Pay Salary in Advance**.", at="pay"),
				step("النظام بيقترح لكل شهر: نوفمبر كله، ومن ديسمبر أيام الإجازة بس.", "The system suggests a choice for each month: all of November, and only the leave days of December.", screen="pay", show=["nov", "dec"]),
				step("الموظف بياخد 13,200 قبل ما يسافر.", "The employee gets 13,200 before the trip.", show=["before"]),
				step("ومع رواتب ديسمبر بياخد الباقي: 4,800.", "The rest, 4,800, comes with December's payroll.", show=["later"]),
				step("المجموع زي ما هو، بس اتصرف بدري.", "The total is the same, only earlier.", show=["total"]),
			],
		},
	],
	"leaving": [
		{
			"title": ("مثال: 7 سنين خدمة وأجر 10,000", "Example: 7 years of service and a wage of 10,000"),
			"screens": {
				"award": {
					"title": ("مكافأة نهاية الخدمة", "End-of-service award"),
					"blocks": [
						bars("years", [("five", ("أول 5 سنين", "The first 5 years"), 56, "5 × 5,000 = 25,000"), ("two", ("السنتين بعدهم", "The 2 years after"), 45, "2 × 10,000 = 20,000"), ("all", ("المكافأة كاملة", "The full award"), 100, "45,000")]),
						field("month", ("مخصص الشهر اللي بعده", "The provision of the next month"), "", flat=True, hidden=True),
						note("resigned", ("لو استقال، وانت مشغّل «حسب سبب ترك العمل»: التلتين = 30,000", "If they resign and you use By the Reason for Leaving: two thirds = 30,000"), "orange"),
					],
				},
			},
			"steps": [
				step("أول 5 سنين: نص شهر عن كل سنة.", "The first 5 years: half a month for each year.", screen="award", show=["five"]),
				step("بعدهم: شهر كامل عن كل سنة.", "After them: a full month for each year.", show=["two"]),
				step("المكافأة كلها 45,000.", "The whole award is 45,000.", show=["all"]),
				step("كل شهر، **EOSB Provision** بيقيّد الفرق بس: 10,000 ÷ 12.", "Every month, **EOSB Provision** books only the difference: 10,000 ÷ 12.", show=["month"], put={"month": "833.33"}),
				step("الاستقالة ممكن تقلل المكافأة: أكتر من 5 سنين وأقل من 10 = التلتين.", "A resignation can lower the award: more than 5 years and less than 10 = two thirds.", show=["resigned"]),
			],
		},
	],
	"insurance": [
		{
			"title": ("تأمينات الشهر في 4 خطوات", "The insurance of a month in 4 steps"),
			"screens": {
				"settings": {
					"title": "KSA HR Settings",
					"buttons": [button("save", SAVE, True)],
					"blocks": [field("wage", "Components GOSI Is Calculated On"), {"kind": "button", **button("find", "Find Them for Me")}],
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
							[("s1", [AHMED, "10,000", "975 (9.75%)", "1,175 (11.75%)"], 1), ("s2", [KHALED, "10,000", "0", "200 (2%)"], 1)],
						),
						note("sum", ("على الشركة 1,375. آخر يوم للسداد: 15 في الشهر الجاي", "The company pays 1,375. The last day to pay: the 15th of the next month"), "orange"),
						note("draft", ("اتعمل قيد مسودة، والمحاسب بيراجعه ويعتمده", "A draft entry is made, and the accountant checks and submits it"), "green"),
					],
				},
			},
			"steps": [
				step("اختار المكونات اللي التأمينات بتتحسب عليها: عادةً الأساسي والسكن. **Find Them for Me** بيدوّر عليهم.", "Choose the components GOSI is calculated on: normally basic and housing. **Find Them for Me** looks for them.", screen="settings", at="find", put={"wage": ("الأساسي + السكن", "Basic + Housing")}),
				step("في ملف الموظف، الرقم اللي أوله 1 سعودي، واللي أوله 2 مقيم.", "On the employee, a number that starts with 1 is Saudi and with 2 is a resident.", screen="employee", at="id", put={"id": "1xxxxxxxxx", "group": "Saudi"}),
				step("آخر الشهر افتح **KSA Social Insurance**: نصيب كل موظف ونصيب الشركة. أحمد سعودي، وخالد مقيم.", "At the end of the month open **KSA Social Insurance**: the two shares of each employee. Ahmed is Saudi and Khaled is a resident.", screen="report", show=["s1", "s2", "sum"]),
				step("دوس **Entry for the Employer Share** لنصيب الشركة.", "Press **Entry for the Employer Share** for the company's share.", at="entry", show=["draft"]),
			],
		},
	],
	"residency": [
		{
			"title": ("إقامة بتنتهي 01-06-2027: من التنبيه للتجديد", "An Iqama that ends on 01-06-2027: from the alert to the renewal"),
			"screens": {
				"alerts": {
					"title": ("تنبيهات إقامة خالد", "The alerts for Khaled's Iqama"),
					"blocks": [
						line("time", [("one", 14, "02-04-2027", ("قبلها بـ 60 يوم", "60 days before")), ("two", 47, "18-05-2027", ("قبلها بـ 14 يوم", "14 days before")), ("three", 80, "01-06-2027", ("يوم الانتهاء", "The day it ends"))]),
						note("bell", ("إقامة خالد هتنتهي يوم 01-06-2027", "The Iqama of Khaled ends on 01-06-2027"), "orange"),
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
			"steps": [
				step("قبل الانتهاء بـ 60 يوم، كل **HR Manager** بيوصله تنبيه.", "60 days before the end, every **HR Manager** gets an alert.", screen="alerts", show=["one", "bell"]),
				step("لو ماتجددتش: تنبيه تاني قبلها بـ 14 يوم، وأخير يوم ما تنتهي.", "Not renewed? A second alert 14 days before, and the last one on the day it ends.", show=["two", "three"]),
				step("جددتها في أبشر أو مقيم؟ دوس **Renew**، واكتب التاريخ الجديد والتكلفة.", "Renewed it in Absher or Muqeem? Press **Renew** and enter the new date and the cost.", screen="renewal", at="new", put={"new": "01-06-2028", "cost": "650"}),
				step("دوس **Submit**. التاريخ بيتحدّث، وتاريخ التجديد وتكلفته بيفضلوا محفوظين.", "Press **Submit**. The date is updated, and the history and cost of the renewal are kept.", at="submit", show=["done"], hide=["submit"]),
			],
		},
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
			return {k: words(v, k) for k, v in value.items()}
		if isinstance(value, list) and key in ("head", "cells"):
			return [words(v) if isinstance(v, dict) else text(v) for v in value]
		if isinstance(value, list):
			return [words(v) for v in value]
		if key == "say":
			return caption(text(value))
		return text(value) if key in NAMES else value

	def caption(value):
		"""``**name**`` is a name on the screen, as in the guide's own text."""
		parts = value.split("**")
		return "".join(f"<strong>{escape_html(text(p))}</strong>" if i % 2 else escape_html(p) for i, p in enumerate(parts))

	return [words(demo) for demo in DEMOS.get(name, [])]
