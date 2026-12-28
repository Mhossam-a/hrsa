"""The wording of the printed job offer, in Arabic and English side by side. The Labor Law has no form
for an offer, so it follows the clauses of the unified contract that comes after it."""

import frappe

from ksa_leave_tickets.contracts.clauses import number, para, row, section, v, wage_lines, written
from ksa_leave_tickets.contracts.company import COMPANY
from ksa_leave_tickets.contracts.document import DESIGNATION
from ksa_leave_tickets.insurance import NON_SAUDI
from ksa_leave_tickets.offers import OFFER
from ksa_leave_tickets.printing import few_or_many, is_arabic


def paper(f):
	name = f.company.names
	return frappe._dict(
		title=("عرض عمل", "Job Offer"),
		company=f.company,
		intro=(
			f"تحية طيبة وبعد، يسر {v(name[0] or '')} أن تعرض عليكم العمل لديها في وظيفة ({v(f.title[0] or '')})، وفق البيانات والشروط الآتية:",
			f"Greetings. {v(name[1] or '')} is pleased to offer you the position of ({v(f.title[1] or '')}), on the terms stated below:",
		),
		sections=number(sections(f)),
		offered=[row(ar, en, value) for ar, en, value in f.offered],
		terms=f.terms,
		accept=(
			"اطلعت على هذا العرض، وأقبله بما ورد فيه من بيانات وشروط.",
			"I have read this offer, and I accept it with the information and terms stated in it.",
		),
		signs=signs(f),
	)


def sections(f) -> list:
	return [about(f), position(f), wage(f), benefits(f), conditions(f)]


def about(f):
	return section(
		"بيانات العرض",
		"Offer Information",
		[
			row("رقم العرض", "Offer No.", f.number),
			row("تاريخ العرض", "Offer Date", f.date),
			row("العرض صالح حتى", "Valid Until", f.valid, fix=(OFFER, "offer_valid_till")),
			row("اسم المرشح", "Candidate", *f.names),
			row("الجنسية", "Nationality", *f.nationality, fix=(OFFER, "ksa_nationality")),
			row("رقم الهوية أو الإقامة", "ID or Iqama No.", f.id_number),
			row("رقم الجوال", "Mobile Number", f.mobile),
			row("البريد الإلكتروني", "E-mail", f.email),
		],
		needs=[
			pair
			for pair, name in (((COMPANY, "name_ar"), f.company.names[0]), ((OFFER, "ksa_other_name"), f.names[0]))
			if name and not is_arabic(name)
		],
	)


def position(f):
	w = f.work
	kind = ("محدد المدة", "Fixed-term") if f.fixed else ("غير محدد المدة", "Open-ended")
	if f.length:
		kind = (f"{kind[0]}، {f.length[0]}", f"{kind[1]}, {f.length[1]}")
	hours = (f"{w.hours} {w.hours_word} يومياً", f"{w.hours} hours a day")
	if w.rest:
		hours = (f"{w.days} {few_or_many(w.days, 'أيام', 'يوماً')} أسبوعياً، {hours[0]}", f"{w.days} days a week, {hours[1]}")
	probation = (f"{f.probation} يوماً", f"{f.probation} days") if f.probation else ("لا توجد", "None")
	if not f.agreed:
		kind, probation = (None, None), probation if f.probation else (None, None)
	# Article 75: a fixed-term contract ends with its term
	notice = (f"{f.notice_employee} يوماً منكم، و{f.notice_company} من المنشأة", f"{f.notice_employee} days by you, {f.notice_company} by the company")
	return section(
		"الوظيفة",
		"The Position",
		[
			row("المسمى الوظيفي", "Job Title", *f.title),
			row("الإدارة", "Department", *f.department),
			row("المدير المباشر", "Reports To", *f.boss),
			row("مقر العمل", "Work Location", f.city or f.company.city, fix=(OFFER, "ksa_work_city")),
			row("تاريخ مباشرة العمل", "Starting Date", f.start, fix=(OFFER, "date_of_joining")),
			row("نوع العقد ومدته", "Contract Type and Length", *kind, fix=(OFFER, "ksa_contract_type")),
			row("مدة التجربة", "Probation", *probation),
			None if f.fixed else row("مدة الإشعار", "Notice Period", *notice),
			row("أيام العمل وساعاته", "Working Days and Hours", *hours),
			row("الراحة الأسبوعية", "Weekly Rest", *(w.rest_names if w.rest else (None, None)), fix=None if w.holidays else (OFFER, "holiday_list")),
		],
		needs=((DESIGNATION, "ksa_other_name"),) if f.title[0] and not is_arabic(f.title[0]) else (),
	)


def wage(f):
	w = f.wage
	currency = ("ريال سعودي", "Saudi Riyals") if (w.currency or "SAR") == "SAR" else (w.currency, w.currency)
	# with nothing to deduct, the net would only repeat the total
	lines = [x for x in wage_lines(w) if x and (w.gosi or x.key != "net")]
	table = para(f"يصرف لكم الأجر الآتي كل شهر ({currency[0]}):", f"You are paid the following wage every month ({currency[1]}):", parts=lines, table="wage")
	if w.gosi:
		table.after = (
			"اشتراك التأمينات محسوب بالنسبة المقررة في تاريخ هذا العرض، ويتغير الصافي إذا تغيرت.",
			"The social insurance is worked out at the rate in force on the date of this offer. The net wage changes if it does.",
		)
	return section("الأجر", "Wage", paras=[table], needs=() if w.total or w.problem else ((OFFER, "salary_structure"),), plain=1)


def benefits(f):
	x = f.leave
	days = ("يوماً تقويمياً", "calendar days") if x.calendar else ("يوم عمل", "working days")
	more = (
		f"، تزاد إلى ({v(x.later)}) بعد ({v(x.years)}) سنوات متصلة في الخدمة" if x.later else "",
		f", and ({v(x.later)}) after ({v(x.years)}) consecutive years of service" if x.later else "",
	)
	return section(
		"المزايا والإجازات",
		"Benefits and Leave",
		paras=[
			para(
				f"إجازة سنوية مدفوعة الأجر مدتها ({v(x.days)}) {days[0]} عن كل سنة{more[0]}.",
				f"A paid annual leave of ({v(x.days)}) {days[1]} each year{more[1]}.",
			),
			para(
				"العطل الرسمية، والإجازة المرضية، والإجازات الأخرى المقررة في نظام العمل.",
				"Official holidays, sick leave, and the other leaves stated in the Labor Law.",
			),
			para(
				"تأمين صحي لكم ولأفراد أسرتكم المشمولين، وفق نظام الضمان الصحي التعاوني.",
				"Health insurance for you and your eligible family members, under the Cooperative Health Insurance Law.",
			),
			para(
				"التسجيل في المؤسسة العامة للتأمينات الاجتماعية، ومكافأة نهاية الخدمة، وفق الأنظمة.",
				"Registration with the General Organization for Social Insurance, and the end-of-service award, as the laws state.",
			),
			f.tickets and para(f"{written(f.tickets.ar)}.", f"{written(f.tickets.en)}."),
			f.group == NON_SAUDI
			and para(
				"تتحمل المنشأة رسوم الاستقدام أو نقل الخدمات، ورسوم الإقامة ورخصة العمل وتجديدهما، وتذكرة العودة إلى بلدكم بعد انتهاء العلاقة، وفق المادة (40) من نظام العمل.",
				"The company pays the fees of the recruitment or the transfer of services, of the Iqama and the work permit and their renewal, and the ticket back to your country after the relationship ends, as stated in Article (40) of the Labor Law.",
			),
			*(para(written(x.ar), written(x.en)) for x in f.benefits),
		],
	)


def conditions(f):
	return section(
		"شروط العرض",
		"Conditions of the Offer",
		paras=[
			f.valid
			and para(
				f"يسري هذا العرض حتى نهاية يوم ({v(f.valid)})، وينتهي إذا لم تصلنا موافقتكم الموقعة قبل ذلك.",
				f"This offer is valid until the end of ({v(f.valid)}), and lapses if your signed acceptance does not reach us before then.",
			),
			para(
				"يتوقف التعيين على تقديم المستندات والمؤهلات المطلوبة وصحتها، واجتياز الفحص الطبي إذا طلبته المنشأة.",
				"The appointment depends on the required documents and qualifications being provided and genuine, and on passing a medical examination if the company asks for one.",
			),
			f.group == NON_SAUDI
			and para(
				"ويتوقف كذلك على صدور تأشيرة العمل أو اكتمال نقل الخدمات، وعلى إصدار رخصة العمل والإقامة.",
				"It also depends on the work visa being issued or the transfer of services being completed, and on the work permit and the Iqama being issued.",
			),
			para(
				"بعد قبول العرض يبرم الطرفان عقد عمل بالشروط الواردة فيه، وتوثقه المنشأة على منصة قوى. ولا يغني هذا العرض عن العقد.",
				"Once the offer is accepted, both parties sign an employment contract on these terms, and the company documents it on the Qiwa platform. This offer does not replace the contract.",
			),
			para(
				"يطبق نظام العمل ولائحته التنفيذية على ما لم يرد في هذا العرض. وإذا اختلف النصان العربي والإنجليزي، فيعتد بالنص العربي.",
				"The Labor Law and its Executive Regulations apply to what is not stated in this offer. If the Arabic and the English texts differ, the Arabic text prevails.",
			),
		],
	)


def signs(f):
	c = f.company
	tall = lambda *names: frappe._dict(row(*names, None, by_hand=1), tall=1)  # noqa: E731
	date = row("التاريخ", "Date", None, by_hand=1)
	return [
		frappe._dict(
			ar="عن المنشأة", en="For the Company",
			rows=[
				row("الاسم", "Name", c.signatory_name, fix=(COMPANY, "signatory_name")),
				row("الصفة", "Position", c.signatory_capacity, fix=(COMPANY, "signatory_capacity")),
				frappe._dict(tall("التوقيع والختم", "Signature and Stamp"), image=f.signature),
				date,
			],
		),
		frappe._dict(
			ar="المرشح", en="Candidate",
			rows=[
				row("الاسم", "Name", f.names[0], by_hand=1),
				row("الهوية أو الجواز", "ID or Passport", f.id_number, by_hand=1),
				tall("التوقيع", "Signature"),
				date,
			],
		),
	]
