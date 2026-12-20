# KSA Leave & Tickets

Saudi annual leave accrual, travel tickets and salary-in-advance on top of ERPNext HRMS.
It adds to the standard HRMS screens (Leave Type, Leave Allocation, Leave Application,
Payroll Entry, Additional Salary) and never replaces them.

[العربية](#بالعربية) · [English](#english)

---

## بالعربية

### التطبيق بيعمل إيه

| الجزء | الوظيفة |
|---|---|
| استحقاق الإجازة السنوية | يضيف للموظف كل شهر 21 يوم ÷ 12 (1.75)، أو 30 ÷ 12 (2.5) بعد 5 سنين خدمة. الإجازة بدون راتب توقف الاستحقاق بنسبة أيامها. الأيام بتنزل على **Leave Allocation** العادي في HRMS، فرصيد الإجازة وطلب الإجازة وتقارير HRMS كلها شغالة زي ما هي. |
| تذاكر السفر | سياسة تذاكر (كل سنة أو كل سنتين)، وسعر تذكرة لكل وجهة ولكل نوع مسافر (الموظف، الزوجة، الطفل). استحقاق التذكرة بيتولّد تلقائي في ميعاده، والموظف يقدّم طلب و HR تعتمده. فيه خيار بدل نقدي على المرتب. |
| صرف الراتب مقدماً مع الإجازة | من طلب إجازة معتمد، HR تدوس زرار واحد فيتعمل **Payroll Entry** للموظف ده لوحده عن الشهر المطلوب، ومسير الرواتب العادي للشركة يتخطاه في الشهر ده. |
| 8 تقارير | كشف الاستحقاق، مطابقة الأرصدة، أثر الإجازة بدون راتب، التزام الإجازات بالريال، مواعيد الخمس سنين، استحقاقات التذاكر، توقع تكلفة التذاكر، وسجل صرف الراتب مقدماً. |

### التثبيت

```bash
bench get-app https://github.com/<owner>/ksa_leave_tickets
bench --site <site> install-app ksa_leave_tickets
bench --site <site> migrate
```

محتاج ERPNext و HRMS على الإصدار 15. بعد التثبيت هتلاقي Workspace اسمه **KSA Leave Tickets**.

### الإعداد خطوة بخطوة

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
| KSA Ticket Entitlements | الاستحقاقات وحالتها وأيام الصلاحية الباقية |
| KSA Ticket Cost Forecast | تكلفة التذاكر المتوقعة، مع رسم بياني |
| KSA Leave Salary Advance Register | كل صرف مقدم، مع فحص إن الموظف ماتصرفلوش كشفين لنفس الشهر |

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

### اللي اتأكدنا منه واللي لأ

**اتأكد:**
- 72 اختبار آلي ناجحين على Frappe 15 و ERPNext 15 و HRMS 15، وعلى موقع فيه بيانات حقيقية.
- تجربة بالمتصفح لكل الشاشات والتقارير الثمانية من غير أي خطأ JavaScript.
- التشغيل الحقيقي: Run Now من خلال الـ worker، و Explain، وطلب تذكرة لحد الاعتماد، وصرف مقدم لحد Submit كشف الراتب.
- ESS Hub على الموبايل بموظف عادي: الرصيد، وسجل الاستحقاق، والاستحقاقات، وتقديم طلب تذكرة وإرساله للاعتماد.
- شاشات Desk بالعربي من اليمين للشمال لمستخدم لغته عربي (ملف `locale/ar.po`).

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
| Travel tickets | Ticket policy (every 1 or 2 years) with a fare per destination and traveller type. Entitlements are generated on schedule; the employee requests and HR approves. Optional cash in lieu through payroll. |
| Salary in advance | From an approved leave, HR clicks one button and gets a single-employee **Payroll Entry** for that month; the company's regular payroll skips the employee for that month. |
| 8 reports | Accrual statement, balance reconciliation, unpaid-leave impact, leave liability (SAR), service milestones, ticket entitlements, ticket cost forecast, salary advance register. |

### Install

```bash
bench get-app https://github.com/<owner>/ksa_leave_tickets
bench --site <site> install-app ksa_leave_tickets
bench --site <site> migrate
```

Requires ERPNext and HRMS version 15. A **KSA Leave Tickets** workspace is added.

### Setup

1. **Leave Type** (standard HRMS): a normal type, with **Is Carry Forward** if balances roll over. Do **not** tick Is Earned Leave; the app refuses it because HRMS would add days too. The unpaid type must have **Is LWP**.
2. **KSA Leave Settings**:
   - Pick the leave type and company. Set **Accrue From Month**; balances before it come from opening allocations.
   - Keep 21 / 30 days and the 5-year threshold, with Proportional unpaid days and Recheck Last 3 Months.
   - Start in **Preview**, review the log, then switch to **Live**. The pre-flight table lists anything that could double-count.
3. **Employee**: Exclude from KSA Leave Accrual, KSA Service Start Date (when service started before the joining date), Ticket Policy, Ticket Destination and Dependents.
4. **Tickets**: set up Destinations, then a Ticket Policy with cycle, validity, class, coverage, age limit, fares and an optional cash component. Entitlements follow the joining date.
5. **Salary in advance**: on a submitted, approved Leave Application, click **Pay Salary in Advance**, pick the month, then in the Payroll Entry click **Create Salary Slips** and **Submit Salary Slip**.

### How the numbers are calculated

`month = Σ over days (rate of that day ÷ days in month) × employed × (1 − unpaid share)`, rounded to 3 decimals.
The higher rate starts on the anniversary that completes the threshold (29 Feb → 28 Feb).
**Explain One Employee** in the settings shows the breakdown, e.g. `9 d × 1.75/31 + 22 d × 2.5/31 = 2.282`.

### Problems found and fixed

These are the 18 rows in the Arabic table above:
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

### Verified / not verified

**Verified:**
- 72 automated tests pass on Frappe/ERPNext/HRMS 15, on a site with live data.
- A browser pass over every screen and all 8 reports found no JavaScript errors.
- These were run end to end in the browser: Run Now through the background worker, Explain, the ticket request through approval, and the salary advance through salary slip submission.
- ESS Hub on a phone as a regular employee: balance, accrual log, entitlements, and a ticket request created and sent for approval.
- Desk screens in Arabic (right to left) for a user whose language is Arabic (`locale/ar.po`).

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
