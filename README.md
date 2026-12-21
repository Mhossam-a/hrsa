# KSA Leave & Tickets

Saudi annual leave accrual, travel tickets and salary-in-advance on top of ERPNext HRMS.
It adds to the standard HRMS screens (Leave Type, Leave Allocation, Leave Application,
Payroll Entry, Additional Salary) and never replaces them.

[العربية](#بالعربية) · [English](#english)

**دليل الإعدادات / Settings guide:** [العربية](ksa_leave_tickets/guide/settings_ar.md) · [English](ksa_leave_tickets/guide/settings_en.md)

---

## بالعربية

### التطبيق بيعمل إيه

| الجزء | الوظيفة |
|---|---|
| استحقاق الإجازة السنوية | يضيف للموظف كل شهر 21 يوم ÷ 12 (1.75)، أو 30 ÷ 12 (2.5) بعد 5 سنين خدمة. الإجازة بدون راتب توقف الاستحقاق بنسبة أيامها. الأيام بتنزل على **Leave Allocation** العادي في HRMS، فرصيد الإجازة وطلب الإجازة وتقارير HRMS كلها شغالة زي ما هي. |
| تذاكر السفر | سياسة تذاكر (كل سنة أو كل سنتين)، وسعر تذكرة لكل وجهة ولكل نوع مسافر (الموظف، الزوجة، الطفل). استحقاق التذكرة بيتولّد تلقائي في ميعاده، والتذكرة (أو بدلها النقدي) بتتصرف مع إجازة سنوية فعلية ومعتمدة. الموظف يقدّم طلب و HR تعتمده. |
| صرف الراتب مقدماً مع الإجازة | من طلب إجازة معتمد، HR تدوس زرار واحد فيتعمل **Payroll Entry** للموظف ده لوحده عن الشهر المطلوب، ومسير الرواتب العادي للشركة يتخطاه في الشهر ده. |
| 9 تقارير | كشف الاستحقاق، مطابقة الأرصدة، أثر الإجازة بدون راتب، التزام الإجازات بالريال، مواعيد الخمس سنين، سجل طلبات التذاكر، استحقاقات التذاكر، توقع تكلفة التذاكر، وسجل صرف الراتب مقدماً. كل تقرير فوقه ملخص بالأرقام وتحته رسم بياني. |
| لوحة متابعة | 8 كروت أرقام و 7 رسومات في الـ Workspace وفي لوحة **KSA Leave & Tickets**. |
| دليل الإعدادات | صفحة **Settings Guide** جوه النظام بالعربي والإنجليزي، بتشرح كل إعداد ومعناه والقيمة المقترحة، وليها زرار في شاشة الإعدادات وفي سياسة التذاكر. |

### التثبيت

```bash
bench get-app https://github.com/Mhossam-a/hrsa
bench --site <site> install-app ksa_leave_tickets
bench --site <site> migrate
```

- اسم الـ repo **hrsa**، بس اسم التطبيق جوه Frappe **ksa_leave_tickets**. bench بيعرف الاسم لوحده من `pyproject.toml`، فأمر install-app بيكون بـ `ksa_leave_tickets`.
- محتاج ERPNext و HRMS على الإصدار 15.
- بعد التثبيت هتلاقي Workspace اسمه **KSA Leave Tickets**، فيه الكروت والرسومات والاختصارات.

### الإعداد خطوة بخطوة

> الشرح الكامل لكل إعداد، بالأمثلة، في [دليل الإعدادات](ksa_leave_tickets/guide/settings_ar.md). نفس الدليل جوه النظام: **Settings Guide**.

**1. نوع الإجازة (Leave Type) — من HRMS نفسه**
- اعمل نوع إجازة عادي، مثلاً "الإجازة السنوية"، وفعّل **Is Carry Forward** لو الرصيد بيترحّل.
- **ماتفعّلش** Is Earned Leave. التطبيق بيرفض النوع ده، لأن HRMS ساعتها هيضيف أيام هو كمان والرصيد هيتحسب مرتين.
- نوع الإجازة بدون راتب (Leave Without Pay) لازم يكون عليه **Is LWP**.

**2. KSA Leave Settings**

| الحقل | القيمة المقترحة | ملاحظة |
|---|---|---|
| Annual Leave Type | نوع الإجازة السنوية | |
| Company | شركتك | فاضي = كل الشركات |
| Accrue From Month | أول الشهر الجاي | الرصيد اللي قبل الشهر ده بيدخل كـ Leave Allocation افتتاحي |
| Allocation Period | Calendar Year | أو Leave Period لو بتستخدم Leave Period في HRMS |
| Days per Year Before / After Threshold | 21 / 30 | |
| Threshold (Years of Service) | 5 | المعدل الأعلى بيبدأ من يوم إتمام الخمس سنين بالظبط |
| Unpaid Days Method | Proportional | كل يوم بدون راتب بيلغي حصته من الشهر |
| Count Partially Paid Leave | لا | لو اتفعّل، الإجازة نصف المدفوعة بتخصم بنسبة الجزء غير المدفوع |
| Count Absent Attendance as Unpaid | لا | لو اتفعّل، الغياب (Absent) بيتحسب يوم بدون راتب |
| Recheck Last N Months | 3 | كل ليلة بيعيد حساب آخر 3 شهور عشان يلقط أي إجازة اتسجلت متأخر |
| Mode | Preview في الأول | بيحسب ويسجّل في السجل من غير ما يلمس الأرصدة. راجع، وبعدين حوّله Live |

تحت الإعدادات فيه جدول **Pre-flight** بيوريك أي حاجة ممكن تعمل ازدواج: Leave Policy Assignment، أو Allocations يدوية، أو أنواع Earned Leave.

**3. شاشة الموظف (Employee)**
- **Exclude from KSA Leave Accrual**: للموظفين المستثنيين.
- **KSA Service Start Date**: لو بداية الخدمة غير تاريخ التعيين (مثلاً خدمة سابقة محسوبة).
- **Ticket Policy** و **Ticket Destination** و **Dependents** (الزوجة والأولاد، مع تاريخ الميلاد و Ticket Eligible).

**4. تذاكر السفر**
- **KSA Ticket Destination**: الوجهات (القاهرة، عمّان، …).
- **KSA Ticket Policy**: كل كام سنة (Every N Years)، صلاحية الاستحقاق بالشهور، الدرجة، بيغطي الزوجة والأطفال ولحد أي سن، وجدول **Fares**: سعر لكل وجهة × نوع مسافر. لو البدل النقدي مسموح، اختار **Salary Component** من نوع Earning.
- الاستحقاق بيتولّد كل ليلة من تاريخ التعيين. مثال: تعيين 15-03-2019 وسياسة سنوية ⇒ استحقاق كل 15 مارس، صالح لحد 14 مارس السنة اللي بعدها.
- قسم **إثبات الإجازة** في السياسة (التفاصيل في الفقرة الجاية):

| الحقل | الافتراضي | المعنى |
|---|---|---|
| Requires an Annual Leave | مفعّل | التذكرة أو بدلها النقدي بتتصرف بس مع إجازة سنوية |
| Minimum Leave (Days) | 0 | أقل مدة إجازة تستاهل تذكرة، مثلاً 15. صفر = أي مدة |
| Travel Margin (Days) | 2 | السفر مسموح قبل أول يوم إجازة بيومين، والرجوع بعد آخر يوم بيومين (الويك إند أو إجازة رسمية جنب الإجازة) |

**4-ب. التذكرة مع الإجازة (إثبات الإجازة)**

الاستحقاق معناه إن الموظف *من حقه* تذكرة. صرفها فعلاً بيحتاج إثبات إنه نازل إجازة:
1. الموظف يقدّم **طلب إجازة سنوية** (من الموبايل أو من Desk).
2. يقدّم **طلب التذكرة**. حقل **Leave Application** ممكن يسيبه فاضي، والسيرفر هيدوّر على إجازته السنوية اللي تاريخ السفر جواها. ولو ماكتبش تاريخ سفر، بياخد أول إجازة جاية، وتاريخ السفر والعودة بيتملوا من الإجازة.
   أو من شاشة الإجازة نفسها: زرار **Request Ticket** بيفتح طلب التذكرة ومعاه الإجازة والاستحقاق والتواريخ.
3. الطلب ممكن يتحفظ ويتبعت للاعتماد والإجازة لسه مستنية، بس **مايتعتمدش قبل ما الإجازة تتعتمد**.
4. التحقق: الإجازة لنفس الموظف، ومن نوع الإجازة السنوية (Annual Leave Type في الإعدادات)، ومش ملغية أو مرفوضة، ومدتها مش أقل من الحد الأدنى، وماخلصتش قبل ميعاد الاستحقاق. وكمان تاريخ السفر والعودة جوه الإجازة (مع الهامش)، و**تذكرة واحدة بس لكل إجازة**.
5. لو HR عدّلت الإجازة (Cancel ثم Amend): الإلغاء مش بيتمنع، والتذكرة بتنتقل تلقائي للإجازة المعدّلة أول ما تتعتمد، مع تعليق على الطلب. ولو تاريخ السفر بقى برّه الإجازة، بيظهر تنبيه. ولو الإجازة اتلغت من غير تعديل، بيتسجّل تعليق على التذكرة، وHR تقدر تربطها بإجازة تانية حتى بعد الاعتماد.
6. **استثناء:** HR بس تقدر تعلّم **Leave Exception** وتكتب السبب، مثلاً لو الشركة أجّلت إجازة الموظف. ساعتها التذكرة بتتصرف من غير إجازة. الموظف مايقدرش يعلّم الخانة دي.
7. لو الشركة مش عايزة الشرط ده، تقفل **Requires an Annual Leave** في السياسة.

**إيه اللي الأنظمة التانية والشركات بتعمله (بحث 21-12-2026):**
- **Jisr**: نفس الفكرة بالظبط. فيه خيار في سياسة التذاكر اسمه "Tickets are booked only with annual leave" (يتم حجز التذاكر فقط مع الإجازة السنوية)، والموظف لازم يرفق طلب إجازة سنوية معتمد. وفيه كمان "Allow Exception Requests" للاستثناءات، وده اللي عملنا زيه في Leave Exception.
- **Odoo (Gulf Air Ticket Benefits)**: طلب التذكرة بيتعمل من طلب الإجازة السنوية بضغطة واحدة، وده زي زرار Request Ticket عندنا. والبدل النقدي بينزل على كشف الراتب.
- **ZenHR و Bayzat و Keka**: عندهم سياسات ورصيد وبدل نقدي، بس الربط بالإجازة مش موجود في التوثيق المنشور.
- **ERPNext/HRMS**: مفيش حاجة جاهزة للتذاكر.
- **النظام والممارسة في السعودية:** التذكرة السنوية حق تعاقدي (العقد أو لائحة تنظيم العمل)، مش مادة في نظام العمل. اللي في النظام هو تذكرة العودة النهائية (المادة 40). والرأي الشائع إنها "مرتبطة وجوداً وعدماً بسفر العامل" إلا لو العقد قال غير كده. وفيه شركات بتشترط حد أدنى للإجازة، زي 15 يوم، عشان تصرف بدل التذكرة.
- **هامش السفر (يومين)** ده اختيار مننا، مالقيناش له مرجع. غيّره حسب سياستك.

**5. الراتب مقدماً**
- افتح طلب إجازة **Approved** و Submitted، ودوس **Pay Salary in Advance**، واختار الشهر.
- هيتعمل Payroll Entry للموظف لوحده. من جوّاه: **Create Salary Slips** وبعدين **Submit Salary Slip**.
- مسير الشركة لنفس الشهر بيشيل الموظف ده تلقائي، فمفيش صرف مرتين.

### إزاي الحساب بيتم (أمثلة حقيقية من التجربة)

| الموظف | الحالة | الحساب | الرصيد في 01-12-2026 |
|---|---|---|---|
| أحمد | أكتر من 5 سنين | 11 شهر × 2.5 | **27.5** |
| خالد | أقل من 5 سنين، وشهر مارس كله بدون راتب | 10 شهور × 1.75 (مارس = صفر) | **17.5** |
| منى | كمّلت 5 سنين يوم 10-07-2026 | 6 × 1.75 + يوليو (9 أيام × 1.75/31 + 22 يوم × 2.5/31 = 2.282) + 4 × 2.5 | **22.782** |

زرار **Explain One Employee** في الإعدادات بيعرض نفس التفصيلة لأي موظف في أي شهر.

### التقارير

| التقرير | بيجاوب على |
|---|---|
| KSA Leave Accrual Statement | كل موظف استحق كام في كل شهر، وليه |
| KSA Leave Balance Reconciliation | هل اللي في السجل مطابق للي في Leave Allocation؟ أي فرق بيظهر |
| KSA Unpaid Leave Impact | كام يوم استحقاق ضاع بسبب الإجازة بدون راتب |
| KSA Leave Liability | رصيد الإجازات بالريال (الأجر اليومي = الشهري ÷ 30) |
| KSA Service Milestones | مين هيكمّل 5 سنين قريب (والمعدل هيتغير) |
| KSA Ticket Register | كل طلبات التذاكر مع الإجازة والحجز والتكلفة، وعمود **Needs Attention** بيقولك إيه اللي محتاج متابعة (إجازة اتلغت، مفيش إجازة، السفر عدّى ومفيش رقم حجز، التكلفة أعلى من السعر) |
| KSA Ticket Entitlements | الاستحقاقات وحالتها وأيام الصلاحية الباقية |
| KSA Ticket Cost Forecast | تكلفة التذاكر المتوقعة، مع رسم بياني |
| KSA Leave Salary Advance Register | كل صرف مقدم، مع فحص إن الموظف ماتصرفلوش كشفين لنفس الشهر |

كل تقرير فوقه **ملخص بالأرقام** (مثلاً: الطلبات، مستني اعتماد، المعتمد، محتاج متابعة) و**رسم بياني**.

### لوحة المتابعة

| الكارت | بيعرض |
|---|---|
| Leave Accrued This Year (Days) | الأيام اللي نزلت السنة دي |
| Leave Liability | قيمة أرصدة الإجازات بالريال (HR Manager بس، وبيتحدّث كل ساعة) |
| Ticket Cost This Year | أسعار التذاكر المعتمدة السنة دي |
| Salary Paid in Advance This Year | الرواتب المصروفة مقدماً |
| Available Ticket Entitlements | الاستحقاقات المتاحة |
| Ticket Entitlements Expiring in 60 Days | الاستحقاقات اللي هتنتهي قريب |
| Ticket Requests Pending Approval | طلبات مستنية HR |
| Ticket Requests Needing Attention | طلبات فيها مشكلة (بيفتح سجل التذاكر على اللي محتاج متابعة) |

والرسومات: الاستحقاق الشهري، تكلفة التذاكر بالشهر، الطلبات حسب الحالة، توقع التكلفة، الأيام بدون راتب بالشهر، الاستحقاقات حسب الحالة، والالتزام حسب القسم.

### المشاكل اللي اتلقت وإزاي اتحلّت

| # | المشكلة | السبب | الحل |
|---|---|---|---|
| 1 | HRMS بيرفض Leave Allocation بصفر يوم | `set_total_leaves_allocated` | الـ Allocation بيتعمل أول ما يكون فيه أيام فعلاً |
| 2 | ازدواج الاستحقاق | Leave Policy أو Earned Leave بيضيفوا أيام هما كمان | رفض أنواع Earned، وتخطي Allocations الخاصة بالـ Policy، وموافقة صريحة على اليدوي، وجدول Pre-flight |
| 3 | ضياع أيام ديسمبر | مهمة HRMS الليلية بتصفّر الـ Allocation اللي فيه قيد واحد بعد نهايته | الأيام بتنزل على Allocation السنة الجديدة (carry forward) |
| 4 | تصحيح شهر قديم بعد بداية السنة الجديدة | Allocation السنة القديمة اتقفل | التصحيح بينزل على الـ Allocation الحالي |
| 5 | مفيش رصيد في يناير | مفيش Allocation للسنة الجديدة لسه | بيتعمل Allocation جديد بالرصيد المرحّل |
| 6 | إلغاء Allocation | HRMS بيمسح قيوده من Ledger | السجل بيتعلم Reversed ويتنزّل تاني في التشغيل الجاي |
| 7 | إجازة بدون راتب اتسجلت متأخر، أو تاريخ تعيين اتعدّل | الشهر كان اتحسب خلاص | إعادة حساب تلقائية من الأحداث، وبتنزل كـ Correction |
| 8 | تعديل New Leaves Allocated يدوي بيبوّظ الرصيد | `on_update_after_submit` بيضيف الفرق | التطبيق بيخلي القيمة دايماً = مجموع الـ Ledger |
| 9 | تشغيلين في نفس الوقت | سباق على نفس الموظف | قفل على مستوى الموظف (row lock) |
| 10 | مسير الشركة بيفشل بـ "Duplicate Entry" | الموظف عنده كشف مقدم لنفس الشهر | الموظف بيتشال تلقائي من أي Payroll Entry تاني للشهر ده |
| 11 | المرتب المقدم ممكن يتحسب غياب | Payroll Settings على Attendance والأيام غير المسجلة = Absent | الصرف المقدم بيترفض مع رسالة واضحة |
| 12 | مسح طلب تذكرة Draft مش راضي | الاستحقاق مربوط بالطلب (LinkExistsError) | الربط بيتشال قبل المسح |
| 13 | أي حد ممكن يتضاف كمسافر | مفيش تحقق | المسموح بس المرافقين المسجلين على الموظف، مع حد السن والعدد |
| 14 | الموظف بيتشال من الـ Payroll Entry المقدم بتاعه نفسه | فلتر رقم 10 كان بيشتغل عليه هو كمان | علامة (flag) بتستثنيه |
| 15 | إلغاء الصرف المقدم بعد Submit المسير | الفحص كان في `on_cancel` بعد ما الحالة اتكتبت | الفحص اتنقل لـ `before_cancel` |
| 16 | طلب التذكرة من الاستحقاق مش بيتحفظ من الشاشة | Destination إجباري وكان بيتملا من السيرفر بس | بيتملا من الاستحقاق في الشاشة نفسها (اتلقت في تجربة المتصفح) |
| 17 | سطر الإجمالي في التقارير بيجمع السنين والمعدلات | Frappe بيجمع أي عمود رقمي | الأعمدة دي مستثناة من الإجمالي (اتلقت في تجربة المتصفح) |
| 18 | طلب التذكرة من الموبايل (ESS Hub) محتاج الموظف يختار الاستحقاق والوجهة بنفسه | الموبايل مش بيشغّل سكربتات Desk | السيرفر بيختار أقدم استحقاق متاح ووجهته، والموظف بيكتب تاريخ السفر بس |
| 19 | زرار Request Ticket في الإجازة كان بيفتح الطلب من غير الإجازة | الحقل كان No Copy، وFrappe بيتجاهل الحقول دي في القيم اللي بتتبعت للشاشة الجديدة | اتشال No Copy، والتكرار ممنوع من السيرفر (تذكرة واحدة لكل إجازة). اتلقت في تجربة المتصفح |
| 20 | إلغاء الإجازة لتعديل تواريخها هيترفض لو عليها تذكرة معتمدة | Frappe بيرفض إلغاء مستند مربوط بمستند Submitted | الإلغاء مسموح للتذكرة بس، والتذكرة بتنتقل للإجازة المعدّلة (اتعمل في التصميم واتغطّى باختبار) |
| 21 | لوحة KSA Leave & Tickets ماكانتش بتظهر بعد migrate | ملف الـ Dashboard كان في فولدر `dashboard/`، وFrappe بيدوّر في `<module>_dashboard/` | الملف اتنقل للفولدر الصح |
| 22 | دور Accounts Manager كان مكتوب على 4 تقارير وبيطلعله "You don't have permission" | Frappe بيطلب صلاحية Report على الشاشة اللي التقرير مبني عليها، وHRMS مش بيدّي الدور ده صلاحية على Leave Allocation ولا Salary Slip | الدور اتشال من التقارير، والدليل بيشرح إزاي تدّي المحاسب صلاحية لو محتاجها |
| 23 | زرار Generate Entitlements Now كان بيطلع خطأ JavaScript | الزرار كان بيرجّع نتيجة `frappe.call` (jQuery Deferred)، وFrappe بيستدعي عليها `.finally` | الزرار مابقاش بيرجّع حاجة (اتلقت في تجربة المتصفح) |
| 24 | رسم الطلبات والاستحقاقات حسب الحالة بيكتب الحالات بالإنجليزي | رسومات Group By في Frappe بتعرض القيمة زي ما هي من غير ترجمة | مصدر رسم صغير (KSA Status Breakdown) بيرجّع الحالات مترجمة ومن غير الملغي (اتلقت في تجربة المتصفح) |
| 25 | كلمة Liability في تقرير الالتزام اتترجمت "الخصوم" | ترجمة ERPNext المحاسبية للكلمة دي | اتغيرت لـ "Liability Amount" = قيمة الالتزام |

### اللي اتأكدنا منه واللي لأ

**اتأكد:**
- 105 اختبار آلي ناجحين على Frappe 15 و ERPNext 15 و HRMS 15، وعلى موقع فيه بيانات حقيقية. منهم 16 لإثبات الإجازة، و 17 للوحة والتقارير والدليل.
- تجربة بالمتصفح لكل الشاشات والتقارير الثمانية من غير أي خطأ JavaScript.
- التشغيل الحقيقي: Run Now من خلال الـ worker، و Explain، وطلب تذكرة لحد الاعتماد، وصرف مقدم لحد Submit كشف الراتب.
- ESS Hub على الموبايل بموظف عادي: الرصيد، وسجل الاستحقاق، والاستحقاقات، وتقديم طلب تذكرة وإرساله للاعتماد.
- شاشات Desk بالعربي من اليمين للشمال لمستخدم لغته عربي (ملف `locale/ar.po`).
- إثبات الإجازة في المتصفح من أول لآخر خطوة:
  - HR ماقدرتش تعتمد تذكرة قديمة من غير إجازة، والرسالة ظهرت بالعربي.
  - الموظفة قدّمت الإجازة من الموبايل، وبعدها قدّمت طلب التذكرة بتاريخ السفر بس، والسيرفر ربطه بالإجازة.
  - الاعتماد اترفض لحد ما الإجازة اتعتمدت، وبعدها اتعتمد.
  - زرار Request Ticket في شاشة الإجازة اشتغل.
- في المتصفح بالعربي: الـ Workspace بالكروت والرسومات، ولوحة KSA Leave & Tickets، والتقارير التسعة بالملخص والرسم، وكارت "طلبات تحتاج متابعة" بيفتح سجل التذاكر على الطلب المطلوب، وصفحة الدليل بالعربي والإنجليزي والانتقال للقسم من زرار الإعدادات والسياسة.
- **ملاحظة:** في Console المتصفح ممكن يظهر خطأ `removeChild` من مكتبة الرسومات بتاعة Frappe (frappe-charts) لما الرسم يتغير مقاسه وهو بيترسم أول مرة. ده بيحصل مع أي رسم وبالإنجليزي كمان، والرسم بيظهر سليم. مش من التطبيق.

**لسه ماتأكدش:**
- **النقاط القانونية السعودية:** المادة 109، وهل الإجازة بدون راتب بتأخر الخمس سنين، وأنهي بدلات تدخل في أجر الإجازة. لازم مراجعة من مستشار أو من سياسة شركتك.
- **Frappe 16:** مفيش بيئة v16 هنا.
- **قيود المحاسبة:** Bank Entry وقيود GL بتاعة المسير.
- **الأداء مع عدد كبير من الموظفين.**

---

## English

### What it does

| Part | What it does |
|---|---|
| Annual leave accrual | Adds 21/12 (1.75) days a month, or 30/12 (2.5) after 5 years of service. Unpaid leave stops accrual for its share of the month. Days land on standard HRMS **Leave Allocations**, so balances, Leave Applications and HRMS reports keep working as they are. |
| Travel tickets | Ticket policy (every 1 or 2 years) with a fare per destination and traveller type. Entitlements are generated on schedule; a ticket (or its cash) is given with an actual, approved annual leave. The employee requests and HR approves. |
| Salary in advance | From an approved leave, HR clicks one button and gets a single-employee **Payroll Entry** for that month; the company's regular payroll skips the employee for that month. |
| 9 reports | Accrual statement, balance reconciliation, unpaid-leave impact, leave liability (SAR), service milestones, ticket register, ticket entitlements, ticket cost forecast, salary advance register. Each has summary numbers on top and a chart. |
| Dashboard | 8 number cards and 7 charts on the workspace and on the **KSA Leave & Tickets** dashboard. |
| Settings guide | An in-app **Settings Guide** page in Arabic and English that explains every setting, with a button on the settings form and on each ticket policy. |

### Install

```bash
bench get-app https://github.com/Mhossam-a/hrsa
bench --site <site> install-app ksa_leave_tickets
bench --site <site> migrate
```

- The repository is **hrsa**; the Frappe app inside it is **ksa_leave_tickets**. bench reads the app name from `pyproject.toml`, so install-app uses `ksa_leave_tickets`.
- Requires ERPNext and HRMS version 15.
- A **KSA Leave Tickets** workspace is added, with the cards, charts and shortcuts.

### Setup

> Every setting, with examples, is explained in the [settings guide](ksa_leave_tickets/guide/settings_en.md), also inside the app as **Settings Guide**.

1. **Leave Type** (standard HRMS): a normal type, with **Is Carry Forward** if balances roll over. Do **not** tick Is Earned Leave; the app refuses it because HRMS would add days too. The unpaid type must have **Is LWP**.
2. **KSA Leave Settings**:
   - Pick the leave type and company. Set **Accrue From Month**; balances before it come from opening allocations.
   - Keep 21 / 30 days and the 5-year threshold, with Proportional unpaid days and Recheck Last 3 Months.
   - Start in **Preview**, review the log, then switch to **Live**. The pre-flight table lists anything that could double-count.
3. **Employee**: Exclude from KSA Leave Accrual, KSA Service Start Date (when service started before the joining date), Ticket Policy, Ticket Destination and Dependents.
4. **Tickets**: set up Destinations, then a Ticket Policy with cycle, validity, class, coverage, age limit, fares and an optional cash component. Entitlements follow the joining date.
   - **Proof of Leave** on the policy has three settings:
     - **Requires an Annual Leave** (on by default).
     - **Minimum Leave (Days)** (0 means any length).
     - **Travel Margin (Days)** (default 2): how many days before the leave the departure may be, and after it the return.
5. **Salary in advance**: on a submitted, approved Leave Application, click **Pay Salary in Advance**, pick the month, then in the Payroll Entry click **Create Salary Slips** and **Submit Salary Slip**.

### Tickets go with an annual leave

An entitlement means the employee *may* have a ticket. Using it needs proof that they are going on leave:
- **Linking:**
  - The ticket request links to a **Leave Application**.
  - If the link is left empty, the server picks the employee's annual leave that covers the departure date. Without a departure date, it takes the first upcoming leave and copies its dates.
  - On the leave form, **Request Ticket** opens a request prefilled with the leave, the entitlement and the dates.
- **Approval:** the request can be saved and sent while the leave is pending, but it can't be approved before the leave is approved.
- **Checks:**
  - The leave belongs to the same employee and is of the settings' annual leave type.
  - It isn't cancelled or rejected, and it isn't shorter than the minimum.
  - It didn't end before the entitlement fell due.
  - The departure and return dates fit the leave, within the margin.
  - There is one ticket per leave.
- **Changed leave:**
  - A leave with a ticket can still be cancelled, so HR can amend its dates. The ticket moves to the amended leave on submit, with a comment and a warning if the departure no longer fits.
  - If the leave is cancelled and not amended, the request gets a comment, and HR can link another leave even after approval.
- **HR exception:** only HR can tick **Leave Exception** with a reason (for example, the company postponed the leave). Employees can't set it.

What other systems and companies do (researched 2026-12-21):
- **Products:**
  - **Jisr** has the same rule, "Tickets are booked only with annual leave" (an approved annual leave must be attached), plus "Allow Exception Requests".
  - An **Odoo** Gulf air-ticket module creates the ticket request from the annual leave in one click.
  - **ZenHR, Bayzat and Keka** document policies, balances and encashment, but no link to leave.
  - **ERPNext/HRMS** has nothing built in.
- **Saudi practice:**
  - The annual ticket is contractual; the labour law itself covers the final return ticket (Article 40).
  - The common reading is that the ticket goes with the employee actually travelling, unless the contract says otherwise.
  - Some company policies require a minimum leave (e.g. 15 days) for ticket cash.
- **Our own choice:** the 2-day travel margin has no external source; adjust it to your policy.

### Dashboard and reports

- **Number cards:** leave accrued this year, leave liability (HR Manager only, refreshed hourly), ticket cost this year, salary paid in advance, available entitlements, entitlements expiring in 60 days, requests pending approval, and requests needing attention.
- **Charts:** monthly accrual, ticket cost by month, requests by status, cost forecast, unpaid days by month, entitlements by status, liability by department.
- **KSA Ticket Register** (new): every ticket request with its leave, booking and cost. Its **Needs Attention** column flags:
  - a leave that was cancelled, rejected or deleted;
  - no leave when the policy needs one;
  - an exception without a reason;
  - a request still waiting for the leave's approval;
  - a passed departure with no booking number;
  - an actual cost above the fare.
- Every report has summary numbers on top and a chart.

### How the numbers are calculated

`month = Σ over days (rate of that day ÷ days in month) × employed × (1 − unpaid share)`, rounded to 3 decimals.
The higher rate starts on the anniversary that completes the threshold (29 Feb → 28 Feb).
**Explain One Employee** in the settings shows the breakdown, e.g. `9 d × 1.75/31 + 22 d × 2.5/31 = 2.282`.

### Problems found and fixed

These are the 25 rows in the Arabic table above:
1. HRMS rejects zero allocations.
2. Double accrual through Leave Policy or Earned Leave.
3. HRMS nightly expiry wiping December.
4. Corrections after year rollover.
5. No balance in January.
6. Cancelled allocations.
7. Late unpaid leave or changed dates.
8. Manual edits of New Leaves Allocated.
9. Concurrent runs.
10. "Duplicate Entry" in company payroll.
11. Attendance-based payroll marking advance days absent.
12. Draft ticket deletion blocked.
13. Arbitrary travellers.
14. The advance being removed from its own payroll entry.
15. Cancel guard placement.
16. Ticket request Destination not filled in the form.
17. Report totals summing years and rates.
18. Ticket requests from the ESS Hub mobile app needing the entitlement and destination picked by hand (the server now picks them).
19. **Request Ticket** on the leave opened the request without the leave: the field was No Copy, which Frappe drops from prefilled values. No Copy was removed; duplicates are stopped by the one-ticket-per-leave check.
20. Cancelling a leave to amend its dates would be refused while an approved ticket links to it. The cancel is allowed for the ticket link only, and the ticket moves to the amended leave.
21. The dashboard wasn't imported on migrate: its file was in `dashboard/`, but Frappe reads `<module>_dashboard/`. Moved.
22. Four reports listed Accounts Manager, but that role got "You don't have permission": Frappe needs report permission on the report's DocType, and HRMS gives the role none on Leave Allocation or Salary Slip. The role was removed, and the guide explains how to give an accountant access.
23. **Generate Entitlements Now** threw a JavaScript error: the button returned the `frappe.call` jQuery Deferred, and Frappe calls `.finally` on it. The handler no longer returns it. Found in the browser.
24. The status charts showed English statuses on an Arabic desk: Frappe's Group By charts don't translate values. A small chart source (KSA Status Breakdown) returns translated statuses. Found in the browser.
25. "Liability" was translated with ERPNext's accounting word "الخصوم" (liabilities). The label is now "Liability Amount".

### Verified / not verified

**Verified:**
- 105 automated tests pass on Frappe/ERPNext/HRMS 15, on a site with live data (16 for the leave rule, 17 for the dashboard, reports and guide).
- A browser pass over every screen and all 8 reports found no JavaScript errors.
- These were run end to end in the browser: Run Now through the background worker, Explain, the ticket request through approval, and the salary advance through salary slip submission.
- ESS Hub on a phone as a regular employee: balance, accrual log, entitlements, and a ticket request created and sent for approval.
- Desk screens in Arabic (right to left) for a user whose language is Arabic (`locale/ar.po`).
- The leave rule end to end in the browser:
  - Approving an old request without a leave was refused, with the message in Arabic.
  - The employee applied for leave on the phone, then requested a ticket with only a departure date, and the server linked the leave.
  - Approval was refused until the leave was approved, then went through.
  - **Request Ticket** on the leave form worked.
- In the browser in Arabic: the workspace cards and charts, the KSA Leave & Tickets dashboard, all nine reports with summary and chart, the "needing attention" card opening the register on the right request, and the guide page in both languages, opened at the right section from the settings and policy buttons.
- **Note:** the browser console can show a `removeChild` error from Frappe's chart library (frappe-charts) when a chart is resized during its first draw. It happens with any chart and in English too, and the chart still draws correctly. It doesn't come from this app.

**Not verified:**
- Saudi legal interpretation (Article 109 details, whether unpaid leave delays the 5-year mark, which allowances count for leave pay).
- Frappe/HRMS 16.
- Payroll accounting (bank entry, GL).
- Performance at scale.

### Tests

```bash
bench --site <test-site> set-config allow_tests true
bench --site <test-site> run-tests --app ksa_leave_tickets
```

Run them on a test site. Some HRMS payroll code commits on its own, and the tests guard against that, but a production site is still the wrong place.

### License

MIT
