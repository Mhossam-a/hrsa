export default {
	// general
	yes: "نعم", no: "لا", cancel: "إلغاء", confirm: "تأكيد", done: "تم", close: "إغلاق", clear: "مسح",
	choose: "اختر…", search: "بحث", retry: "حاول مرة أخرى", today: "اليوم", tomorrow: "غدًا",
	nothing_found: "لا توجد نتائج", offline: "لا يوجد اتصال بالإنترنت", no_employee: "حسابك غير مرتبط بسجل موظف نشط. اطلب من الموارد البشرية ربطه.",
	"err.load": "تعذّر تحميل الصفحة", "err.offline": "لا يوجد اتصال. حاول مرة أخرى.",

	// tabs & modules
	"tab.home": "الرئيسية", "tab.attendance": "الحضور", "tab.services": "الخدمات", "tab.inbox": "الوارد", "tab.me": "حسابي",
	"mod.attendance": "الحضور والانصراف", "mod.leave": "الإجازات", "mod.payslips": "كشوف الرواتب", "mod.custody": "العهد",
	"mod.approvals": "الموافقات", "mod.holidays": "الإجازات الرسمية",
	"group.Main": "الأساسية", "group.Requests": "الطلبات", "group.Finance": "المالية", "group.HR": "الموارد البشرية", "group.Assets": "الأصول", "group.Other": "أخرى",

	// greeting & home
	"hi.night": "ساهر معانا؟", "hi.morning": "صباح الخير", "hi.afternoon": "نهارك سعيد", "hi.evening": "مساء الخير",
	"home.quick": "وصول سريع", "home.all": "كل الخدمات", "home.upcoming": "قريبًا", "home.recent": "آخر طلباتي",
	"tile.leave": "رصيد الإجازات", "tile.leave_of": "المتبقي من {type}", "tile.approvals": "بانتظار قرارك", "tile.new": "جديد",
	"tile.payslip": "راتب {month}", "tile.no_payslip": "لا يوجد كشف راتب", "tile.custody": "عناصر في عهدتي",
	"ev.birthday": "عيد ميلاد {name}", "ev.my_birthday": "عيد ميلادك 🎂", "ev.anniv": "{name} · {y} سنة معنا",

	// check-in
	"checkin.in": "تسجيل حضور", "checkin.out": "تسجيل انصراف", "checkin.working": "في العمل", "checkin.done_today": "تم الانصراف", "checkin.not_yet": "لم تسجّل حضورك",
	"checkin.since": "حضرت الساعة {time}", "checkin.left_at": "انصرفت الساعة {time}",
	"checkin.sheet_in": "تسجيل الحضور", "checkin.sheet_out": "تسجيل الانصراف", "checkin.confirm_in": "تأكيد الحضور", "checkin.confirm_out": "تأكيد الانصراف",
	"checkin.ok_in": "تم تسجيل حضورك", "checkin.ok_out": "تم تسجيل انصرافك", "checkin.outside_flag": "تم التسجيل خارج نطاق مقر العمل",
	"geo.locating": "جارٍ تحديد موقعك…", "geo.wait": "أبقِ التطبيق مفتوحًا لحظات", "geo.found": "تم تحديد الموقع",
	"geo.inside": "أنت داخل مقر العمل", "geo.outside": "أنت خارج مقر العمل",
	"geo.distance": "تبعد {m} م (الحد {r} م)", "geo.accuracy": "الدقة ±{m} م", "geo.blocked": "التسجيل مسموح فقط داخل نطاق {r} م من مقر العمل.",
	"geo.denied": "الموقع غير متاح", "geo.optional": "الموقع اختياري", "geo.required_hint": "اسمح بالوصول إلى الموقع من إعدادات المتصفح ثم أعد المحاولة.",
	"geo.skip_hint": "يمكنك المتابعة بدون الموقع.", "geo.retry": "أعد المحاولة",

	// attendance
	"att.present": "حضور", "att.absent": "غياب", "att.leave": "إجازة", "att.late": "تأخير", "att.hours": "ساعات", "att.hours_short": "ساعات",
	"att.request": "طلب تعديل الحضور", "att.no_logs": "لا توجد حركات تسجيل في هذا اليوم", "att.provisional": "بانتظار الاحتساب",

	// leave
	"leave.apply": "تقديم طلب إجازة", "leave.history": "طلباتي", "leave.none": "لا توجد طلبات إجازة", "leave.none_hint": "ستظهر هنا طلباتك وحالتها.",
	"leave.no_alloc": "لا توجد أرصدة إجازات مخصصة لك.", "leave.used_of": "استُخدم {used} من {total}", "leave.pending_days": "{n} قيد الموافقة", "leave.days": "{n} يوم",
	"leave.type": "نوع الإجازة", "leave.left": "متبقي {n}", "leave.unpaid": "بدون راتب", "leave.from": "من", "leave.to": "إلى",
	"leave.half_day": "نصف يوم", "leave.half_day_date": "تاريخ نصف اليوم", "leave.duration": "عدد الأيام", "leave.balance_after": "الرصيد بعد الطلب",
	"leave.overlap": "تتداخل مع الطلب {name}", "leave.insufficient": "الرصيد غير كافٍ لهذا النوع من الإجازات.", "leave.reason": "السبب", "leave.reason_ph": "ملاحظة اختيارية لمديرك",
	"leave.approver": "سيعتمدها", "leave.submit": "إرسال الطلب", "leave.sent": "تم إرسال الطلب {name} للموافقة",

	// payslips
	"pay.total_year": "صافي الراتب في {y}", "pay.count": "{n} كشف راتب", "pay.none": "لا توجد كشوف رواتب", "pay.none_hint": "ستظهر هنا كشوف الرواتب المعتمدة.",
	"pay.net": "صافي الراتب", "pay.earnings": "الاستحقاقات", "pay.deductions": "الاستقطاعات", "pay.outside": "للعرض فقط، غير محسوب في الإجمالي", "pay.payment_days": "أيام الدفع", "pay.lwp": "إجازة بدون راتب",
	"pay.structure": "هيكل الراتب", "pay.posting": "تاريخ الإصدار", "pay.download": "تحميل PDF",

	// custody
	"cus.assets": "الأصول", "cus.advances": "النقدية", "cus.history": "السجل", "cus.none_assets": "لا توجد أصول في عهدتك", "cus.none_assets_hint": "الأجهزة والمعدات المسلَّمة لك ستظهر هنا.",
	"cus.none_adv": "لا توجد عهد نقدية", "cus.none_adv_hint": "السلف والعهد النقدية المسلَّمة لك ستظهر هنا.", "cus.none_hist": "لا توجد حركات بعد",
	"cus.outstanding": "المبلغ النقدي المتبقي في عهدتك", "cus.paid": "المستلم", "cus.claimed": "المُسوّى", "cus.balance": "المتبقي",
	"mv.Issue": "تسليم لك", "mv.Receipt": "استلام", "mv.Transfer": "نقل",

	// inbox
	"inbox.approvals": "للاعتماد", "inbox.notifications": "الإشعارات", "inbox.none": "لا شيء معلّق", "inbox.none_hint": "ستظهر هنا الطلبات التي تنتظر قرارك.",
	"inbox.approve": "اعتماد", "inbox.reject": "رفض", "inbox.review": "مراجعة", "inbox.approved": "تم الاعتماد", "inbox.rejected": "تم الرفض",
	"inbox.reject_title": "رفض الطلب", "inbox.reason": "السبب (اختياري)", "inbox.reason_ph": "اكتب سبب الرفض للموظف", "inbox.no_notes": "لا توجد إشعارات", "inbox.read_all": "تعليم الكل كمقروء",

	// holidays
	"hol.show_offs": "إظهار الإجازات الأسبوعية", "hol.none": "لا توجد إجازات رسمية", "hol.weekly_off": "إجازة أسبوعية", "hol.next": "التالية",

	// generic list/form
	"list.mine": "الخاصة بي", "list.all": "الكل", "list.empty": "لا يوجد شيء هنا بعد", "list.empty_hint": "اضغط + لإنشاء أول سجل.", "list.new": "جديد",
	"form.new": "{name} جديد", "form.edit": "تعديل", "form.save": "حفظ", "form.create": "إنشاء", "form.submit": "اعتماد وإرسال", "form.cancel_doc": "إلغاء المستند", "form.delete": "حذف",
	"form.more": "المزيد", "form.confirm": "هل أنت متأكد؟", "form.confirm_submit": "سيتم إرسال المستند للمعالجة.", "form.confirm_cancel": "سيتم إلغاء المستند المُرسَل.",
	"form.confirm_delete": "سيتم حذف المستند نهائيًا.", "form.required": "يرجى استكمال الحقول المظللة", "form.saved": "تم الحفظ", "form.deleted": "تم الحذف", "form.done": "تم",
	"form.read_only": "صلاحيتك للعرض فقط", "form.attachments": "المرفقات", "form.add_file": "إضافة مرفق", "form.comments": "التعليقات", "form.comment_ph": "اكتب تعليقًا…",
	"attach.choose": "اختر ملفًا", "table.add": "إضافة صف", "table.empty": "لا توجد صفوف",

	// login & profile
	"login.sub": "عملك في جيبك", "login.user": "اسم المستخدم أو البريد", "login.user_ph": "name@company.com", "login.password": "كلمة المرور", "login.submit": "تسجيل الدخول",
	"login.invalid": "اسم المستخدم أو كلمة المرور غير صحيحة", "login.twofa": "التحقق بخطوتين غير مدعوم هنا حاليًا. سجّل الدخول من واجهة ERPNext أولًا.", "login.note": "استخدم نفس حساب ERPNext الخاص بك.",
	"pro.id": "الرقم الوظيفي", "pro.department": "القسم", "pro.manager": "المدير المباشر", "pro.joined": "تاريخ الانضمام", "pro.email": "البريد الإلكتروني", "pro.phone": "الهاتف", "pro.branch": "الفرع",
	"pro.preferences": "التفضيلات", "pro.language": "اللغة", "pro.theme": "المظهر", "pro.auto": "تلقائي", "pro.light": "فاتح", "pro.dark": "داكن",
	"pro.account": "الحساب", "pro.install": "تثبيت التطبيق", "pro.install_ios": "اضغط زر المشاركة في سفاري ثم «إضافة إلى الشاشة الرئيسية».", "pro.install_other": "افتح قائمة المتصفح واختر «تثبيت التطبيق» أو «إضافة إلى الشاشة الرئيسية».",
	"pro.password": "تغيير كلمة المرور", "pro.pw_old": "كلمة المرور الحالية", "pro.pw_new": "كلمة المرور الجديدة", "pro.pw_again": "أعد كتابة كلمة المرور الجديدة", "pro.pw_short": "استخدم 8 أحرف على الأقل",
	"pro.pw_mismatch": "كلمتا المرور غير متطابقتين", "pro.pw_ok": "تم تغيير كلمة المرور", "pro.desk": "فتح واجهة ERPNext", "pro.logout": "تسجيل الخروج",

	// admin
	"admin.title": "شاشة التحكم بالتطبيق", "admin.title_short": "التحكم", "admin.modules": "الوحدات", "admin.look": "المظهر", "admin.checkin": "الحضور", "admin.privacy": "القواعد",
	"admin.modules_hint": "اختر ما يظهر للموظفين وترتيبه. الصلاحيات الأصلية في ERPNext تظل هي التي تحدد من يفتح ماذا.",
	"admin.new_found": "{n} DocType جاهزة للنشر", "admin.new_found_hint": "اضغط للمراجعة وإضافتها للتطبيق", "admin.add_doctype": "إضافة DocType", "admin.search_doctype": "ابحث عن أي DocType",
	"admin.suggested": "مقترحة: المرتبطة بالموظف أو التي أنشأتها", "admin.employee_linked": "موظف", "admin.custom": "مخصص", "admin.added": "تمت إضافة {name}", "admin.builtin": "شاشة مدمجة",
	"admin.save": "حفظ التغييرات", "admin.saved": "تم الحفظ وتحديث التطبيق.", "admin.label_en": "الاسم (إنجليزي)", "admin.label_ar": "الاسم (عربي)", "admin.color": "اللون", "admin.icon": "الأيقونة", "admin.group": "المجموعة",
	"admin.scope": "من يرى أي سجلات", "admin.scope_mine": "سجلاته فقط", "admin.scope_all": "كل المسموح", "admin.scope_mine_hint": "يرى الموظف سجلاته الخاصة فقط.", "admin.scope_all_hint": "يعرض كل ما تسمح به صلاحيات Frappe.",
	"admin.allow_create": "السماح بالإضافة", "admin.allow_edit": "السماح بالتعديل", "admin.list_fields": "الحقول في بطاقات القائمة", "admin.list_fields_hint": "أسماء حقول مفصولة بفاصلة. الفراغ = أعمدة القائمة الافتراضية.",
	"admin.role": "لدور معيّن فقط", "admin.role_hint": "اختياري، بالإضافة إلى الصلاحيات العادية.",
	"admin.primary": "اللون الأساسي", "admin.accent": "لون التمييز", "admin.preview": "معاينة", "admin.title_en": "اسم التطبيق (إنجليزي)", "admin.title_ar": "اسم التطبيق (عربي)", "admin.def_theme": "المظهر الافتراضي", "admin.def_lang": "اللغة الافتراضية",
	"admin.enable_checkin": "السماح بتسجيل الحضور من التطبيق", "admin.require_location": "اشتراط تحديد الموقع", "admin.geofence": "حصر التسجيل في نطاق مقر العمل",
	"admin.lat": "خط العرض", "admin.lon": "خط الطول", "admin.use_location": "استخدم موقعي الحالي", "admin.loc_set": "تم تحديد موقع مقر العمل", "admin.radius": "نصف القطر المسموح", "admin.m": "م",
	"admin.allow_outside": "قبول التسجيل خارج النطاق (مع تمييزه)", "admin.min_gap": "ثوانٍ بين تسجيلين", "admin.stale": "نسيان الانصراف بعد (ساعات)", "admin.stale_hint": "أي حضور مفتوح أقدم من ذلك يُعتبر منسيًّا، فتكون الضغطة التالية تسجيل حضور.",
	"admin.p_events": "أعياد ميلاد وذكرى زملاء العمل", "admin.p_events_hint": "تعرض الأسماء والصور حتى لمن لا يملك صلاحية قراءة الموظفين.",
	"admin.p_custody": "إظهار عهدة الموظف دائمًا", "admin.p_custody_hint": "حتى لو لم يكن لدوره صلاحية قراءة الأصول.",
	"admin.p_mask": "إخفاء مبالغ الراتب حتى الضغط", "admin.p_mask_hint": "حماية من النظر من فوق الكتف.",
	"admin.p_auto": "نشر الـ DocTypes الجديدة تلقائيًا", "admin.p_auto_hint": "أي DocType يُنشأ من الواجهة يظهر في التطبيق مباشرة.",

	// statuses
	"st.Open": "مفتوح", "st.Approved": "معتمد", "st.Rejected": "مرفوض", "st.Cancelled": "ملغي", "st.Draft": "مسودة", "st.Submitted": "مُرسَل", "st.Paid": "مدفوع", "st.Unpaid": "غير مدفوع",
	"st.Present": "حاضر", "st.Absent": "غائب", "st.On Leave": "في إجازة", "st.Half Day": "نصف يوم", "st.Holiday": "عطلة", "st.Work From Home": "عن بُعد", "st.No Record": "بدون سجل",
	"st.Active": "نشط", "st.Issued": "مسلَّم", "st.Returned": "مُعاد", "st.Claimed": "مُسوّى", "st.In Use": "قيد الاستخدام", "st.In Maintenance": "في الصيانة", "st.Scrapped": "مُخرَّد", "st.Sold": "مباع",
	"st.Partially Depreciated": "مُهلك جزئيًا", "st.Fully Depreciated": "مُهلك بالكامل", "st.Closed": "مغلق", "st.Pending": "قيد الانتظار", "st.Replied": "تم الرد", "st.Resolved": "تم الحل",
	"form.period": "الفترة", "form.details": "التفاصيل", "form.activity": "سجل النشاط", "tl.created": "تم إنشاء الطلب", "leave.waiting": "بانتظار الموافقة", "leave.approval": "الموافقة",
	"admin.forms": "النماذج", "admin.forms_hint": "اختر ما يظهر في كل طلب: أخفِ حقولًا، غيّر أسماءها، وحدد أهم المعلومات المعروضة.",
	"admin.forms_cosmetic": "الإخفاء شكلي فقط. من يحق له قراءة الحقل تحدده صلاحيات Frappe.", "admin.forms_custom": "مخصص", "admin.forms_default": "الشكل الافتراضي",
	"admin.forms_customize": "تخصيص", "admin.forms_other": "تخصيص DocType آخر", "admin.fields_search": "ابحث في الحقول", "admin.field_hidden": "مخفي", "admin.field_auto": "مخفي تلقائيًا (حقل تقني)",
	"admin.field_required": "إلزامي: لا يمكن إخفاؤه", "admin.highlights": "أهم المعلومات", "admin.highlights_hint": "حتى 6 حقول تظهر كبيرة في الأعلى. اتركها فارغة للاختيار التلقائي.",
	"admin.form_parts": "ما يظهر في الطلب", "admin.part_timeline": "سجل النشاط", "admin.part_comments": "التعليقات", "admin.part_attachments": "المرفقات", "admin.reset_form": "استرجاع الافتراضي",
	"admin.field_label_en": "الاسم", "admin.field_label_ar": "الاسم بالعربي", "admin.fields": "الحقول", "admin.n_hidden": "{n} مخفي", "admin.pinned": "مُبرز",
	"admin.auto_pick": "(تلقائي)",
	"leave.balance": "الرصيد الحالي",
	"leave.adjust": "تعديل المدة", "leave.less": "تقليل يوم", "leave.more": "زيادة يوم",
	"admin.tile_style": "شكل الأيقونات", "admin.tile_unified": "موحّد (لون التطبيق)", "admin.tile_colorful": "ملوّن", "admin.tile_style_hint": "الموحّد يخلّي كل الأيقونات بلون التطبيق لمظهر هادئ واحترافي. الملوّن بيستخدم لون كل وحدة.",
	"admin.home_blocks": "الشاشة الرئيسية", "admin.home_checkin": "بطاقة الحضور", "admin.home_stats": "بلاطات الملخص", "admin.home_quick": "الوصول السريع", "admin.home_events": "القادم (إجازات رسمية، أعياد ميلاد)", "admin.home_recent": "آخر الطلبات",
	"leave.zero_days": "التواريخ دي مفيهاش أيام إجازة (عطلة أسبوعية أو رسمية). اختار تواريخ تانية.",
	"form.unsaved": "عندك تعديلات لم تُحفظ. تخرج من غير حفظ؟",
	"err.timeout": "الاتصال بطيء. حاول مرة تانية.", "form.pdf": "تحميل PDF",
	"offline.title": "لا يوجد اتصال", "offline.hint": "تأكد من الإنترنت وحاول مرة تانية.",
	back: "رجوع",
}
