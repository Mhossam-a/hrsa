# KSA HR

Saudi annual leave accrual, travel tickets, social insurance (GOSI), residency documents, salary in advance, end of service, a live people board and an employee mobile app (`/ess`) on top of ERPNext HRMS.
It adds to the standard HRMS screens (Leave Type, Leave Allocation, Leave Application,
Payroll Entry, Additional Salary) and never replaces them.

[العربية](#بالعربية) · [English](#english)

**دليل الإعدادات / Settings guide:** [العربية](ksa_leave_tickets/guide/ar/start.md) · [English](ksa_leave_tickets/guide/en/start.md)

**الشرح بالصور / Picture guide (Arabic):** [docs/wiki](docs/wiki/README.md) · [طريقة تركيبه على Frappe Wiki](#wiki)

---

## بالعربية

### التطبيق بيعمل إيه

| الجزء | الوظيفة |
|---|---|
| عقد الموظف في شاشة واحدة | **KSA Employment Contract**: تواريخ العقد، والراتب، وفئة الإجازات، وتذاكر الموظف وعائلته، والوردية، وقائمة العطل. لما تعتمده بيتعملوا كلهم مرة واحدة على شاشات HRMS العادية، وجدول قبل الاعتماد بيوريك إيه اللي هيتغير. تجديد وتعديل شروط بزرار، وتنبيه قبل نهاية العقد، والإلغاء بيرجّع كل حاجة. |
| لوحة الموظفين | **People Board**: صفحة حية متحركة للـ HR. مين في إجازة ومين موجود لكل قسم، والمستندات اللي قربت تنتهي، والتأمينات، والتذاكر. دوس على أي رقم أو قسم تشوف ناسه، وبتتحدّث لوحدها. |
| التأمينات الاجتماعية | نصيب الموظف ونصيب الشركة كل شهر حسب فئته (سعودي، سعودي على النظام الجديد، خليجي، غير سعودي). النسب جدول بتواريخ تعدّله من الإعدادات. الخصم من الراتب بالبند اللي عندك أو تلقائي، وقيد نصيب الشركة بزرار. |
| الإقامات والمستندات | الإقامة ورخصة العمل والتأمين الطبي والجواز، للموظف وعائلته. تنبيه قبل الانتهاء، وزرار **Renew** بيحفظ التاريخ الجديد والتكلفة والمرفق. |
| صفحة لكل موظف | **صفحتي**: الموظف بيدخل يلاقي رصيد إجازاته وتذاكره وعقده وراتبه وورديته، وأزرار لكل طلب متقسمة فئات، وكل طلباته وعند مين دلوقتي. والـ HR يفتح صفحة أي موظف. |
| استحقاق الإجازة السنوية | يضيف للموظف كل شهر 21 يوم ÷ 12 (1.75)، أو 30 ÷ 12 (2.5) بعد 5 سنين خدمة. الإجازة بدون راتب توقف الاستحقاق بنسبة أيامها. الأيام بتنزل على **Leave Allocation** العادي في HRMS، فرصيد الإجازة وطلب الإجازة وتقارير HRMS كلها شغالة زي ما هي. |
| تذاكر السفر | سياسة تذاكر (كل سنة أو كل سنتين)، وسعر تذكرة لكل وجهة ولكل نوع مسافر (الموظف، الزوجة، الطفل). استحقاق التذكرة بيتولّد تلقائي في ميعاده، والتذكرة (أو بدلها النقدي) بتتصرف مع إجازة سنوية فعلية ومعتمدة. الموظف يقدّم طلب ويحدد مسافر لوحده ولا مع عائلته، و HR تعتمده. وتقدر تسمح للعائلة تسافر في وقت تاني. |
| صرف الراتب مقدماً مع الإجازة | من طلب إجازة معتمد، HR تدوس زرار واحد فيتعمل **Payroll Entry** للموظف ده لوحده عن الشهر المطلوب، ومسير الرواتب العادي للشركة يتخطاه في الشهر ده. ولو راجع قبل يوم الصرف، «أيام الإجازة بس» بتضيف أجر أيام الإجازة على راتب الشهر اللي قبله وتخصمه من راتب الشهر ده. |
| تسوية الإجازة في نهاية الخدمة (المادة 111) | زرار **Leave Settlement** في ملف الموظف بعد تسجيل تاريخ خروجه. بيحسب الرصيد لحد يوم الخروج (ومعاه الاستحقاق اللي لسه مانزلش) × الأجر اليومي (الشهري ÷ 30)، ويصرفه كـ **Additional Salary** مع آخر راتب. |
| تذكرة العودة النهائية (المادة 40) | زرار **Return Ticket Decision** في ملف الموظف بعد تسجيل تاريخ خروجه. بيقول مين يدفع تذكرة الرجوع (الشركة أو الموظف أو مفيش تذكرة) وليه، وبيحسب سعرها من سياسة التذاكر. لغير السعوديين بس. |
| أقل مدة خدمة قبل الإجازة السنوية | إعداد بالشهور (الافتراضي 0 = مفيش حد). الإجازة السنوية قبل المدة دي بتترفض، وHR Manager بيطلعله تنبيه بس عشان الاستثناءات. |
| طريقة المادة 116 | طريقة رابعة للإجازة بدون راتب: أول 20 يوم من كل إجازة بدون راتب بيفضلوا يستحقوا، واللي بعدهم بس بيوقف الاستحقاق. |
| ناس 21 يوم وناس 30 يوم | من شاشة الإعدادات، زرار **Add a Leave Category**: تكتب عدد الأيام وتعلّم على الموظفين من قايمة فيها بحث وفلتر بالقسم وأيام كل واحد دلوقتي. وتنفع فئة أيامها بتزيد، مثلاً 25 وبعد 3 سنين 35. الترقية بتتضاف بتاريخها، والشهور اللي قبلها بتفضل زي ما هي. اللي مالوش فئة بياخد أرقام النظام. |
| موعد نزول الرصيد | تختار: نهاية الشهر، أو أول الشهر، أو يوم الالتحاق من كل شهر، أو كل يوم. المجموع في السنة واحد، وتقدر تغيّر الاختيار في أي وقت من غير ما يوم يتحسب مرتين أو يضيع. |
| مكافأة نهاية الخدمة ومخصصها (المادة 84) | **EOSB Provision**: كل شهر بيحسب المستحق لكل موظف (نهاية الخدمة ورصيد الإجازة) ويقيّد الفرق بس. ده تطبيق **eosb_provision** القديم، بنفس المستندات والبيانات، وإعداداته بقت تاب في شاشة الإعدادات الواحدة. وزرار **Create Saudi Gratuity Rule** بيعمل القاعدة السعودية بخطوة واحدة. |
| المكافأة حسب سبب ترك العمل (المواد 80 و 85 و 87) | إعداد مقفول لحد ما تشغّله. الأسباب والنسب جدولين تعدّلهم، والـ HR بيختار السبب في شاشة Gratuity، وفيه استثناء لـ HR Manager بسبب مكتوب. |
| تطبيق الموبايل للموظفين | على **`https://موقعك/ess`**، بالعربي والإنجليزي، وبيتثبت من المتصفح: حضور وانصراف، إجازات، تذاكر، كشوف راتب، عهد، موافقات، وأي DocType تختاره. ده تطبيق **ess_hub** القديم، وإعداداته بقت تاب في شاشة الإعدادات الواحدة. |
| شاشة إعدادات واحدة | **KSA HR Settings** فيها كل حاجة في تابات: الإجازة السنوية، الإجازة بدون راتب، الراتب، التذاكر، التأمينات والإقامات، نهاية الخدمة، تطبيق الموبايل، والمقارنة بالنظام. الأيام والسنين والمادة 116 وعدد أيام الشهر ويوم صرف الراتب ومصدر الأجر، وإن الراتب المقدم يتعمل بزرار أو لوحده عند الموافقة. القيم الافتراضية هي نظام العمل السعودي، وجدول في الإعدادات بيقارن قيمك بيه وزرار يرجّعها. |
| 15 تقرير | الموجودين والإجازات حسب القسم، التأمينات، الإقامات والمستندات، العقود، كشف الاستحقاق، مطابقة الأرصدة، أثر الإجازة بدون راتب، التزام الإجازات بالريال، مواعيد الخمس سنين، سجل طلبات التذاكر، استحقاقات التذاكر، توقع تكلفة التذاكر، سجل صرف الراتب مقدماً، رصيد مخصص نهاية الخدمة، وفحص تعيين الرواتب. كل تقرير فوقه ملخص بالأرقام وتحته رسم بياني. |
| لوحة متابعة | 11 كارت أرقام و 7 رسومات في الـ Workspace وفي لوحة **KSA Leave & Tickets**. |
| دليل الإعدادات | صفحة **Settings Guide** جوه النظام بالعربي والإنجليزي، متقسمة 11 تاب بالموضوع، كل تاب بيبدأ بملخص، وفيها بحث. وليها زرار في شاشة الإعدادات وفي سياسة التذاكر. |

### التثبيت

```bash
bench get-app https://github.com/Mhossam-a/hrsa
bench --site <site> install-app ksa_leave_tickets
bench --site <site> migrate
```

- اسم الـ repo **hrsa**، بس اسم التطبيق جوه Frappe **ksa_leave_tickets**. bench بيعرف الاسم لوحده من `pyproject.toml`، فأمر install-app بيكون بـ `ksa_leave_tickets`.
- بيشتغل على ERPNext و HRMS الإصدار 15 و 16.
- **الشاشات فين؟** جوه الموارد البشرية باسم **KSA HR** (الموارد البشرية السعودية). في الإصدار 16: افتح **Frappe HR** وهتلاقيه آخر أيقونة في الشريط الجانبي. في الإصدار 15: في القايمة الجانبية، افتح السهم جنب **HR**.

**لو عندك `ess_hub` أو `eosb_provision` القديم:** الاتنين بقوا جوه التطبيق ده. خد Backup، وحدّث hrsa واعمل migrate **الأول**، وبعدها شيل القديم:

```bash
bench --site <site> uninstall-app ess_hub
bench --site <site> uninstall-app eosb_provision
```

- البيانات والإعدادات بتتنقل لوحدها: شاشات الموبايل وألوانه وشكل الطلبات، والمخصصات وقيودها.
- الموظفين مش هيعملوا حاجة: نفس الرابط `/ess` ونفس الأيقونة على الموبايل.
- **لو شلت القديم قبل تحديث hrsa، Frappe هيمسح جداوله.** التفاصيل في الدليل: [ess_hub](ksa_leave_tickets/guide/ar/pages.md#old-ess-app) و [eosb_provision](ksa_leave_tickets/guide/ar/leaving.md#old-eosb-app).

### الإجازة السنوية: 4 خطوات، وفئات 21 و 30 يوم

<img src="docs/screenshots/settings-leave-ar.png" width="560"> <img src="docs/screenshots/leave-category-ar.png" width="380">

- **KSA HR** ثم **كل الإعدادات**، تاب **الإجازة السنوية**: نوع الإجازة، وعدد الأيام، وموعد نزول الرصيد، وبعدين المراجعة والتشغيل.
- الشاشة بتفتح على الإعدادات الأساسية بس. الباقي مضبوط على نظام العمل، وبيظهر بزرار **عرض كل الإعدادات**.
- [الشرح الكامل](ksa_leave_tickets/guide/ar/leave.md#leave-settings)

### عقد الموظف: كل حاجة في شاشة واحدة

<img src="docs/screenshots/contract-ar.png" width="560">

- زرار **العقد** في ملف الموظف، أو **KSA HR** ثم **العقود**. الخانات بتيجي مليانة باللي عند الموظف دلوقتي، وانت بتغيّر المختلف بس.
- الجدول اللي تحت بيوريك كل حاجة هتتغير قبل ما تعتمد. **HR User** بيجهّز، و **HR Manager** بيعتمد.
- السكن والنقل وأي مبالغ ضفتها على Salary Structure Assignment بتظهر في العقد وتكتبها فيه ([الشرح](ksa_leave_tickets/guide/ar/contract.md#salary-amounts)).
- عندك موظفين قدامى؟ سجّل العقد الحالي بس، واحد واحد أو بملف Import ([الخطوات](ksa_leave_tickets/guide/ar/contract.md#current-employees)).
- لو حصل خطأ مفيش حاجة بتتعمل خالص، والإلغاء بيرجّع كل حاجة. وبيترفض لو فيه قسيمة راتب أو حضور متسجلين على العقد.
- [الشرح الكامل](ksa_leave_tickets/guide/ar/contract.md#contract)

### صفحتي: صفحة لكل موظف

<img src="docs/screenshots/my-page-ar.png" width="560">

- الموظف اللي مالوش شغل تاني على النظام بيدخل عليها على طول. وتقدر تقفل ده من تاب **صفحتي** في الإعدادات.
- أنواع الطلبات وفئاتها هي نفس جدول الشاشات في تاب **Mobile App**، فقائمة واحدة للاتنين.
- الموظف بيشوف بياناته هو بس. الـ HR عنده زرار **صفحة الموظف** في ملف أي موظف.
- [الشرح الكامل](ksa_leave_tickets/guide/ar/pages.md#my-page)

### لوحة الموظفين

<img src="docs/screenshots/people-board-ar.png" width="720">

- **KSA HR** ثم **People Board**. 4 أرقام فوق: في إجازة، ومستندات للتجديد، والتأمينات، والتذاكر الجاهزة. كل رقم بيفتح تفاصيله.
- التاريخ فوق بيوريك أي يوم فات أو جاي، ورسمة الـ 30 يوم الجاية بتوريك الزحمة قبل ما توافق على إجازة.
- كل واحد بيشوف الموظفين اللي صلاحياته بتسمح بيهم بس.
- [الشرح الكامل](ksa_leave_tickets/guide/ar/board.md#people-board)

### التأمينات والإقامات

1. في **KSA HR Settings**، تاب **Insurance and Residency**: زرار **Find Them for Me** بيلاقي بند الأساسي وبند السكن.
2. في ملف كل موظف، تاب **Saudi HR**: الفئة، وتواريخ الإقامة ورخصة العمل والتأمين الطبي. الفئة بتتحدد لوحدها من رقم الهوية.
3. كل شهر: تقرير **KSA Social Insurance**، ومنه زرار قيد نصيب الشركة.

النسب المتسجلة هي نسب موقع التأمينات وقت كتابة التطبيق. راجعها عندهم قبل أول شهر. [التأمينات](ksa_leave_tickets/guide/ar/insurance.md#insurance) و [الإقامات](ksa_leave_tickets/guide/ar/residency.md#residency)

### تطبيق الموبايل

| الرئيسية | الإجازات | تقديم إجازة | الحضور |
|:--:|:--:|:--:|:--:|
| <img src="docs/screenshots/home-ar.png" width="200"> | <img src="docs/screenshots/leave-ar.png" width="200"> | <img src="docs/screenshots/leave-apply-ar.png" width="200"> | <img src="docs/screenshots/attendance-ar.png" width="200"> |

الموظف يفتح `https://موقعك/ess` من الموبايل، وبعدها **حسابي** ثم **تثبيت التطبيق**. محتاج HTTPS، ومستخدم مربوط بملف الموظف (User ID). [شرح إعدادات الموبايل](ksa_leave_tickets/guide/ar/pages.md#mobile)

### الإعداد خطوة بخطوة

<a id="wiki"></a>

### الشرح بالصور على Frappe Wiki

الصفحات في [docs/wiki](docs/wiki/README.md): كل شاشة بصورة عليها أرقام، وتحتها شرح كل خانة. الـ wiki بيقراها من GitHub، وبيتحدّث لوحده مع كل تعديل.

1. من Frappe Cloud ركّب تطبيق **Wiki** (الإصدار 3) على موقعك.
2. افتح `/wiki-app`، وبعدها **Settings** ثم **GitHub Sync** ثم **Create GitHub App**. دي مرة واحدة بس.
3. دوس **New Space** واكتب الاسم، والرابط `hr-guide`، وعلّم **Synced from GitHub?**
4. اختار الـ repository والفرع `main`، وفي **Docs folder** اكتب `docs/wiki`، ودوس **Create**.

الصور فيها بيانات تجريبية بس، لأن الـ wiki بيخلّي الصور متاحة لأي حد معاه رابطها. لو شكل شاشة اتغير، `docs/pictures.js` بيصوّرها تاني من موقع تجريبي.

> الشرح الكامل لكل إعداد، بالأمثلة، في [دليل الإعدادات](ksa_leave_tickets/guide/ar/start.md). نفس الدليل جوه النظام: **Settings Guide**.

**1. نوع الإجازة (Leave Type) — من HRMS نفسه**
- اعمل نوع إجازة عادي، مثلاً "الإجازة السنوية"، وفعّل **Is Carry Forward** لو الرصيد بيترحّل.
- **ماتفعّلش** Is Earned Leave. التطبيق بيرفض النوع ده، لأن HRMS ساعتها هيضيف أيام هو كمان والرصيد هيتحسب مرتين.
- نوع الإجازة بدون راتب (Leave Without Pay) لازم يكون عليه **Is LWP**.

**2. KSA HR Settings**

| الحقل | القيمة المقترحة | ملاحظة |
|---|---|---|
| Annual Leave Type | نوع الإجازة السنوية | |
| Company | شركتك | فاضي = كل الشركات |
| Accrue From Month | أول الشهر الجاي | الرصيد اللي قبل الشهر ده بيدخل كـ Leave Allocation افتتاحي |
| Allocation Period | Calendar Year | أو Leave Period لو بتستخدم Leave Period في HRMS |
| Days per Year in the First Years / After Them | 21 / 30 | |
| First Years (Years of Service) | 5 | المعدل الأعلى بيبدأ من يوم إتمام الخمس سنين بالظبط |
| Add the Days | End of the Month | أو Start of the Month، أو Joining Day of Each Month، أو Every Day |
| Unpaid Days Method | Article 116 | أول 20 يوم من كل إجازة بدون راتب بيفضلوا يستحقوا. أو **Proportional**: كل يوم بدون راتب بيلغي حصته من الشهر |
| Count Partially Paid Leave | لا | لو اتفعّل، الإجازة نصف المدفوعة بتخصم بنسبة الجزء غير المدفوع |
| Count Absent Attendance as Unpaid | لا | لو اتفعّل، الغياب (Absent) بيتحسب يوم بدون راتب |
| Recheck Last N Months | 3 | كل ليلة بيعيد حساب آخر 3 شهور عشان يلقط أي إجازة اتسجلت متأخر |
| Mode | Preview في الأول | بيحسب ويسجّل في السجل من غير ما يلمس الأرصدة. راجع، وبعدين حوّله Live |
| Minimum Service Before Annual Leave (Months) | 0 | مثلاً 3: الإجازة السنوية ماتبدأش قبل 3 شهور من بداية الخدمة |
| Leave Payout Salary Component | بند Earning | البند اللي التسوية بتصرف بيه الرصيد في نهاية الخدمة |
| Monthly Wage Comes From | Salary Structure Assignment Base | الأجر الشهري للتسوية والراتب المقدم والالتزام (أو Last Salary Slip Gross، أو Manual). **Gratuity Rule Components** بيخلّيه نفس أجر نهاية الخدمة |
| Gratuity Rule | زرار Create Saudi Gratuity Rule | البنود اللي فيها هي الأجر، والشرايح هي عدد الشهور عن كل سنة |
| Company Accounts | سطر لكل شركة | حسابات مصروف ومخصص نهاية الخدمة والإجازات |
| Create the Provision | By Hand في الأول | أو Every Month بعد ما تعتمد مخصص افتتاحي |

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

**6. نهاية الخدمة (تسوية رصيد الإجازة)**
- حط **Relieving Date** في ملف الموظف، ودوس **Leave Settlement**.
- احفظ: الأيام = رصيد HRMS يوم الخروج + الاستحقاق اللي لسه مانزلش لحد اليوم ده، والمبلغ = الأيام × (الراتب ÷ 30). التفصيل مكتوب في الشاشة.
- اعمل Submit: بيتعمل **Additional Salary** بالمبلغ في شهر الخروج. بعدها أي إجازة سنوية جديدة للموظف بتترفض، وتقرير الالتزام بيشيله.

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
| KSA Presence by Department | مين في إجازة ومين موجود في أي يوم، لكل قسم |
| KSA Social Insurance | تأمينات الشهر: نصيب كل موظف ونصيب الشركة، والفرق عن اللي اتخصم في كشف الراتب |
| KSA Residency and Documents | أي إقامة أو رخصة أو تأمين أو جواز انتهى أو قرب، وتكلفة التجديد |
| KSA Employment Contracts | مين عقده قرب يخلص، ومين خلص وماتجددش، ومين مالوش عقد متسجل |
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
| Employees on Leave Today | كام موظف في إجازة النهاردة (بيفتح لوحة الموظفين) |
| Documents to Renew | إقامات ورخص وتأمين وجوازات انتهت أو قربت |
| Leave Accrued This Year (Days) | الأيام اللي نزلت السنة دي |
| Leave Liability | قيمة أرصدة الإجازات بالريال (HR Manager بس، وبيتحدّث كل ساعة) |
| Ticket Cost This Year | أسعار التذاكر المعتمدة السنة دي |
| Salary Paid in Advance This Year | الرواتب المصروفة مقدماً |
| Contracts Ending in 60 Days | عقود قربت تخلص ولسه ماتجددتش |
| Available Ticket Entitlements | تذاكر متاحة ولسه ماتطلبتش |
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
| 18 | طلب التذكرة من الموبايل محتاج الموظف يختار الاستحقاق والوجهة بنفسه | الموبايل مش بيشغّل سكربتات Desk | السيرفر بيختار أقدم استحقاق متاح ووجهته، والموظف بيكتب تاريخ السفر بس |
| 19 | زرار Request Ticket في الإجازة كان بيفتح الطلب من غير الإجازة | الحقل كان No Copy، وFrappe بيتجاهل الحقول دي في القيم اللي بتتبعت للشاشة الجديدة | اتشال No Copy، والتكرار ممنوع من السيرفر (تذكرة واحدة لكل إجازة). اتلقت في تجربة المتصفح |
| 20 | إلغاء الإجازة لتعديل تواريخها هيترفض لو عليها تذكرة معتمدة | Frappe بيرفض إلغاء مستند مربوط بمستند Submitted | الإلغاء مسموح للتذكرة بس، والتذكرة بتنتقل للإجازة المعدّلة (اتعمل في التصميم واتغطّى باختبار) |
| 21 | لوحة KSA Leave & Tickets ماكانتش بتظهر بعد migrate | ملف الـ Dashboard كان في فولدر `dashboard/`، وFrappe بيدوّر في `<module>_dashboard/` | الملف اتنقل للفولدر الصح |
| 22 | دور Accounts Manager كان مكتوب على 4 تقارير وبيطلعله "You don't have permission" | Frappe بيطلب صلاحية Report على الشاشة اللي التقرير مبني عليها، وHRMS مش بيدّي الدور ده صلاحية على Leave Allocation ولا Salary Slip | الدور اتشال من التقارير، والدليل بيشرح إزاي تدّي المحاسب صلاحية لو محتاجها |
| 23 | زرار Generate Entitlements Now كان بيطلع خطأ JavaScript | الزرار كان بيرجّع نتيجة `frappe.call` (jQuery Deferred)، وFrappe بيستدعي عليها `.finally` | الزرار مابقاش بيرجّع حاجة (اتلقت في تجربة المتصفح) |
| 24 | رسم الطلبات والاستحقاقات حسب الحالة بيكتب الحالات بالإنجليزي | رسومات Group By في Frappe بتعرض القيمة زي ما هي من غير ترجمة | مصدر رسم صغير (KSA Status Breakdown) بيرجّع الحالات مترجمة ومن غير الملغي (اتلقت في تجربة المتصفح) |
| 25 | كلمة Liability في تقرير الالتزام اتترجمت "الخصوم" | ترجمة ERPNext المحاسبية للكلمة دي | اتغيرت لـ "Liability Amount" = قيمة الالتزام |
| 26 | شاشة التسوية مش راضية تتحفظ ("حقول مفقودة") | مكوّن الراتب وتاريخ الصرف كانوا إجباريين، وFrappe بيفحص الإجباري في المتصفح قبل ما السيرفر يملاهم من الإعدادات | مابقوش إجباريين في الشاشة. السيرفر بيملاهم، والشاشة بتعرضهم من الإعدادات أول ما تفتح، والـ Submit بيترفض من غير مكوّن راتب (اتلقت في تجربة المتصفح) |
| 27 | إعداد مصدر الأجر (Settlement Wage Basis وقتها) كان بيتجاهل | Frappe بيدّي أي حقل Select أول اختيار فيه في المستند الجديد (في السيرفر والمتصفح) | أول اختيار بقى فاضي، فالقيمة بتيجي من الإعدادات (اتلقت في اختبار) |
| 28 | الحقول الجديدة في الإعدادات فاضية على المواقع القديمة | Frappe مش بيحط القيم الافتراضية في مستند Single متحفظ قبل كده. وحقل المادة 116 الفاضي كان هيتحفظ صفر، يعني ولا يوم مسموح | Patch بيملا القيم الافتراضية مرة واحدة وقت migrate (20 يوم، 0 شهور) |
| 29 | المعتمد ماقدرش يعتمد إجازة HR سمحت بيها كاستثناء من أقل مدة خدمة | التواريخ جاية من الشاشة كنص، والنسخة المتحفظة فيها تاريخ، فالمقارنة كانت دايماً بتقول "اتغير" | المقارنة بقت بالتاريخ (اتلقت في اختبار) |
| 30 | سطر الإجمالي في كل التقارير مكتوب "الاجمالي غير شامل الضريبة" | ترجمة Frappe العربية لكلمة Total | ترجمتنا بقت "الإجمالي"، وده بيصلّحها في باقي الشاشات كمان لمستخدم العربي (اتلقت في تجربة المتصفح) |
| 31 | شرح التسوية كان بيقول "الرصيد في 15-01-2027" والرصيد فعلاً متاخد يوم 31-12-2026 | لما مفيش Allocation بيغطي يوم الخروج، بناخد آخر يوم في آخر Allocation، بس السطر كان بيكتب يوم الخروج | السطر بيكتب التاريخ اللي اتاخد بيه الرصيد فعلاً (اتلقت في تجربة المتصفح) |
| 32 | "Amount" اتترجمت "كمية"، و"Payroll Date" اتترجمت "جدول الرواتب" | ترجمات Frappe/HRMS العامة | الأسماء بقت "Settlement Amount" (مبلغ التسوية) و"Payout Payroll Date" (تاريخ الصرف في الرواتب) و"Wage and Amount" (الأجر والمبلغ) |
| 33 | الشاشات مش ظاهرة جوه الموارد البشرية | الـ Workspace كان صفحة لوحدها في 15 من غير صفحة أم، و 16 مابقاش بيعرض الـ Workspace غير لو التطبيق مضاف لقائمة Frappe HR | في 15 بقى تحت HR، وفي 16 بقى أيقونة KSA HR جوه Frappe HR |
| 34 | رسم الطلبات حسب الحالة بيطلع خطأ على 16 | Frappe 16 بيرفض `count(name) as n` في الاستعلام | العدّ بقى في الكود (اتلقت في اختبارات 16) |
| 35 | كارت التزام الإجازات بيطلع خطأ على موقع جديد | التقرير بيرفض يشتغل قبل ما نوع الإجازة يتحدد | الكارت بيعرض صفر لحد ما الإعدادات تكمل |
| 36 | بعد شيل eosb_provision من الموقع، كود التطبيق القديم كان ممكن يفضل شغال | Frappe بيلاقي كود المستند من اسم الـ Module، والاسم كان واحد في التطبيقين | الـ Module بقى اسمه KSA End of Service، والمستندات بتتنقل له مع كل migrate |
| 37 | شاشتين إعدادات، ونفس الإعداد مرتين (أيام الشهر، والأيام بدون راتب)، وقايمة طويلة | شاشات eosb_provision اتنقلت زي ما هي | شاشة واحدة KSA HR Settings، والقيم القديمة بتتنقل لوحدها بنفس المبالغ. والقايمة بقى فيها الشغل اليومي ظاهر والباقي مطوي |
| 38 | مكافأة القاعدة السعودية في شاشة Gratuity أعلى من المخصص (7 سنين = 7.1) | HRMS مايعرفش طريقة KSA Labor Law، فكان بيقسم أيام التقويم على 360 | الشاشة بقت بتحسب السنين بنفس دالة المخصص، والمبلغين نفس الرقم |
| 39 | موظف ناقصه يوم عن السنتين كان هياخد تلت المكافأة | حساب الشهر بـ 30 يوم بيخلّي سنة و 11 شهر و 30 يوم = سنتين | حدود المادة 85 بالتقويم الفعلي (اتلقت في اختبار) |
| 40 | في الإصدار 16 بالعربي، أي صفحة فيها رسمة أعمدة بتتمط يمين وشمال عشر شاشات | Frappe بيقيس عناوين الرسمة في مربع مخفي ناحية الشمال، والناحية دي بتتسكرول في العربي. لوحة الموارد البشرية الأصلية فيها نفس المشكلة | سطر تنسيق في التطبيق بينقل المربع للناحية التانية (اتلقت في تجربة المتصفح) |
| 41 | رسمة استحقاقات التذاكر في 15 بتعرض كود HTML تحت الأسماء | Frappe بيكتب القيمة المنسقة في مفتاح الرسم الدائري زي ما هي | الرسم الدائري بقى ياخد الرقم من غير تنسيق (اتلقت في تجربة المتصفح) |
| 42 | موظف مشي في نص شهر بعد ما رصيد الشهر ده كان نزل، والتسوية ضيّعت أيام الشهر الأخير | رصيد الشهر بيبان من آخر يوم فيه، فيوم الخروج مش بيشوفه، والتسوية كانت بتعتبره محسوب | التسوية بتحسب اللي ظاهر فعلاً في الرصيد يوم الخروج بس (اتلقت في اختبار) |
| 43 | عقد موظف قديم مالوش راتب على النظام، والتطبيق في نص الشهر: قسيمة الشهر بتترفض | HRMS بيصرف الشهر على الراتب اللي شغال أول يوم فيه، والعقد كان بيبدأ الراتب من يوم التطبيق | أول راتب للموظف بيبدأ من أول الشهر (أو يوم التعيين)، والجدول بيقول كده قبل الاعتماد (اتلقت بقسايم راتب فعلية) |
| 44 | الدليل كان بيقول إن زيادة نص الشهر بتتصرف على الشهر كله، والصح إن الشهر بالراتب القديم. وتغيير هيكل الراتب في نص الشهر بيوقف القسيمة | نفس السبب | الشرح والتنبيه اتصلحوا، وتغيير الهيكل في نص الشهر بيترفض في العقد. والإلغاء مابقاش بيترفض بسبب قسيمة اتصرفت بالراتب القديم |
| 45 | تعديل بداية عقد محفوظ (Draft) كان بيغيّر «التطبيق من تاريخ» لوحده | الشاشة بتنسى اختيارك بعد إعادة الفتح | التاريخ بيفضل زي ما هو طول ما هو جوه العقد |

### اللي اتأكدنا منه واللي لأ

**اتأكد:**
- 382 اختبار آلي ناجحين على Frappe / ERPNext / HRMS **15** و **16** (آخر إصدار: Frappe 16.68.0 و HRMS 16.61.0).
- **الإجازات والإعدادات:** في المتصفح بالعربي على 15 و 16: الشاشة بالإعدادات الأساسية وبكل الإعدادات، وإضافة فئة 30 يوم والتعليم على موظفينها وحفظها، والأربع مواعيد لنزول الرصيد، وعلى مقاس الموبايل، وبحساب المحاسب (للقراءة بس). والتبديل بين المواعيد من غير ما يوم يتحسب مرتين متأكد منه باختبارات آلية.
- **لوحة الموظفين والتأمينات والإقامات والتذاكر للعائلة:** في المتصفح بالعربي على 15 و 16، وعلى مقاس الموبايل والوضع الداكن: كل أقسام اللوحة، وزرار التجديد، وشاشة قيد نصيب الشركة، والتقارير الثلاثة برسوماتها، وتغيير «من سيسافر؟» بيغيّر المسافرين.
- **دليل الإعدادات:** كل التابات والبحث والروابط باللغتين، وأسماء الحقول في الشرح مطابقة لأسمائها على الشاشة (باختبار آلي).
- **صفحتي:** في المتصفح بالعربي على 15 و 16: الدخول عليها بعد تسجيل الدخول، والطلب الجديد باسم الموظف، والتحديث بعد الرجوع، والفلترة بالحالة والنوع، وإظهار الراتب، وفتحها من الـ HR لموظف تاني، والإعدادات، وعلى شاشة موبايل بالوضع الداكن. ورفض إن موظف يفتح صفحة غيره متأكد منه باختبار آلي.
- **عقد الموظف:** في المتصفح بالعربي على 15 و 16: عقد جديد بالراتب والإجازات والتذاكر للعائلة والوردية والعطل، والاعتماد، والتجديد، وتعديل الشروط، والإلغاء، وHR User بيجهّز ومش بيقدر يعتمد، والتقرير، والإعدادات. ونص المواد 51 و 53 و 54 و 55 و 56 و 75 من [موقع الوزارة](https://www.hrsd.gov.sa/node/5576001).
- **دمج eosb_provision:** جربنا مواقع عليها التطبيق القديم ومخصص متقيّد (15 بالترتيبين، و 16). حدّثنا hrsa وبعدها شلنا القديم: المخصص وقيده والإعدادات وقاعدة المكافأة فضلوا، والشهر اللي بعده قيّد الفرق بس.
- **دمج ess_hub:** جربنا مواقع 15 و 16 عليها التطبيق القديم متظبط بأسماء وألوان وترتيب شاشات وشكل طلبات، وبترتيبين التثبيت. بعد التحديث وبعد شيل القديم: كل قيمة وكل شاشة زي ما كانت. وموبايل كان فاتح التطبيق القديم وقت التحديث كمّل شغل، وأول ما اتفتح تاني خد النسخة الجديدة.
- **دمج شاشتين الإعدادات:** حدّثنا مواقع 15 و 16 من النسخة اللي قبلها وعليها إعدادات مخصص محفوظة. المبالغ قبل وبعد التحديث نفس الأرقام، ومفيش قيمة ضاعت.
- **المكافأة حسب سبب ترك العمل:** في المتصفح بالعربي على 15 و 16: تشغيل الإعداد وملء الجدولين، واختيار السبب، والحفظ، والاستثناء، وقفل الإعداد تاني. ونص المواد 80 و 81 و 84 و 85 و 87 من [موقع وزارة الموارد البشرية](https://www.hrsd.gov.sa/node/5576001).
- في المتصفح بالعربي على 15 و 16: KSA HR جوه الموارد البشرية، وتابات الإعدادات، وجدول المقارنة بالنظام وزراره، وزرار إنشاء القاعدة السعودية، وصفحة الدليل.
- تجربة بالمتصفح لكل الشاشات والتقارير الثمانية من غير أي خطأ JavaScript.
- التشغيل الحقيقي: Run Now من خلال الـ worker، و Explain، وطلب تذكرة لحد الاعتماد، وصرف مقدم لحد Submit كشف الراتب.
- تطبيق الموبايل بموظف عادي: الرصيد، وسجل الاستحقاق، والاستحقاقات، وتقديم طلب تذكرة وإرساله للاعتماد.
- شاشات Desk بالعربي من اليمين للشمال لمستخدم لغته عربي (ملف `locale/ar.po`).
- إثبات الإجازة في المتصفح من أول لآخر خطوة:
  - HR ماقدرتش تعتمد تذكرة قديمة من غير إجازة، والرسالة ظهرت بالعربي.
  - الموظفة قدّمت الإجازة من الموبايل، وبعدها قدّمت طلب التذكرة بتاريخ السفر بس، والسيرفر ربطه بالإجازة.
  - الاعتماد اترفض لحد ما الإجازة اتعتمدت، وبعدها اتعتمد.
  - زرار Request Ticket في شاشة الإجازة اشتغل.
- في المتصفح بالعربي: الـ Workspace بالكروت والرسومات، ولوحة KSA Leave & Tickets، والتقارير التسعة بالملخص والرسم، وكارت "طلبات تحتاج متابعة" بيفتح سجل التذاكر على الطلب المطلوب، وصفحة الدليل بالعربي والإنجليزي والانتقال للقسم من زرار الإعدادات والسياسة.
- الإعدادات الثلاثة الجديدة في المتصفح بالعربي:
  - الأقسام الجديدة في الإعدادات، وحقل الـ 20 يوم بيظهر مع Article 116.
  - زرار تسوية الإجازة في ملف الموظف فتح التسوية والقيم الافتراضية جاهزة. الحساب ظهر بالتفصيل، وتنبيه كشف الراتب ظهر لما اخترنا شهر كشفه متعمله Submit.
  - الـ Submit عمل Additional Salary. بعدها إجازة سنوية جديدة للموظف اترفضت، وتقرير الالتزام شاله. والإلغاء والـ Amend اشتغلوا.
  - HR Manager طلعله تنبيه أقل مدة خدمة واتحفظت الإجازة، والموظفة طلعلها الخطأ بالعربي.
- **ملاحظة:** في Console المتصفح ممكن يظهر خطأ `removeChild` من مكتبة الرسومات بتاعة Frappe (frappe-charts) لما الرسم يتغير مقاسه وهو بيترسم أول مرة. ده بيحصل مع أي رسم وبالإنجليزي كمان، والرسم بيظهر سليم. مش من التطبيق.

**لسه ماتأكدش:**
- **التأمينات:** النسب والحدود مقروءة من موقع التأمينات، بس ماقارنّاش الناتج بفاتورة تأمينات حقيقية. قارن أول شهر بفاتورتك. ونسب الخليجيين حسب بلدهم وبتكتبها انت. وإيميل تنبيه الإقامات ماتجربش بحساب بريد حقيقي.
- **المادة 37 (غير السعوديين):** التنبيهات بتشير ليها بس، ونصها ماقدرناش نوصله. وإيميل تنبيه العقد ماتجربش بحساب بريد حقيقي.
- **النقاط القانونية السعودية:** المادة 109، وهل الإجازة بدون راتب بتأخر الخمس سنين، وأنهي بدلات تدخل في أجر الإجازة وفي التسوية. وكمان تطبيقنا للمادة 116: العدّ لكل إجازة، والطلبات اللي ورا بعض من غير يوم فاصل إجازة واحدة، وعلى Leave Without Pay بس. لازم مراجعة من مستشار أو من سياسة شركتك.
- **المخصص بعد الاستقالة:** المخصص بيحسب المكافأة كاملة. لو الموظف خد أقل (حسب سبب ترك العمل)، الفرق بيفضل في حساب المخصص لحد ما المحاسب يقفله بقيد يومية.
- **الكروت والرسومات على Frappe 16:** اتحسبت صح في الاختبارات، بس ماشفناهاش مرسومة لأن أداة بناء رسومات Frappe 16 ماكانتش متاحة في بيئة التجربة (نفس الشيء لكروت HRMS نفسها).
- **الإصدارات الأولى من 16 (قبل 16.50):** ملفات القائمة الخاصة بيها موجودة، بس ماتجربتش.
- **قيود المحاسبة:** Bank Entry وقيود GL بتاعة المسير.
- **الأداء مع عدد كبير من الموظفين.**

---

## English

### What it does

| Part | What it does |
|---|---|
| The employment contract on one screen | **KSA Employment Contract**: contract dates, salary, leave category, tickets for the employee and family, shift and holiday list. Submitting creates all of them at once on the usual HRMS screens, after a table that shows what will change. Renewing and changing terms take one button, HR is alerted before a contract ends, and cancelling puts everything back. |
| People board | **People Board**: a live, animated page for HR. Who is on leave and who is present in each department, documents about to expire, social insurance and tickets. Click any number or department to see its people; it refreshes by itself. |
| Social insurance (GOSI) | The employee and employer shares each month by group (Saudi, Saudi on the new system, GCC, non-Saudi). The rates are a dated table you edit in the settings. The deduction uses your own salary component or is added for you, and one button drafts the employer's entry. |
| Residency and documents | Iqama, work permit, medical insurance and passport, for the employee and the family. An alert before each one ends, and a **Renew** button that keeps the new date, the cost and the attachment. |
| A page for each employee | **My Page**: employees land on their leave balance, tickets, contract, salary and shift, a button for each request in groups, and all their requests with who has each one now. HR can open anybody's page. |
| Annual leave accrual | Adds 21/12 (1.75) days a month, or 30/12 (2.5) after 5 years of service. Unpaid leave stops accrual for its share of the month. Days land on standard HRMS **Leave Allocations**, so balances, Leave Applications and HRMS reports keep working as they are. |
| Travel tickets | Ticket policy (every 1 or 2 years) with a fare per destination and traveller type. Entitlements are generated on schedule; a ticket (or its cash) is given with an actual, approved annual leave. The employee requests, says whether they travel alone or with the family, and HR approves. You can let the family travel at another time. |
| Salary in advance | From an approved leave, HR clicks one button and gets a single-employee **Payroll Entry** for that month; the company's regular payroll skips the employee for that month. For a month the employee returns in, **Leave Days Only** adds the leave days' pay to the previous month's salary and takes it back from that month's. |
| End-of-service leave settlement (Article 111) | A **Leave Settlement** button on the employee once a relieving date is set. It pays the balance up to that date (plus accrual not posted yet) × daily wage (monthly ÷ 30) as an **Additional Salary** with the last salary. |
| Final return ticket (Article 40) | A **Return Ticket Decision** button on the employee once a relieving date is set. It says who pays the ticket home (the company, the employee, or no ticket) and why, and prices it from the ticket policy. Non-Saudi employees only. |
| Minimum service before annual leave | A setting in months (default 0 = no limit). An earlier annual leave is refused; HR Managers get a warning, for exceptions. |
| Article 116 method | A fourth unpaid-leave method: the first 20 days of each unpaid leave still accrue; only the days beyond them stop the accrual. |
| 21 days for some, 30 for others | On the settings screen, **Add a Leave Category**: enter the days and tick the employees in a list with a search, a department filter and the days each one has now. A category can also go up, for example 25 then 35 after 3 years. A promotion is added with its date and the months before it stay as they are. Employees without a category get the law's days. |
| When the days are added | Your choice: end of the month, start of the month, the joining day of each month, or every day. The total over the year is the same, and you can change the choice at any time without counting a day twice or losing one. |
| End-of-service award and provision (Article 84) | **EOSB Provision** calculates each month what every employee has earned (end of service and unused leave) and books only the difference. This is the former **eosb_provision** app, with the same documents and data; its settings are a tab of the one settings screen. **Create Saudi Gratuity Rule** sets up the Saudi rule in one step. |
| Award by the reason for leaving (Articles 80, 85 and 87) | A setting that is off until you switch it on. The reasons and shares are two tables you edit, HR chooses the reason on the Gratuity, and an HR Manager can make an exception with a written reason. |
| Employee mobile app | At **`https://your-site/ess`**, in Arabic and English, installed from the browser: check-in, leave, tickets, payslips, custody, approvals and any DocType you choose. This is the former **ess_hub** app; its settings are a tab in the one settings screen. |
| One settings screen | **KSA HR Settings** has everything in tabs: annual leave, unpaid leave, salary, tickets, insurance and residency, end of service, the mobile app and the Labor Law check. Days, years, Article 116, days in a month, payday, where the wage comes from, and whether the salary in advance is made by a button or on approval. The defaults are the Saudi Labor Law; a table in the settings compares your values with it, and a button puts them back. |
| 15 reports | Presence by department, social insurance, residency and documents, employment contracts, accrual statement, balance reconciliation, unpaid-leave impact, leave liability (SAR), service milestones, ticket register, ticket entitlements, ticket cost forecast, salary advance register, EOSB provision balance, salary assignment check. Each has summary numbers on top and a chart. |
| Dashboard | 11 number cards and 7 charts on the workspace and on the **KSA Leave & Tickets** dashboard. |
| Settings guide | An in-app **Settings Guide** page in Arabic and English, in 11 tabs by topic, each starting with a short summary, with a search. It has a button on the settings form and on each ticket policy. |

### Install

```bash
bench get-app https://github.com/Mhossam-a/hrsa
bench --site <site> install-app ksa_leave_tickets
bench --site <site> migrate
```

- The repository is **hrsa**; the Frappe app inside it is **ksa_leave_tickets**. bench reads the app name from `pyproject.toml`, so install-app uses `ksa_leave_tickets`.
- Works with ERPNext and HRMS versions 15 and 16.
- **Where are the screens?** Inside HR, as **KSA HR**. On version 16, open **Frappe HR**: it is the last icon on the side rail. On version 15, open the arrow next to **HR** in the sidebar.

**If you have the old `ess_hub` or `eosb_provision` app:** both are now inside this app. Take a backup, update hrsa and migrate **first**, then remove the old apps:

```bash
bench --site <site> uninstall-app ess_hub
bench --site <site> uninstall-app eosb_provision
```

- Data and settings move by themselves: the mobile screens, colors and request layouts, and the provisions with their journal entries.
- Employees do nothing: same `/ess` link and same icon on the phone.
- **If you remove an old app before updating hrsa, Frappe deletes its tables.** Details in the guide: [ess_hub](ksa_leave_tickets/guide/en/pages.md#old-ess-app) and [eosb_provision](ksa_leave_tickets/guide/en/leaving.md#old-eosb-app).

### Employment contract: everything on one screen

- The **Contract** button on the Employee, or **KSA HR** then **Contracts**. The fields are filled with what the employee has now; change only what is different.
- The table at the bottom shows every change before you submit. An **HR User** prepares it and an **HR Manager** submits it.
- Housing, transport and any amounts you added to the Salary Structure Assignment appear in the contract and are typed there ([explained here](ksa_leave_tickets/guide/en/contract.md#salary-amounts)).
- Existing employees: record only the current contract, one by one or with an import file ([steps](ksa_leave_tickets/guide/en/contract.md#current-employees)).
- If anything fails, nothing is created. Cancelling puts everything back, and is refused once a salary slip or attendance depends on the contract.
- [Full explanation](ksa_leave_tickets/guide/en/contract.md#contract)

### My Page: a page for each employee

- Employees without other work in the system land on it. Switch this off in the **My Page** tab of the settings.
- The types of request and their groups are the Screens table of the **Mobile App** tab, so one list serves both.
- Employees see only their own data. HR has an **Employee Page** button on every Employee.
- [Full explanation](ksa_leave_tickets/guide/en/pages.md#my-page)

### People board

- **KSA HR** then **People Board**. Four numbers on top: on leave, documents to renew, insurance and tickets ready. Each one opens its details.
- The date on top shows any past or coming day, and the chart of the next 30 days shows a crowded day before you approve a leave.
- Everybody sees only the employees their permissions allow.
- [Full explanation](ksa_leave_tickets/guide/en/board.md#people-board)

### Insurance and residency

1. In **KSA HR Settings**, tab **Insurance and Residency**: **Find Them for Me** finds the basic and housing components.
2. On each Employee, tab **Saudi HR**: the group, and the dates of the iqama, work permit and medical insurance. The group is set by itself from the ID number.
3. Each month: the **KSA Social Insurance** report, and from it the entry for the employer share.

The rates are those on the GOSI website when this was written. Check them there before your first month. [Insurance](ksa_leave_tickets/guide/en/insurance.md#insurance) and [residency](ksa_leave_tickets/guide/en/residency.md#residency)

### Mobile app

Employees open `https://your-site/ess` on the phone, then **Profile** and **Install the app**. It needs HTTPS and a user linked to the Employee record (User ID). [Mobile settings](ksa_leave_tickets/guide/en/pages.md#mobile)

The built app is in the repository, so installing does not need Node. To change it, see [frontend/README.md](frontend/README.md).

### Setup

> Every setting, with examples, is explained in the [settings guide](ksa_leave_tickets/guide/en/start.md), also inside the app as **Settings Guide**.

1. **Leave Type** (standard HRMS): a normal type, with **Is Carry Forward** if balances roll over. Do **not** tick Is Earned Leave; the app refuses it because HRMS would add days too. The unpaid type must have **Is LWP**.
2. **KSA HR Settings**:
   - Pick the leave type and company. Set **Accrue From Month**; balances before it come from opening allocations.
   - Keep 21 / 30 days and the first 5 years. For a group with other days, **Add a Leave Category** and tick its employees.
   - **Add the Days:** at the end or the start of the month, on the joining day, or every day.
   - Unpaid days follow **Article 116** and the last 3 months are rechecked every night. These and the other seldom-changed fields are behind **Show All Settings**.
   - Minimum Service Before Annual Leave (months, 0 = no limit).
   - **Salary:** where the monthly wage comes from. **Gratuity Rule Components** pays leave on the same wage as the end of service.
   - **End of Service:** click **Create Saudi Gratuity Rule**, add a row per company in Company Accounts, choose how the provision is created, and the Earning component for the leave payout.
   - Start in **Preview**, review the log, then switch to **Live**. The pre-flight table lists anything that could double-count.
3. **Employee**: Exclude from KSA Leave Accrual, KSA Service Start Date (when service started before the joining date), Ticket Policy, Ticket Destination and Dependents.
4. **Tickets**: set up Destinations, then a Ticket Policy with cycle, validity, class, coverage, age limit, fares and an optional cash component. Entitlements follow the joining date.
   - **Proof of Leave** on the policy has three settings:
     - **Requires an Annual Leave** (on by default).
     - **Minimum Leave (Days)** (0 means any length).
     - **Travel Margin (Days)** (default 2): how many days before the leave the departure may be, and after it the return.
5. **Salary in advance**: on a submitted, approved Leave Application, click **Pay Salary in Advance**, pick the month, then in the Payroll Entry click **Create Salary Slips** and **Submit Salary Slip**.
6. **End of service**: set the employee's **Relieving Date** and click **Leave Settlement**. Save to see the days (HRMS balance on the relieving date + accrual not posted yet) and the amount (days × monthly ÷ 30), then submit to create the **Additional Salary**. After that a new annual leave for the employee is refused and the liability report leaves them out.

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

- **Number cards:** employees on leave today, documents to renew, leave accrued this year, leave liability (HR Manager only, refreshed hourly), ticket cost this year, salary paid in advance, contracts ending in 60 days, tickets available, entitlements expiring in 60 days, requests pending approval, and requests needing attention.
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

The same list as the Arabic table above:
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
18. Ticket requests from the mobile app needing the entitlement and destination picked by hand (the server now picks them).
19. **Request Ticket** on the leave opened the request without the leave: the field was No Copy, which Frappe drops from prefilled values. No Copy was removed; duplicates are stopped by the one-ticket-per-leave check.
20. Cancelling a leave to amend its dates would be refused while an approved ticket links to it. The cancel is allowed for the ticket link only, and the ticket moves to the amended leave.
21. The dashboard wasn't imported on migrate: its file was in `dashboard/`, but Frappe reads `<module>_dashboard/`. Moved.
22. Four reports listed Accounts Manager, but that role got "You don't have permission": Frappe needs report permission on the report's DocType, and HRMS gives the role none on Leave Allocation or Salary Slip. The role was removed, and the guide explains how to give an accountant access.
23. **Generate Entitlements Now** threw a JavaScript error: the button returned the `frappe.call` jQuery Deferred, and Frappe calls `.finally` on it. The handler no longer returns it. Found in the browser.
24. The status charts showed English statuses on an Arabic desk: Frappe's Group By charts don't translate values. A small chart source (KSA Status Breakdown) returns translated statuses. Found in the browser.
25. "Liability" was translated with ERPNext's accounting word "الخصوم" (liabilities). The label is now "Liability Amount".
26. The settlement form wouldn't save ("Missing fields"): Salary Component and the payroll date were required, and Frappe checks required fields in the browser before the server can fill them from the settings. They are no longer required in the form; the server fills them, the form shows the defaults on load, and submit is refused without a component. Found in the browser.
27. The wage basis setting (then Settlement Wage Basis) was ignored: Frappe gives a new Select field its first option, on the server and in the browser. The first option is now empty, so the setting applies. Found by a test.
28. The new settings were empty on existing sites: Frappe doesn't apply defaults to a Single document that was already saved, and an empty Article 116 field would save as 0 (no free days). A patch fills the defaults once on migrate.
29. An approver couldn't approve a leave that HR had accepted as a minimum-service exception: the form sends dates as text and the saved copy has date objects, so they always looked changed. They are compared as dates now. Found by a test.
30. Every report's total row said "الاجمالي غير شامل الضريبة" (total excluding tax), Frappe's Arabic for "Total". This app translates it "الإجمالي", which also fixes it on other screens for Arabic users. Found in the browser.
31. The settlement said "balance on 15-01-2027" while the balance came from 31-12-2026 (no allocation covered the relieving date yet). It now shows the date actually used. Found in the browser.
32. "Amount" was translated "كمية" (quantity) and "Payroll Date" "جدول الرواتب" (payroll table) by the core files. The labels are now Settlement Amount, Payout Payroll Date and Wage and Amount.
33. The screens didn't show inside HR: on 15 the workspace had no parent page, and 16 lists only what an app adds to Frappe HR's menu. It is now under HR on 15 and a KSA HR entry inside Frappe HR on 16.
34. The tickets-by-status chart failed on 16, which refuses `count(name) as n` in a query. The counting moved to the code (found by the tests on 16).
35. The Leave Liability card showed an error on a new site before a leave type was chosen. It shows zero until the settings are filled in.
36. After removing eosb_provision, its code could still run: Frappe finds a document's code by its module name, and both apps used the same name. The module is now KSA End of Service, and the documents move to it on every migrate.
37. There were two settings screens with the same setting twice (days in a month, unpaid days) and a long menu, because the eosb_provision screens had moved in as they were. KSA HR Settings is now the only one; the saved values move by themselves with the same amounts. The menu shows the daily work and folds the rest.
38. With the Saudi rule, the Gratuity form gave more than the provision (7 years came out as 7.1), because HRMS doesn't know the KSA Labor Law method and divided calendar days by 360. The form now counts the years with the provision's own function, and the two amounts are the same.
39. An employee one day short of 2 years would have received a third of the award, because on 30-day months 1 year, 11 months and 30 days make 2 years. The Article 85 limits now follow the calendar. Found by a test.
40. On an Arabic desk of version 16, every page with a bar chart became ten screens wide: Frappe measures the labels in a hidden box on the left, the side that scrolls in Arabic. The standard Human Resource dashboard has the same problem. One style rule in this app moves the box to the other side. Found in the browser.
41. The ticket entitlements chart on 15 showed HTML code under the labels, because Frappe writes the formatted value into the legend of a donut as it is. Donuts now get the plain number. Found in the browser.
42. When an employee left in the middle of a month that was already in the balance, the settlement lost the days of that month: they show in the balance only from the last day of the month, but the settlement took them as counted. It now takes only what the balance shows on the relieving date. Found by a test.
43. The contract of an employee with no salary in the system yet, applied inside a month, left that month without a salary slip: HRMS pays a month on the salary that runs on its first day, and the contract started the salary on Apply From. The first salary now starts on the first of the month (or the date of joining), and the table says so before the submission. Found with real salary slips.
44. The guide said that a raise inside a month is paid for the whole month, while HRMS pays that month with the old salary; and another salary structure inside a month stops the slip. The text and the note are corrected, the contract refuses the second case, and a slip paid on the old salary no longer blocks a cancellation.
45. Changing the start of a saved draft also changed its Apply From. The date now stays while it is inside the contract.

### Verified / not verified

**Verified:**
- 382 automated tests pass on Frappe / ERPNext / HRMS **15** and **16** (latest: Frappe 16.68.0, HRMS 16.61.0).
- **Leave and settings:** in the browser in Arabic on 15 and 16: the screen with the basic settings and with all of them, adding a 30-day category with its employees, the four choices for when the days are added, on a phone width, and as an accountant (read only). Changing from one choice to another without counting a day twice is covered by automated tests.
- **People board, insurance, residency and family tickets:** in the browser in Arabic on 15 and 16, at phone size and in dark mode: every topic of the board, the Renew button, the dialog for the employer's entry, the three reports with their charts, and Who Is Travelling changing the travellers.
- **Settings guide:** every tab, the search and the links in both languages. A test checks that the field names in the guide are the ones on the screen.
- **My Page:** in the browser in Arabic on 15 and 16: landing on it after sign-in, a new request with the employee filled in, fresh data after coming back, filters by state and type, showing the salary, HR opening another employee, the settings, and a phone-size dark screen. That an employee can't open somebody else's page is checked by an automated test.
- **Employment contract:** in the browser in Arabic on 15 and 16: a new contract with salary, leave, family tickets, shift and holidays, submitting, renewing, changing terms and cancelling, an HR User who prepares but can't submit, the report and the settings. Articles 51, 53, 54, 55, 56 and 75 were read on the [ministry's site](https://www.hrsd.gov.sa/node/5576001).
- **Taking over from eosb_provision:** tried on sites with the old app and a booked provision (15 with both install orders, and 16). After updating hrsa and removing the old app, the provision, its journal entry, the settings and the Gratuity Rule were still there, and the next month booked only the difference.
- **Taking over from ess_hub:** tried on sites on 15 and 16 with the old app set up with its own names, colors, screen order and request layouts, in both install orders. After updating and after removing the old app, every value and every screen was the same. A phone that had the old app open during the update kept working, and got the new version the next time it was opened.
- **Merging the two settings screens:** sites on 15 and 16 were updated from the previous version with saved provision settings. The amounts before and after were the same and no value was lost.
- **Award by the reason for leaving:** in the browser in Arabic on 15 and 16: switching it on, filling the tables, choosing a reason, saving, the exception, and switching it off again. Articles 80, 81, 84, 85 and 87 were read on the [ministry's site](https://www.hrsd.gov.sa/node/5576001).
- In the browser in Arabic on 15 and 16: KSA HR inside HR, the settings tabs, the Labor Law comparison and its button, creating the Saudi Gratuity Rule, and the guide page.
- A browser pass over every screen and all 8 reports found no JavaScript errors.
- These were run end to end in the browser: Run Now through the background worker, Explain, the ticket request through approval, and the salary advance through salary slip submission.
- The mobile app as a regular employee: balance, accrual log, entitlements, and a ticket request created and sent for approval.
- Desk screens in Arabic (right to left) for a user whose language is Arabic (`locale/ar.po`).
- The leave rule end to end in the browser:
  - Approving an old request without a leave was refused, with the message in Arabic.
  - The employee applied for leave on the phone, then requested a ticket with only a departure date, and the server linked the leave.
  - Approval was refused until the leave was approved, then went through.
  - **Request Ticket** on the leave form worked.
- In the browser in Arabic: the workspace cards and charts, the KSA Leave & Tickets dashboard, all nine reports with summary and chart, the "needing attention" card opening the register on the right request, and the guide page in both languages, opened at the right section from the settings and policy buttons.
- The three new options in the browser in Arabic:
  - The new settings sections, with the 20-day field shown for Article 116.
  - The employee's **Leave Settlement** button opened the settlement with its defaults; the calculation was explained, and the salary-slip warning appeared for a month whose slip was submitted.
  - Submitting created the Additional Salary. After that, a new annual leave was refused and the liability report left the employee out. Cancel and amend worked.
  - An HR Manager got the minimum-service warning and the leave was saved; the employee got the error in Arabic.
- **Note:** the browser console can show a `removeChild` error from Frappe's chart library (frappe-charts) when a chart is resized during its first draw. It happens with any chart and in English too, and the chart still draws correctly. It doesn't come from this app.

**Not verified:**
- Social insurance: the rates and limits were read on the GOSI website, but the result was not compared with a real GOSI invoice. Compare your first month with yours. GCC citizens follow their own country's rates, which you enter. The residency alert email was not tried with a real email account.
- Article 37 (non-Saudi employees): the reminders only refer to it, and we could not get its text. The contract alert email was not tried with a real email account.
- The final return ticket (Article 40) for GCC citizens: the rule is not decided, so the app keeps these decisions on hold.
- Saudi legal interpretation: Article 109 details, whether unpaid leave delays the 5-year mark, which allowances count for leave pay and the settlement, and our reading of Article 116 (counted per leave, back-to-back applications are one leave, Leave Without Pay only).
- The provision after a resignation: it counts the full award. When the employee gets less (by the reason for leaving), the difference stays in the provision account until your accountant closes it with a journal entry.
- Number cards and charts as drawn on Frappe 16: the tests compute them, but Frappe 16's chart build tool was not available in the test environment, so they were not seen drawn (the same for HRMS's own cards).
- The first releases of 16 (before 16.50): their menu files are included but were not tried.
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
