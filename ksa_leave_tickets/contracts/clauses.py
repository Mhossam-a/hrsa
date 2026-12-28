"""The wording of the printed contract: the unified form of the Ministry of Human Resources (annex 5 of
the Executive Regulations of the Labor Law, April 2025), with its sixteen clauses in their order.

The form is made for the ministry's platform. On paper these differ from it:
- 3.13 (the contract is an enforceable instrument) is true only after documenting it there, so the
  paper says that the employer documents it;
- 1.14 and 2.14 let the parties notify each other outside the platform until then;
- 10.14 speaks of two signed originals (Article 51 of the law) instead of electronic copies;
- 1.15 says how the contract ends, one of the additional terms the form itself suggests.

Paragraphs number themselves, because some are printed only when they apply. ``§key§`` in a text
becomes the number of the paragraph with that key."""

import re

import frappe
from markupsafe import escape

from ksa_leave_tickets.contracts import CHANGE, RENEWAL
from ksa_leave_tickets.insurance import NON_SAUDI, SAUDI
from ksa_leave_tickets.printing import is_arabic, money, shown

EMPLOYEE, DESIGNATION = "Employee", "Designation"
COMPANY, CONTRACT = "KSA Company Details", "KSA Employment Contract"


# -------------------------------------------------------------------------------- how it is written


def v(value) -> str:
	return shown(value, "b")


def row(ar, en, value, value_en=None, fix=None, by_hand=0):
	"""A line of a table. An empty one is printed as dots when somebody has to fill it: ``fix`` is the
	(DocType, field) where it belongs, ``by_hand`` is written on the paper. The others are left out."""
	return frappe._dict(
		ar=ar, en=en, value=value and shown(value), value_en=shown(value_en) if value_en and value_en != value else "",
		fix=fix, blank=bool(fix or by_hand),
	)


def para(ar, en, key=None, parts=(), **more):
	return frappe._dict(ar=ar, en=en, key=key, parts=[x for x in parts if x], **more)


def section(ar, en, rows=(), paras=(), needs=(), **more):
	"""``needs``: the (DocType, field) of what is missing in the paragraphs."""
	return frappe._dict(
		ar=ar, en=en, rows=[r for r in rows if r and (r.value or r.blank)], paras=[x for x in paras if x], needs=needs, **more
	)


def number(sections):
	"""The numbers of the sections and their paragraphs, then the references between them."""
	keys = {}

	def walk(paras, above):
		for n, x in enumerate(paras, 1):
			path = [*above, n]
			x.no_ar, x.no_en = ".".join(map(str, reversed(path))), ".".join(map(str, path))
			x.level = len(path)
			if x.key:
				keys[x.key] = x
			walk(x.parts, path)

	def settle(paras):
		for x in paras:
			x.ar = re.sub(r"§(\w+)§", lambda m: f'<span dir="ltr">{keys[m[1]].no_ar}</span>', x.ar)
			x.en = re.sub(r"§(\w+)§", lambda m: keys[m[1]].no_en, x.en)
			settle(x.parts)

	for n, s in enumerate(sections, 1):
		s.no = n
		walk(s.paras, [n])
	for s in sections:
		settle(s.paras)
		s.lines = list(one_by_one(s.paras))
	return sections


def one_by_one(paras):
	"""The paragraphs with what is under them, except what is drawn as a table."""
	for x in paras:
		yield x
		if not x.table:
			yield from one_by_one(x.parts)


def paper(f):
	kind = ("محدد المدة", "Fixed-term") if f.fixed else ("غير محدد المدة", "Open-ended")
	out = frappe._dict(
		title=(f"عقد عمل {kind[0]}", f"{kind[1]} Employment Contract"),
		intro=None,
		sections=number(sections(f)),
		company=f.company,
		signs=signs(f),
	)
	out.last_lines = out.sections[-1].lines[-2:]  # stay with the signatures, so nobody signs an empty page
	if f.action == CHANGE and f.previous:
		out.title = ("ملحق تعديل عقد عمل", "Amendment to the Employment Contract")
		out.intro = (
			f"اتفق الطرفان على تعديل العقد رقم ({v(f.previous)}) اعتباراً من ({v(f.from_date)})، وتصير شروط العقد بعد التعديل كما يلي:",
			f"The Parties agree to amend contract No. ({v(f.previous)}) as of ({v(f.from_date)}). After the amendment, the terms of the contract are as follows:",
		)
	elif f.action == RENEWAL and f.previous:
		out.intro = (
			f"هذا العقد تجديد للعقد رقم ({v(f.previous)})"
			+ (f"، وقد بدأ أول عقد بين الطرفين بتاريخ ({v(f.first_start)})." if f.first_start else "."),
			f"This contract renews contract No. ({v(f.previous)})"
			+ (f". The first contract between the Parties started on ({v(f.first_start)})." if f.first_start else "."),
		)
	return out


def signs(f):
	c, x = f.company, f.person
	common = [
		row("التوقيع", "Signature", None, by_hand=1),
		row("التاريخ", "Date", None, by_hand=1),
	]
	common[0].tall = 1
	return [
		frappe._dict(
			ar="الطرف الأول", en="First Party",
			rows=[
				row("الاسم", "Name", c.signatory_name, by_hand=1),
				row("الصفة", "Capacity", c.signatory_capacity, by_hand=1),
				*common,
				frappe._dict(row("الختم", "Stamp", None, by_hand=1), tall=1),
			],
		),
		frappe._dict(
			ar="الطرف الثاني", en="Second Party",
			rows=[row("الاسم", "Name", x.names[0], by_hand=1), row("رقم الهوية", "ID No.", x.id_number, by_hand=1), *common],
		),
	]


def sections(f) -> list:
	return [
		contract(f), first_party(f), second_party(f), job(f), period(f), probation(f), hours(f), leave(f), wage(f), bank(f),
		employer_duties(f), employee_duties(f), law(f), general(f), additional(f), appendix(f),
	]


# ------------------------------------------------------------------------- the data of the contract


def contract(f):
	return section(
		"بيانات العقد",
		"Contract Information",
		[
			row("رقم العقد", "Contract No.", f.number),
			row("رقم العقد في المنصة", "Contract No. on the Portal", f.portal_number),
			row(
				"نوع العقد من حيث مدته",
				"Contract Type",
				"عقد محدد المدة" if f.fixed else "عقد غير محدد المدة",
				"Fixed-term Contract" if f.fixed else "Open-ended Contract",
			),
			row("تاريخ إبرام العقد", "Contract Execution Date", f.signed_on, by_hand=1),
			row("تاريخ مباشرة العمل", "Starting Date", f.start),
			row("تاريخ نهاية العقد", "Contract End Date", f.end),
			row("مكان إبرام العقد", "Contract Execution Location", f.company.city, fix=(COMPANY, "city")),
		],
	)


def first_party(f):
	c = f.company
	return section(
		"بيانات الطرف الأول",
		"First Party's Information",
		[
			row("اسم المنشأة (صاحب العمل)", "Establishment Name (Employer)", *c.names),
			row("نوع المنشأة", "Establishment Type", *c.kind, fix=(COMPANY, "establishment_type")),
			row(
				"رقم المنشأة في وزارة الموارد البشرية والتنمية الاجتماعية",
				"Establishment HRSD ID",
				c.hrsd_number,
				fix=(COMPANY, "hrsd_number"),
			),
			row("الرقم الوطني الموحد", "Unified National No.", c.unified_number, fix=(COMPANY, "unified_number")),
			row("العنوان الوطني المختصر", "National Address", c.national_address, fix=(COMPANY, "national_address")),
			row("رقم هاتف المنشأة", "Establishment Phone Number", c.phone, fix=(COMPANY, "phone")),
			row("رقم الجوال", "Mobile Number", c.mobile),
			row("البريد الإلكتروني الرسمي للمنشأة", "Official Email of the Establishment", c.email, fix=(COMPANY, "email")),
			row(
				"يمثله في توقيع هذا العقد",
				"Signatory Representative",
				c.signatory_name,
				fix=(COMPANY, "signatory_name"),
			),
			row("رقم الهوية للممثل", "ID No.", c.signatory_id, fix=(COMPANY, "signatory_id")),
			row("صفته", "Capacity", c.signatory_capacity, fix=(COMPANY, "signatory_capacity")),
			row("مستند الصفة", "Document of Capacity", c.signatory_document),
		],
		needs=() if is_arabic(c.names[0]) else ((COMPANY, "name_ar"),),
		closing=("يشار إليه في هذا العقد بـ (الطرف الأول).", 'Hereinafter referred to as the ("First Party").'),
	)


def second_party(f):
	x = f.person
	resident = x.group not in (SAUDI, "GCC Citizen")
	return section(
		"بيانات الطرف الثاني",
		"Second Party's Information",
		[
			row("اسم العامل", "Employee Name", *x.names),
			row("الجنسية", "Nationality", *x.nationality, fix=(EMPLOYEE, "ksa_nationality")),
			row("نوع الهوية", "ID Type", *x.id_type),
			row("رقم الهوية", "ID No.", x.id_number, fix=(EMPLOYEE, "ksa_id_number")),
			row(
				"رقم الجواز",
				"Passport Number",
				x.passport if x.group != SAUDI else None,
				fix=(EMPLOYEE, "passport_number") if resident else None,
			),
			row("الجنس", "Gender", *x.gender, fix=(EMPLOYEE, "gender")),
			row("الحالة الاجتماعية", "Marital Status", *x.marital, fix=(EMPLOYEE, "marital_status")),
			row("تاريخ الميلاد", "Birth Date", x.birth, fix=(EMPLOYEE, "date_of_birth")),
			row(
				"العنوان الوطني المختصر" if x.national_address or not x.address else "العنوان",
				"National Address" if x.national_address or not x.address else "Address",
				x.national_address or x.address,
				fix=(EMPLOYEE, "ksa_national_address"),
			),
			row("رقم الجوال", "Mobile Number", x.mobile, fix=(EMPLOYEE, "cell_number")),
			row("البريد الإلكتروني", "E-mail", x.email, fix=(EMPLOYEE, "personal_email")),
		],
		needs=() if is_arabic(x.names[0]) else ((EMPLOYEE, "ksa_other_name"),),
		closing=("ويشار إليه في هذا العقد بـ (الطرف الثاني).", 'Hereinafter referred to as the ("Second Party").'),
		note=(
			"ويشار لهما معاً بـ (الأطراف أو الطرفان) أو (طرف أو الطرف) حسب السياق. وتعتبر البيانات المذكورة في البنود أعلاه (من 1 إلى 3) والملحق أدناه جزءاً لا يتجزأ من هذا العقد، ومفسراً ومكملاً له.",
			'Both Parties are, collectively, referred to as the "Parties" and, separately, as the "Party" as per the context. The data mentioned in the above clauses (1 to 3) and the appendix below are considered an integral part of this contract, interpreted and complementary to it.',
		),
	)


def job(f):
	return section(
		"المهنة ومعلومات العمل",
		"Profession & Work's Location",
		[
			row("المسمى الوظيفي", "Job Title", *f.title, fix=(EMPLOYEE, "designation")),
			row("نطاق العمل", "Work Domain", "داخل المملكة", "Inside KSA"),
			row("مقر العمل", "Work Location", f.city or f.company.city, fix=(CONTRACT, "work_city")),
			row("نوع عقد العمل", "Work Type", "عمل أصلي", "Original Contract"),
		],
		needs=((DESIGNATION, "ksa_other_name"),) if f.title[0] and not is_arabic(f.title[0]) else (),
	)


def bank(f):
	return section(
		"معلومات الحساب البنكي للطرف الثاني",
		"Second Party's Bank Account Information",
		[
			row("اسم البنك", "Bank Name", f.person.bank, fix=(EMPLOYEE, "bank_name")),
			row("رقم الآيبان", "IBAN", f.person.iban, fix=(EMPLOYEE, "iban")),
		],
	)


# ------------------------------------------------------------------- period, probation, hours, leave


def period(f):
	if not f.fixed:
		text = para(
			"يسري هذا العقد لمدة غير محددة تبدأ من تاريخ مباشرة العمل الوارد في البند رقم (1).",
			"This contract is valid for an indefinite period starting from the commencement date mentioned in Clause No. (1).",
		)
	elif f.renews:
		text = para(
			f"يسري هذا العقد لمدة {v(f.length[0])} تبدأ من تاريخ مباشرة العمل الوارد في البند رقم (1)، ويتجدد تلقائياً لمدة مماثلة، ما لم يخطر أحد الطرفين الطرف الآخر بعدم رغبته بالتجديد وذلك قبل ({v(f.renewal_notice)}) يوماً من تاريخ نهاية العقد في ({v(f.end)}).",
			f"This contract is valid for a period of {v(f.length[1])}, starting from the commencement date mentioned in Clause No. (1), and it will be automatically renewed for an equivalent period, unless one party notifies the other of their desire not to renew, at least ({v(f.renewal_notice)}) days before the contract end date of ({v(f.end)}).",
		)
	else:
		text = para(
			f"يسري هذا العقد لمدة {v(f.length[0])} تبدأ من تاريخ مباشرة العمل الوارد في البند رقم (1) وتنتهي بنهاية مدته بتاريخ ({v(f.end)}).",
			f"This contract is valid for a period of {v(f.length[1])}, starting from the commencement date mentioned in Clause No. (1) and ending on ({v(f.end)}).",
		)
	return section("مدة العقد", "Contract Period", paras=[text])


def probation(f):
	if not f.probation:
		return section(
			"مدة التجربة",
			"Probationary Period",
			paras=[para("لا يخضع الطرف الثاني لمدة تجربة.", "The Second Party is not subject to a probationary period.")],
		)
	return section(
		"مدة التجربة",
		"Probationary Period",
		paras=[
			para(
				f"يخضع الطرف الثاني لمدة تجربة محددة بـ ({v(f.probation)}) يوماً تبدأ من تاريخ مباشرة العمل، ولا يدخل في حسابها إجازة عيدي الفطر والأضحى وإجازة اليوم الوطني، وإجازة يوم التأسيس، والإجازة المرضية.",
				f"The Second Party is subject to a specified probationary period of ({v(f.probation)}) days, starting from the commencement date of work. The following days do not count towards this period: Eid al-Fitr, Eid al-Adha, National Day, Foundation Day, and sick leave.",
			),
			para(
				"يجوز لأي من الطرفين إنهاء هذا العقد خلال مدة التجربة.",
				"Either party may terminate this contract during the probationary period.",
			),
		],
	)


def hours(f):
	w = f.work
	days, rest = (v(w.days), v(w.rest)) if w.rest else ("......", "......")
	names = (f" ({v(w.rest_names[0])})", f" ({v(w.rest_names[1])})") if w.rest else ("", "")
	return section(
		"ساعات العمل والراحة الأسبوعية",
		"Work Hours & Weekly Rest",
		paras=[
			para(
				f"تحدد أيام العمل العادية بـ ({days}) أيام في الأسبوع وتحدد ساعات العمل اليومية بـ ({v(w.hours)}) {w.hours_word}، وعدد أيام الراحة الأسبوعية التي تحق للطرف الثاني ({rest}){names[0]}.",
				f"Normal working days shall be ({days}) days per week and working hours shall be ({v(w.hours)}) hours per day. In addition, the Second Party shall be entitled to ({rest}) rest day{'s' if w.rest != 1 else ''} per week{names[1]}.",
			)
		],
		needs=() if w.holidays else ((CONTRACT, "holiday_list"),),
	)


def leave(f):
	x = f.leave
	days = ("يوماً تقويمياً", "calendar days") if x.calendar else ("يوم عمل", "working days")
	more = (
		f"، تزاد إلى ({v(x.later)}) إذا أمضى ({v(x.years)}) سنوات متصلة في خدمة الطرف الأول" if x.later else "",
		f", increased to ({v(x.later)}) after ({v(x.years)}) consecutive years of service with the First Party" if x.later else "",
	)
	return section(
		"الإجازات السنوية",
		"Annual Leaves",
		paras=[
			para(
				f"يستحق الطرف الثاني عن كل عام إجازة سنوية مدفوعة الأجر مقدماً، ومدتها ({v(x.days)}) {days[0]}{more[0]}.",
				f"The Second Party shall be entitled to a pre-paid vacation of ({v(x.days)}) {days[1]}, each year{more[1]}.",
				key="annual",
			),
			para(
				"لا يسقط حق الطرف الثاني في الحصول على أجرة عن أيام الإجازات المستحقة التي لم يتمتع بها أثناء خدمته، ويستحق الطرف الثاني عوضاً مالياً مقابل أيام هذه الإجازات عند انتهاء خدمته لدى الطرف الأول.",
				"The Second Party's right to receive payment for accrued vacation days that were not taken during their service shall not be forfeited. The Second Party is entitled to financial compensation for these vacation days upon the termination of their service with the First Party.",
			),
			para(
				"للطرف الأول تحديد مواعيد الإجازة السنوية، كما للطرف الأول تأجيل الإجازة السنوية بعد نهاية سنة استحقاقها إذا اقتضت ظروف العمل ذلك لمدة لا تزيد على (90) يوماً، فإذا اقتضت ظروف العمل استمرار التأجيل وجب الحصول على موافقة العامل كتابة، على ألا يتعدى التأجيل نهاية السنة التالية لسنة استحقاق الإجازة.",
				"The First Party has the right to determine the dates of the annual leave, and the First Party has the right to postpone the annual leave after the end of its entitlement year if the work conditions require that for a period not exceeding (90) days. If work conditions necessitate further postponement, written consent from the employee shall be obtained, provided that the postponement does not extend beyond the end of the following year of the leave entitlement.",
			),
		],
	)


# -------------------------------------------------------------------------------- wage and benefits


def wage_lines(w) -> list:
	"""The wage as the unified form lists it. The job offer prints the same table."""
	if not w.total:  # dots, for whoever writes it by hand
		empty = (("الأجر الأساسي", "Basic Wage"), ("بدل السكن", "Housing Allowance"), ("بدل النقل", "Transportation Allowance"), ("إجمالي الأجر", "Total Wage"))
		return [para(ar, en) for ar, en in empty]
	detail = lambda n: "، ".join(f"{x[n]} {x[2]}" for x in w.others)  # noqa: E731
	return [
		para("الأجر الأساسي", "Basic Wage", amount=money(w.basic)),
		w.housing and para("بدل السكن", "Housing Allowance", amount=money(w.housing)),
		w.transport and para("بدل النقل", "Transportation Allowance", amount=money(w.transport)),
		w.other
		and para(
			"إجمالي بدلات نقدية أخرى", "Total Other Cash Allowances", amount=money(w.other), more_ar=detail(0), more_en=detail(1).replace("،", ",")
		),
		para("إجمالي الأجر", "Total Wage", amount=money(w.total), more_ar=w.total_words[0], more_en=w.total_words[1], strong=1),
		w.gosi
		and para(
			"استقطاع اشتراك المؤسسة العامة للتأمينات الاجتماعية",
			"Deduction for the General Organization for Social Insurance Subscription",
			amount=money(w.gosi),
			more_ar=f"يحسم بنسبة {w.rate}% وفق ما تقرره المؤسسة" if w.rate else "",
			more_en=f"Deducted at a rate of {w.rate}%, as set by the organization" if w.rate else "",
		),
		para("صافي الأجر", "Net Wage", key="net", amount=money(w.net), more_ar=w.net_words[0], more_en=w.net_words[1], strong=1),
	]


def wage(f):
	w = f.wage
	due = (
		(f"اليوم ({v(w.payday)}) من كل شهر ميلادي", f"Day ({v(w.payday)}) of each Gregorian month")
		if w.payday
		else ("آخر يوم من كل شهر ميلادي", "The last day of each Gregorian month")
	)
	currency = ("ريال سعودي", "Saudi Riyals") if (w.currency or "SAR") == "SAR" else (w.currency, w.currency)
	parts = [
		para(f"الأجر الشهري ({currency[0]}):", f"Monthly Wage ({currency[1]}):", key="wage", parts=wage_lines(w), table="wage"),
		para(
			f"يلتزم الطرف الأول بسداد صافي الأجر المستحق من خلال وسيلة السداد المعتمدة لدى وزارة الموارد البشرية والتنمية الاجتماعية. تاريخ الاستحقاق: {due[0]}.",
			f"The First Party is obligated to pay the net wage due through the payment method approved by the Ministry of Human Resources and Social Development (HRSD). Due Date: {due[1]}.",
		),
		f.benefits and para("المزايا العينية:", "In-kind Benefits:", key="kind", table="benefits", benefits=f.benefits),
	]
	return section(
		"الأجر والمزايا",
		"Wage & Benefits",
		paras=[
			para(
				"يدفع الطرف الأول للطرف الثاني الأجر والمزايا والبدلات في تاريخ الاستحقاق كما هو موضح أدناه:",
				"The First Party shall pay the Second Party the wages, benefits, and allowances on the due date as clarified below:",
				parts=parts,
			)
		],
		needs=() if w.total or w.problem else ((CONTRACT, "salary_structure"),),
	)


# --------------------------------------------------------------------------------- what each one owes


def employer_duties(f):
	return section(
		"التزامات الطرف الأول",
		"First Party's Obligations",
		paras=[
			para(
				"يلتزم الطرف الأول بدفع أجر الطرف الثاني حسب المذكور في البند (9)، وتوثيق الدفع عبر منصة الأجور المعتمدة لدى وزارة الموارد البشرية والتنمية الاجتماعية.",
				"The First Party shall pay the Second Party's wage mentioned in Clause No. (9) and document the payment via the wage Portal approved by the HRSD.",
			),
			f.benefits
			and para(
				"يلتزم الطرف الأول بتسليم المزايا العينية الواردة في الفقرة (§kind§) من البند رقم (9) لصالح الطرف الثاني في تاريخ الاستحقاق.",
				"The First Party shall provide the Second Party with the in-kind benefits mentioned in Paragraph No. (§kind§) of Clause No. (9) on the Due Date.",
			),
			para(
				"عند تكليف الطرف الثاني بساعات عمل إضافية، يلتزم الطرف الأول بتكليف الطرف الثاني بها كتابياً (أو إلكترونياً)، ويدفع الطرف الأول أجراً إضافياً عن ساعات العمل الإضافية يوازي أجر الساعة الإجمالي مضافاً إليه (50%) من أجر الساعة الأساسي، ويتم دفعه من خلال وسيلة الدفع المذكورة في البند رقم (9).",
				"When assigning the Second Party to additional working hours, the First Party is obligated to assign them to the Second Party in writing (or electronically), and the First Party pays an additional wage for the additional working hours equal to the total hourly wage plus (50%) of the basic hourly wage, to be paid through the payment method mentioned in Clause No. (9).",
				parts=[
					para(
						"يجوز للطرف الأول بموافقة الطرف الثاني كتابياً (أو إلكترونياً) أن يحتسب للطرف الثاني أيام إجازة تعويضية مدفوعة الأجر بدلاً عن الأجر المستحق للطرف الثاني لساعات العمل الإضافية وفقاً لأحكام اللائحة التنفيذية لنظام العمل.",
						"The First Party, with the written (or electronic) consent of the Second Party, may count paid compensatory leave days for the Second Party instead of the wages due for the additional working hours in accordance with the provisions of the Executive Regulations of the Labor Law.",
					),
					para(
						"يلتزم الطرف الأول بعدم تجاوز الحد الأعلى لساعات العمل الإضافية المحددة في نظام العمل ولائحته التنفيذية عند تكليف الطرف الثاني، ويجوز بموافقة الطرف الثاني كتابياً (أو إلكترونياً) زيادة عدد الساعات الإضافية عن الحد الأعلى.",
						"The First Party is obligated not to exceed the maximum limit of additional working hours specified in the Labor Law and its Executive Regulations when assigning the Second Party, and with the written (or electronic) consent of the Second Party, the number of additional hours may be increased beyond the maximum limit.",
					),
				],
			),
			para(
				"يلتزم الطرف الأول بتوفير العناية الصحية الوقائية والعلاجية للطرف الثاني مع مراعاة ما يوفره نظام الضمان الصحي التعاوني.",
				"The First Party shall provide the Second Party with preventive and curative health care in accordance with the regulations of the Cooperative Health Insurance Law.",
			),
			para(
				"يلتزم الطرف الأول بتسجيل الطرف الثاني لدى المؤسسة العامة للتأمينات الاجتماعية، وسداد الاشتراكات حسب أنظمتها.",
				'The First Party shall register the Second Party in the General Organization for Social Insurance ("GOSI") and fulfill the payments of contributions according to their systems.',
				parts=[
					f.person.group == NON_SAUDI
					and para(
						"يلتزم الطرف الأول بدفع رسوم استقدام الطرف الثاني، ورسوم الإقامة ورخصة العمل وتجديدهما وما يترتب على تأخير ذلك من غرامات يتسبب بها الطرف الأول، ورسوم تغيير المهنة، والخروج والعودة وتذكرة عودة الطرف الثاني إلى موطنه بعد انتهاء العلاقة بين الطرفين، ويستثنى من ذلك تكاليف عودة الطرف الثاني إلى بلده لعدم صلاحيته للعمل أو رغبته في العودة إلى بلده دون سبب مشروع.",
						"The First Party is obligated to pay the Second Party's recruitment fees, residency and work permit fees, and their renewal, as well as any fines resulting from delays caused by the First Party, fees for changing professions, exit and re-entry fees, and the return ticket for the Second Party to their home country after the termination of the relationship between the parties. This excludes the costs of the Second Party's return to their country due to unsuitability for work or their desire to return to their country without a valid reason.",
					)
				],
			),
			para(
				"يلتزم الطرف الأول بمنح الطرف الثاني الإجازة السنوية المنصوص عليها في الفقرة (§annual§)، والعطل الرسمية والإجازات المرضية والإجازات الأخرى المنصوص عليها في نظام العمل ولائحة تنظيم العمل المعتمدة من وزارة الموارد البشرية والتنمية الاجتماعية.",
				"The First Party shall grant the Second Party annual leave stipulated in Paragraph (§annual§), and official holidays, sick leaves, and other leaves stipulated in the Labor Law and the work policy approved by the Ministry of Human Resources and Social Development.",
			),
			para(
				"يلتزم الطرف الأول برد جميع ما أودعه لديه الطرف الثاني من شهادات أو وثائق خلال المدة المنصوص عليها في الفقرة (§settle§).",
				"The First Party shall return to the Second Party all certificates or documents that have been submitted during the period stipulated in Paragraph (§settle§) hereof.",
			),
			para(
				"يلتزم الطرف الأول بدفع أجر الطرف الثاني وتصفية حقوقه خلال أسبوع -كحد أقصى- من تاريخ انتهاء العقد، وفي حال الإنهاء من الطرف الثاني فيلتزم الطرف الأول بدفع أجر الطرف الثاني وتصفية حقوقه خلال مدة لا تزيد عن أسبوعين من تاريخ انتهاء العقد.",
				"The First Party shall pay the Second Party's wage and settle its entitlements within a maximum period of one week from the contract end date. If the Second Party ends the contract, the First Party shall settle all the Second Party's entitlements within a period not exceeding two weeks as of the Contract Termination Date.",
				key="settle",
			),
			para(
				"يلتزم الطرف الأول بدفع مكافأة نهاية الخدمة للطرف الثاني عند انتهاء العقد خلال المدة المنصوص عليها في الفقرة (§settle§)، ويستثنى من ذلك إنهاء العقد خلال مدة التجربة أو استقالة الطرف الثاني وخدمته تقل عن سنتين متتاليتين أو كان إنهاء العقد بحسب إحدى الحالات الواردة بالمادة (80) من نظام العمل.",
				"The First Party shall pay the Second Party an end-of-service remuneration upon the end of the contract within the period stipulated in Paragraph (§settle§), except for the termination of the contract during the probationary period, resignation by the Second Party with less than two consecutive years of service, or termination of the contract in accordance with any of the cases stated in Article (80) of the Labor Law.",
			),
			para(
				"يلتزم الطرف الأول بدفع جميع التكاليف والنفقات التي يتحملها الطرف الثاني في سبيل إنهاء المهمات المكلّف بها من قبل الطرف الأول.",
				"The First Party shall pay all the costs and expenses incurred by the Second Party to complete the tasks assigned by the First Party.",
			),
		],
	)


def employee_duties(f):
	return section(
		"التزامات الطرف الثاني",
		"Second Party's Obligations",
		paras=[
			para(
				"يلتزم الطرف الثاني بإنجاز العمل الموكل إليه؛ وفقاً لأصول المهنة، ووفقاً لتعليمات الطرف الأول، ما لم يكن في هذه التعليمات ما يخالف العقد، أو النظام، أو الآداب العامة، ولم يكن في تنفيذها ما يعرضه للخطر.",
				"The Second Party is obliged to finish the assigned work in accordance with the principles of the profession and the instructions of the First Party, if these instructions do not violate the contract, Law, or public morals, or have a potential danger.",
			),
			para(
				"يلتزم الطرف الثاني بأن يعتني عناية كافية بالأدوات، والمهمات المسندة إليه والخامات المملوكة للطرف الأول الموضوعة تحت تصرف الطرف الثاني، أو التي تكون في عهدته، وأن يعيد إلى الطرف الأول المواد غير المستهلكة.",
				"The Second Party is obliged to take adequate care of the tools and tasks assigned and the First Party's raw materials that are at the Second Party's disposal or are in his/her custody, and restore to the First Party the materials that were not used.",
			),
			para(
				"يلتزم الطرف الثاني بحسن السلوك والأخلاق أثناء العمل، والالتزام بالأنظمة، والأعراف، والعادات، والآداب المرعية في المملكة العربية السعودية والقواعد واللوائح والتعليمات المعمول بها لدى الطرف الأول، ويتحمل الطرف الثاني كامل الغرامات المالية الناتجة عن مخالفته لتلك الأنظمة.",
				"The Second Party is obliged to commit to good behavior and ethics at work, adhere to laws, customs, rules, and etiquette in the Kingdom of Saudi Arabia, along with the rules, regulations, and directives enforced by the First Party, and bear all fines resulting from breaching these laws.",
			),
			para(
				"يلتزم الطرف الثاني بأن يقدم كل عون ومساعدة دون أن يشترط لذلك أجراً إضافياً، وذلك في حالات الكوارث والأخطار التي تهدد سلامة مكان العمل أو الأشخاص العاملين فيه.",
				"The Second Party is obliged to provide all assistance and support without requiring additional wages in the event of disasters and threats to the safety of the place of work or the people working in it.",
			),
			para(
				"يلتزم الطرف الثاني -عند طلب الطرف الأول- بأداء الفحوصات الطبية التي يرغب الطرف الأول إجراءها عليه قبل الالتحاق بالعمل أو أثناءه لغرض التحقق من خلوه من الأمراض المهنية أو السارية.",
				"The Second Party is obliged to undergo medical examination, according to the First Party's request, prior to or during work to ascertain that they do not suffer from occupational or communicable diseases.",
			),
		],
	)


# ------------------------------------------------------------------------------ law, general, terms


def law(f):
	return section(
		"النظام واجب التطبيق وتسوية النزاعات",
		"Applicable Law and Settlement of Disputes",
		paras=[
			para(
				"يطبق نظام العمل ولائحته التنفيذية واللوائح والقرارات الوزارية ولائحة تنظيم العمل بالمنشأة المعتمدة من قبل وزارة الموارد البشرية والتنمية الاجتماعية على هذا العقد وعلى كل ما لم يرد فيه نص في هذا العقد. ويحل هذا العقد محل كافة الاتفاقيات والعقود السابقة الشفهية منها أو الكتابية بين الطرفين إن وجدت.",
				"The Labor Law, its Executive Regulations, ministerial regulations and decisions, and the work policy approved by the Ministry of Human Resources and Social Development shall apply to this contract and to everything not stated in this contract. This contract supersedes all previous agreements and contracts, whether verbal or written, between the parties, if any.",
			),
			para(
				"يخضع هذا العقد ويُفسّر وفقاً للأنظمة واللوائح المعمول بها في المملكة العربية السعودية.",
				"This contract is governed by and construed in accordance with the laws and regulations in force in the Kingdom of Saudi Arabia.",
			),
			para(
				"يلتزم الطرف الأول بتوثيق هذا العقد عبر المنصة، وتسري عليه بعد توثيقه الأحكام النظامية للعقد الموثق.",
				"The First Party shall document this contract through the Portal. Once documented, the legal provisions for documented contracts apply to it.",
				key="document",
			),
			para(
				"مع مراعاة ما ورد في الفقرة (§document§) من هذا البند، فإن كل نزاع أو خلاف ينشأ عن هذا العقد أو يتعلق به بأي صورة من الصور، بما في ذلك أي شروط وأحكام يتفق عليها الأطراف في بند الشروط الإضافية إن وُجد، يتم حلّه ابتداءً من خلال التسوية الودية. وفي حال تعذر الوصول إلى تسوية، فينعقد الاختصاص بنظر النزاع للمحاكم العمالية في المملكة العربية السعودية.",
				"Subject to Paragraph (§document§) of this clause, any dispute or disagreement arising from or related to this contract in any form, including any terms and conditions agreed upon by the parties in the Additional Terms clause if any, shall initially be resolved through amicable settlement. If a settlement cannot be reached, the jurisdiction to consider the dispute shall lie with the labor courts in the Kingdom of Saudi Arabia.",
			),
		],
	)


def general(f):
	wages = ("§wage§ - §kind§", "§wage§ - §kind§") if f.benefits else ("§wage§", "§wage§")
	return section(
		"أحكام عامة",
		"General Provisions",
		paras=[
			para(
				"توجه الإشعارات والإخطارات وأي تصرفات ذات علاقة بهذا العقد بواسطة الخدمات أو الوسائل أو النماذج التي تعتمدها المنصة لهذا الغرض، متى كان العقد موثقاً عليها.",
				"Once the contract is documented on the Portal, notices, correspondence, and any acts related to it are carried out via the services, methods, or forms approved by the Portal for this purpose.",
				key="notices",
			),
			para(
				"باستثناء ما ورد في الفقرة (1.11) من البند (11)، يحق للطرفين - قبل توثيق العقد على المنصة، أو في حال عدم توفّر الخدمات اللازمة عبرها - توجيه الإشعارات والإخطارات وغيرها بواسطة العنوان الوطني أو بالبريد المسجّل أو الممتاز أو عبر الهاتف أو البريد الإلكتروني، أو عن طريق التّسليم باليد مقابل إيصال استلام على العنوان الموضح في بيانات الأطراف في هذا العقد، أو بأيّ وسيلة نظاميّة معتبرة.",
				"Except as mentioned in Paragraph (11.1) of Clause No. (11), the Parties shall have the right, before the contract is documented on the Portal or in case it has no service available, to send notifications, alerts, and other communications via the National Address, registered or express mail, phone, email, or by hand delivery with a receipt acknowledgment to the address specified in the parties' information in this contract, or by any legally recognized means.",
			),
			para(
				"يقر الطرفان بعلمهما وقبولهما لكل الشروط والأحكام الواردة في هذا العقد.",
				"The Parties acknowledge that they have known and understood all the terms and conditions of this contract.",
			),
			para(
				"يوافق الطرف الثاني على استقطاع الطرف الأول للنسبة المقررة عليه من الأجر للاشتراك في المؤسسة العامة للتأمينات الاجتماعية.",
				"The Second Party approves that the First Party will deduct a certain percentage from its monthly wage as a contribution to the GOSI.",
			),
			para(
				"يجوز للطرفين الاتفاق على إضافة شروط وأحكام إضافية في بند الشروط الإضافية عند إبرام العقد، بشرط عدم تعارضها مع الشروط والأحكام الواردة في هذا العقد، أو نظام العمل ولائحته التنفيذية أو لائحة تنظيم العمل الداخلية المعتمدة من وزارة الموارد البشرية والتنمية الاجتماعية، وفي حال تعارضها، تعد الشروط الإضافية ملغية.",
				"The Parties may add additional terms and conditions in the Additional Terms clause, provided that they shall not contradict the terms and conditions hereof, the Labor Law and its Executive Regulations, or the internal work policy approved by the HRSD; otherwise the Additional Terms will be deemed null and void.",
			),
			para(
				"يُعمل بالتقويم (الميلادي) في كل ما يتعلق بتنفيذ هذا العقد.",
				"The (Gregorian) calendar shall apply with regard to all matters related to the implementation of this Contract.",
			),
			para(
				"تعتبر اللغة العربية هي اللغة المعتمدة في تنفيذ وتفسير هذا العقد، ويجوز للطرفين استخدام لغة أخرى إلى جانب اللغة العربية، وفي حال وجود اختلاف، فيعتد بالنص الوارد باللغة العربية.",
				"Arabic shall be the official language for the execution and interpretation of this contract. The Parties may use another language alongside Arabic, but in the event of any discrepancy, the Arabic text shall prevail.",
			),
			para(
				"يجوز التعديل على البيانات الواردة في البنود المذكورة أدناه بموافقة الطرفين وفقاً للشروط والإجراءات المعتمدة عبر المنصة، وذلك بما لا يتعارض مع نظام العمل ولائحته التنفيذية ولائحة تنظيم العمل الداخلي والقرارات الوزارية ذات العلاقة:",
				"The data mentioned in the clauses below may be amended with the consent of both parties in accordance with the terms and procedures approved through the Portal, provided that such amendments do not conflict with the Labor Law, its Executive Regulations, the internal work policy, and related ministerial decisions:",
				key="amend",
				parts=[
					para("بيانات نوع العقد الواردة في البند رقم (1).", "Contract type information as stated in Clause No. (1)."),
					para(
						"البيانات الواردة في البند رقم (4) فيما يخص المهنة ومعلومات العمل.",
						"The information stated in Clause No. (4) regarding the profession and employment details.",
					),
					para("الإجازة السنوية الواردة في البند رقم (8).", "The annual leave as stated in Clause No. (8)."),
					para(
						f"بيانات الأجر والمزايا الواردة في الفقرات رقم ({wages[0]}) من البند رقم (9).",
						f"The wage and benefits information as stated in Paragraphs No. ({wages[1]}) of Clause No. (9).",
					),
					para("معلومات الحساب البنكي الواردة في البند رقم (10).", "The bank account information as stated in Clause No. (10)."),
				],
			),
			para(
				"يلتزم الطرف الأول بتوثيق أي تعديل حسب الفقرة (§amend§) من خلال المنصة.",
				"The First Party shall document any amendment as per Paragraph (§amend§) through the Portal.",
			),
			para(
				"حرر هذا العقد من نسختين أصليتين متطابقتين موقعتين من طرفي العقد، وقد تسلم كل طرف نسخته للعمل بموجبها.",
				"This Contract is made in two identical originals signed by both Parties. Each Party has received one copy for necessary action.",
			),
		],
	)


def additional(f):
	if f.fixed:
		ending = para(
			"ينتهي هذا العقد بانقضاء مدته، أو باتفاق الطرفين على إنهائه بشرط موافقة الطرف الثاني كتابة، أو بفسخه وفقاً لأحكام المادتين (80) و(81) من نظام العمل، أو في الحالات الأخرى التي ينص عليها النظام.",
			"This contract ends upon the expiry of its term, by mutual agreement of the Parties provided that the written consent of the Second Party is obtained, by termination in accordance with Articles (80) and (81) of the Labor Law, or in the other cases stated by the Law.",
		)
	else:
		ending = para(
			f"ينتهي هذا العقد باتفاق الطرفين على إنهائه بشرط موافقة الطرف الثاني كتابة، أو بفسخه وفقاً لأحكام المادتين (80) و(81) من نظام العمل، أو في الحالات الأخرى التي ينص عليها النظام. ويجوز لأي من الطرفين إنهاؤه بناءً على سبب مشروع بموجب إشعار كتابي يوجه إلى الطرف الآخر قبل تاريخ الإنهاء بمدة لا تقل عن ({v(f.notice_employee)}) يوماً إذا كان الإنهاء من الطرف الثاني، و({v(f.notice_company)}) يوماً إذا كان من الطرف الأول.",
			f"This contract ends by mutual agreement of the Parties provided that the written consent of the Second Party is obtained, by termination in accordance with Articles (80) and (81) of the Labor Law, or in the other cases stated by the Law. Either party may terminate it for a valid reason by a written notice to the other party at least ({v(f.notice_employee)}) days before the termination date if the Second Party ends it, and ({v(f.notice_company)}) days if the First Party does.",
		)
	ending.title_ar, ending.title_en = "انتهاء العقد", "End of the Contract"
	return section(
		"الشروط الإضافية",
		"Additional Terms",
		paras=[
			ending,
			*(
				para(
					written(r.text or r.text_en), written(r.text_en or r.text), title_ar=r.title or r.title_en, title_en=r.title_en or r.title
				)
				for r in f.terms
			),
		],
	)


def written(text) -> str:
	"""What HR typed: its lines stay, and nothing in it is read as HTML or as a reference."""
	return str(escape((text or "").strip())).replace("§", "").replace("\n", "<br>")


def appendix(f):
	working = "" if f.leave.calendar else " باستثناء بند الإجازات السنوية فقرة (§annual§) فيقصد بها يوم عمل"
	working_en = "" if f.leave.calendar else ", except in Paragraph (§annual§) on annual leaves, where it refers to a working day"
	words = (
		(
			"المنصة", "Portal",
			"المنصة الرقمية المعتمدة لدى وزارة الموارد البشرية والتنمية الاجتماعية التي توفر جميع خدمات منظومة العمل في المملكة العربية السعودية، وتمكّن مختلف أطرافها من تنظيم جميع تعاملاتهم ومتابعتها بطريقة مؤتمتة وفورية.",
			"The digital platform approved by the HRSD, which provides all services of the labor system in the Kingdom of Saudi Arabia, enabling various stakeholders to organize and monitor all their transactions in an automated and immediate manner.",
		),
		(
			"تاريخ إبرام العقد", "Date of Contract Conclusion",
			"تاريخ إبرام الطرفين لهذا العقد، الموضح في البند رقم (1).",
			"The date of the parties' conclusion of this contract, as specified in Clause No. (1).",
		),
		("مكان إبرام العقد", "Place of Contract Conclusion", "المدينة التي أبرم فيها العقد.", "The city where the contract was concluded."),
		(
			"تاريخ مباشرة العمل", "Date of Commencement of Work",
			"اليوم والتاريخ المحدد الذي يباشر فيه الطرف الثاني للعمل.",
			"The specific day and date on which the Second Party commences work.",
		),
		(
			"إشعار", "Notice",
			"أي مراسلة تصدر لأي غرض بناءً على إرادة الطرف المرسل وذات علاقة بهذا العقد.",
			"Any correspondence issued for any purpose based on the will of the sending party and related to this contract.",
		),
		(
			"صافي الأجر", "Net Wage",
			"هو الأجر الأساسي مضافاً إليه سائر البدلات المشار إليها في الفقرة (§wage§) من البند (9) من هذا العقد محسوماً منه استقطاع الاشتراك في المؤسسة العامة للتأمينات الاجتماعية -إن وجد- والذي يلتزم الطرف الأول بدفعه وفقاً لتاريخ الاستحقاق خلال فترة سريان العقد، ولا يشمل صافي الأجر الأجور العينية والعمولات.",
			"It is the basic wage plus all allowances mentioned in Paragraph (§wage§) of Clause (9) of this contract, deducting the contribution to the General Organization for Social Insurance, if any, which the First Party is obligated to pay according to the due date during the contract period. The net wage does not include in-kind wages or commissions.",
		),
		("مقر العمل", "Place of Work", "المكان الذي يمارس فيه العامل عمله المتفق عليه.", "The place where the Employee performs the agreed-upon work."),
		(
			"يوم", "Day",
			f"يقصد بكلمة يوم الواردة في هذا العقد يوم تقويمي{working}.",
			f'The term "day" mentioned in this contract refers to a calendar day{working_en}.',
		),
	)
	return section(
		"الملحق: المقصود من بعض المصطلحات الواردة في هذا العقد",
		"Appendix: the Meaning of Some Terms in this Contract",
		paras=[para(ar, en, title_ar=title_ar, title_en=title_en) for title_ar, title_en, ar, en in words],
		plain=1,
	)
