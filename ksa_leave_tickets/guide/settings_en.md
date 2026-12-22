# Settings Guide — KSA HR

This guide explains every setting in the app: what it means, the suggested value and when to change it. The same guide is inside the system on the **Settings Guide** page, with a button on KSA HR Settings and on every Ticket Policy.

**Where are the screens?** Inside HR:

- **ERPNext 16:** open **Frappe HR**; **KSA HR** is the last icon on its side rail.
- **ERPNext 15:** in the sidebar, open the arrow next to **HR**; **KSA HR** is under it.
- They are also in the **Connections** of the Employee and Leave Application forms.

**What do you work with?** The menu follows how often you need things. **Mobile App** at its top opens the employee app.

| Group | What is in it | When you open it |
|---|---|---|
| **Contracts** | The employment contract (salary, leave, tickets, shift and holidays at once) and its report | A new employee, a renewal, or new terms |
| **Leave and Tickets** | Leave Application, Ticket Request, Salary in Advance | Every day |
| **End of Service** | The monthly provision, the award, the leave settlement | Every month, and when an employee leaves |
| **Setup** | **Every setting on one screen**, and this guide | The first time, and when a rule changes |
| **Rules and Lists** (folded) | Gratuity Rule, leave categories, ticket policies, destinations, and how requests look on phones | The first time; also reached from the settings screen |
| **Automatic Records** (folded) | Accrual log, leave allocations, ticket entitlements | Only to review: the system makes them |
| **Reports** (folded) | The reports | |

**Contents**

1. [Before you start: HRMS setup](#hrms)
2. [KSA HR Settings](#leave-settings)
3. [Employment contract: everything at once](#contract)
4. [Employee record](#employee)
5. [Ticket destinations](#destinations)
6. [KSA Ticket Policy](#ticket-policy)
7. [Ticket entitlement](#entitlement)
8. [Ticket request: from request to payment](#ticket-request)
9. [Salary in advance](#salary-advance)
10. [End of service: leave settlement](#end-of-service)
11. [End-of-service award and its provision](#eosb)
12. [Dashboard and reports](#dashboard)
13. [Roles](#roles)
14. [Mobile app](#mobile)
15. [My Page: a page for each employee](#my-page)
16. [Common problems](#faq)

**First-time setup order (checklist):**

| # | Step | Where |
|---|---|---|
| 1 | Annual leave type and unpaid leave type | Leave Type |
| 2 | Monthly salary structure assigned to employees | Salary Structure / Assignment |
| 3 | Leave settings in **Preview** mode | KSA HR Settings |
| 4 | Opening balances (if any) | Leave Allocation |
| 5 | Review the pre-flight list and the accrual statement, then switch to **Live** | KSA HR Settings |
| 6 | Destinations | KSA Ticket Destination |
| 7 | Ticket policy and fares | KSA Ticket Policy |
| 8 | A contract for each employee: salary, leave category, tickets and shift | KSA Employment Contract |
| 9 | The Saudi Gratuity Rule and the provision accounts | KSA HR Settings, End of Service tab |
| 10 | Check the screens shown on phones and send employees the link | KSA HR Settings, Mobile App tab |
| 11 | Make sure the scheduler is running | System Settings / bench |

---

<a id="hrms"></a>

## 1. Before you start: HRMS setup

The app builds on the standard HRMS screens, so these must be right first.

**Annual Leave Type**

| Setting | Value | Why |
|---|---|---|
| Is Earned Leave | **Off** | If on, HRMS adds days too and the balance is counted twice. The app refuses this type |
| Is Leave Without Pay | Off | |
| Is Compensatory | Off | |
| Is Carry Forward | On if the balance moves to the next year | If off, unused days lapse at year end (the pre-flight list says so) |
| Maximum Leave Allocation Allowed | 0 | A number below 30 stops the accrual at that cap |
| Allow Negative Balance | Your policy | |

**Unpaid leave type**

- Must have **Is Leave Without Pay** ticked. The app finds unpaid leave by this flag.
- For partially paid leave (for example sick leave at half pay), make a type with **Is Partially Paid Leave** and **Fraction of Daily Salary per Leave**, and tick "Count Partially Paid Leave" in the app settings if it should reduce the accrual.

**Don't use a Leave Policy for annual leave**

- A Leave Policy Assignment gives the whole year at once. With the monthly accrual on top, days are counted twice.
- The app skips allocations made by a Leave Policy (it never adds to them) and shows how many there are in the pre-flight list. Cancel them, or tick **Exclude from KSA Leave Accrual** on those employees.

**Payroll (for cash in lieu and salary in advance)**

- A monthly **Salary Structure** (Payroll Frequency = Monthly) assigned with a **Salary Structure Assignment**. Salary in advance is refused without an assignment or with a non-monthly structure.
- An **Earning** **Salary Component** for ticket cash, for example "Ticket Allowance".
- **Payroll Settings**: if "Payroll Based On" = **Attendance** and "Consider Unmarked Attendance As" = **Absent**, salary in advance is refused, because a slip made before the month ends would deduct every day not marked yet. Mark the month's attendance first, or set unmarked days to Present.

**Scheduler**

- The monthly accrual and the ticket entitlements run every night (`daily_long` job). The scheduler must be on:
  `bench --site <site> enable-scheduler`
- On Frappe Cloud the scheduler is already on.

---

<a id="leave-settings"></a>

## 2. KSA HR Settings

**One** screen for every setting: leave, salary, tickets, end of service and the mobile app. The defaults are the Saudi Labor Law numbers; you can change every one of them.

| Tab | What is in it |
|---|---|
| **Annual Leave** | The accrual, days per year, minimum service and leave categories |
| **Unpaid Leave** | What unpaid leave does to the annual leave and to the length of service |
| **Salary** | The wage, days in a month and salary in advance |
| **Travel Tickets** | Your ticket policies, with a button to add one |
| **End of Service** | The Gratuity Rule, the monthly provision, accounts and the leave payout |
| **My Page** | The employee's page: whether it opens after sign-in and shows the salary ([explained](#my-page)) |
| **Mobile App** | The app link, its look, check-in and the screens it shows ([explained](#mobile)) |
| **Labor Law Check** | Your values next to the law's |
| **Advanced** | Things that rarely change |

**HR Manager** edits every tab. **Accounts Manager** edits the End of Service tab and can only read the others.

### Accrual

| Field | Meaning | Suggested |
|---|---|---|
| **Enabled** | Runs the monthly accrual. When off, the nightly job does nothing | On |
| **Mode** | **Preview** only calculates and writes the accrual log; balances are not touched. **Live** posts the days to Leave Allocations | Start in Preview, review, then Live |
| **Annual Leave Type** | The leave type that receives the days. A normal type (not Earned, not unpaid, not compensatory) | "Annual Leave" |
| **Company** | Whose employees accrue. Empty = every company | Your company |
| **Accrue From Month** | First month to calculate, saved as its first day. Any balance before it must come from an opening (manual) Leave Allocation | The month you start |
| **Allocation Period** (Advanced tab) | Period of the Leave Allocations the app creates. **Calendar Year** = 1 Jan to 31 Dec. **Leave Period** follows the active HRMS Leave Period | Calendar Year |
| **Add accrual to existing manual allocations** (Advanced tab) | Manual allocations (such as opening balances) get the monthly accrual only when this is ticked. Tick it after checking they hold only opening balances | Tick after review |

**Opening balance example:** you start in January 2027 and an employee has 12.5 days left from 2026.

1. Make a manual **Leave Allocation** for the annual leave type, 01-01-2027 to 31-12-2027, 12.5 days, and submit it.
2. In the settings: Accrue From Month = 01-01-2027, and tick **Add accrual to existing manual allocations**.
3. Every month 1.75 (or 2.5) days are added to that allocation.

### Days per Year (Labor Law Article 109)

| Field | Default | Meaning |
|---|---|---|
| **Days per Year Before Threshold** | 21 | 21 ÷ 12 = **1.75** days a month |
| **Days per Year After Threshold** | 30 | 30 ÷ 12 = **2.5** days a month |
| **Threshold (Years of Service)** | 5 | The higher rate starts on the exact anniversary day, not at the start of the month |

**Example:** an employee completes 5 years on 10-07-2026. July has 31 days: 9 days at 1.75 and 22 days at 2.5.
9 × 1.75 ÷ 31 + 22 × 2.5 ÷ 31 = **2.282** days.

Years of service count from **KSA Service Start Date** on the employee, or the **Date of Joining** when it is empty.

These numbers are the **default** for everyone. For a group whose contract differs (for example 30 days from the first year), create a **leave category** (next section) instead of changing them here.

### Minimum service before annual leave

| Field | Meaning | Default |
|---|---|---|
| **Minimum Service Before Annual Leave (Months)** | An annual leave can start only after this many months from the **KSA Service Start Date** (or the Date of Joining). 0 = no limit | 0 |

- **Example:** joined 15-03-2026 and the setting is 3. A leave starting on 10-06-2026 is refused with the message "Annual leave can start from 15-06-2026"; a leave from 15-06-2026 is accepted.
- The rule applies to the annual leave type only, and also to requests from the mobile app.
- **HR Manager** (and System Manager) gets a warning instead of an error, for an agreed exception. The approver can then approve it even without the HR Manager role. Changing the start date checks the rule again.
- It works even when the accrual is off. Days still accrue from the first month; only **using** them waits.

<a id="categories"></a>

### Annual leave categories (KSA Leave Category)

A small form for each group of employees whose days differ from the law. The categories are listed on the **Annual Leave** tab, with a button to add one. Employees with no category get the settings' days (21, then 30 after 5 years).

| Field | Meaning |
|---|---|
| **Category Name** | For example "Managers 30 days" |
| **Same Days Every Year** | Tick when the group gets the same days from the first year (no step after 5 years) |
| **Days per Year** | Days a year (before the threshold, or every year when ticked) |
| **Days per Year After Threshold** and **Threshold** | For a category with its own step, for example 25 days, then 35 after 3 years |

**Examples**

| Category | Setup |
|---|---|
| 30 days from day one | Same Days Every Year ✔, Days per Year = 30 |
| The law (21, then 30) | No category needed: it is the default |
| 25, then 35 after 3 years | Days per Year = 25, After = 35, Threshold = 3 |

**Putting employees in a category**

- **One employee:** on the Employee, table **Annual Leave Category**: category, **From Date** and a reason.
- **A group:** on the category, button **Assign to Employees**: pick the start date and filter by company, department, branch, grade, designation or employment type. "Only employees without a category" is ticked by default.

**When the category changes (a promotion, for example)**, add a **new row** with the date of the change; don't edit the old row. Months before the date keep the old days, months after use the new ones, and a month that changes in the middle is split by days.

**Exception:** one employee with a different contract gets a row with another category and the reason in **Reason**, kept on the employee record.

**Changing the days of an existing category** recalculates every employee in it from the date they joined it, and posts the difference as corrections. To start new days from a date only, create a new category and add it with that From Date.

**Below the law:** days below Article 109 (21, and 30 after 5 years) save with a warning. Use that only for a justified case.

The **KSA Service Milestones** report reads each employee's category: employees with the same days every year don't appear, and a category with its own threshold shows that threshold.

### Unpaid Leave tab

**Effect on annual leave:**

| Field | Meaning |
|---|---|
| **Unpaid Days Method** | How unpaid leave reduces the accrual (examples below) |
| **Ignore First N Unpaid Days per Month** | Threshold method only: the first N unpaid days of a month are not counted |
| **Days of Each Unpaid Leave That Still Accrue** | Article 116 (default 20): the first N days of each unpaid leave still accrue. The end of service uses the same number |
| **Count Partially Paid Leave** | Partially paid leave reduces the accrual by its unpaid share. Half pay = half an unpaid day for each day |
| **Count Absent Attendance as Unpaid** | Submitted Attendance marked Absent counts as an unpaid day; Half Day without a leave type counts as half |

**The four methods:** April (30 days), 1.75 days a month, one unpaid leave of 10 days.

| Method | Calculation | Accrued |
|---|---|---|
| **Proportional** | 1.75 × (30 − 10) ÷ 30 | **1.167** |
| **Whole Month Only** | The month is not fully unpaid, so nothing is deducted | **1.75** |
| **Threshold**, N = 5 | Only 10 − 5 = 5 days count: 1.75 × 25 ÷ 30 | **1.458** |
| **Article 116**, N = 20 | A 10-day leave is inside its first 20 days, so nothing is deducted | **1.75** |

A month that is entirely unpaid gives **zero** with every method, except Article 116 when the leave's first 20 days fall in that month.

**Article 116 in detail.** Labor Law Article 116: during an unpaid leave the contract is suspended only for the part **beyond 20 days**, unless agreed otherwise. So the first 20 days of each unpaid leave count as service and still accrue; only the days after them stop the accrual.

- The count is **per leave**, not per month: a leave from 6 April to 10 May (35 days) has 25 days in April (20 accrue, 5 don't) and 10 in May (none accrue): April 1.75 × 25 ÷ 30 = **1.458**, May 1.75 × 21 ÷ 31 = **1.185**.
- Applications that follow each other with **no day between** count as one leave, so splitting a long leave into short applications doesn't reset the 20 days.
- It applies to **Leave Without Pay** types only. Partially paid leave and absences reduce the accrual as in Proportional.
- The month's breakdown in the accrual log shows it, for example `[Article 116: 20 unpaid d still accrue]`.
- If your contract or work regulations agree otherwise, change the number (0 = every unpaid day stops the accrual, the same as Proportional).

> New installations start with **Article 116**, the closest to the law. A site that was already set up keeps its method. Use the one in your company's work regulations.

**Effect on end of service (Unpaid Days Taken Off the Service):** the unpaid days taken out of the length of service when the award is calculated:

| Choice | Meaning |
|---|---|
| **Labor Law Article 116** (default) | Only the days beyond the first 20 of each unpaid leave |
| **All Unpaid Days** | Every unpaid day, as the HRMS Gratuity form counts them |
| **Do Not Deduct** | Nothing: every day counts as service |

<a id="wage"></a>

### Salary tab

| Field | Meaning | Default |
|---|---|---|
| **Monthly Wage Comes From** | Where the leave settlement, the salary paid early and the leave liability take the monthly wage from. **Salary Structure Assignment Base**, **Last Salary Slip Gross**, **Gratuity Rule Components** (the earnings in the Gratuity Rule, such as basic and housing: the same wage as the end of service), or **Manual** | Salary Structure Assignment Base |
| **Days in a Month** | Daily wage = monthly wage ÷ this number, **everywhere**: leave liability, salary in advance, the settlement and the end of service provision | 30 |
| **Create It** | How the salary in advance is made: **By Hand** with HR's button, **When the Employee Asks** on approval if the employee ticked "Pay My Salary in Advance", or **Every Annual Leave** on approval of every annual leave | By Hand |
| **Only for Leaves of at Least (Days)** | Shorter leaves are not made automatically; the button stays. 0 = any length | 0 |
| **Payday (Day of the Month)** | An employee away on this day gets the whole month early; one who is back before it gets the leave days only. 0 = last day of the month | 0 |
| **Leave Days Only: Salary Components** | Two components created for you (earning and deduction), explained in [section 9](#salary-advance) | |

If the automatic advance fails (for example a component has no account), **the leave is still approved**. The reason is shown and kept as a comment on the leave, and you can make the advance with the button.

### Travel Tickets tab

Lists your ticket policies (every how many years, and the company), with a button to add one. The policy itself is explained in [section 6](#ticket-policy).

### Contracts tab

The alerts before a contract and before a probation ends, explained in [section 3](#contract).

### End of Service tab

Everything about the award, its provision and their accounts, explained in [section 11](#eosb).

| Field | Meaning |
|---|---|
| **Leave Payout Salary Component** | An **Earning** (for example "Leave Encashment"). KSA Leave Settlement pays the unused balance with it as an Additional Salary. See [section 10](#end-of-service) |

<a id="law"></a>

### Labor Law Check tab

A table shows each rule (annual leave, unpaid leave, the daily wage, the end of service award and resignation): your value, the law's value and the result:

| Result | Meaning |
|---|---|
| **As in the law** (green) | The same as the law |
| **Better for the employee** (blue) | Gives the employee more than the law, which is allowed |
| **Less than the law** (orange) | Below the law; review it with your legal adviser |

**Use the Labor Law Values** puts the Saudi values back (21 / 30 / 5 years, Article 116 with 20 days for the leave and the end of service, a 30-day month). Nothing is kept until you save. The award row is read from the **Gratuity Rule** and the resignation row from [the reasons and shares](#leaving); the button leaves both alone. The table only compares; it doesn't block any value.

### Advanced tab: monthly run

| Field | Meaning | Suggested |
|---|---|---|
| **Recheck Last N Months** | Every night the last N completed months are recalculated; any difference is posted as a **Correction**. This catches unpaid leave entered late or a changed joining date. 0 to 24 | 3 |
| **Last Run On / Last Run Summary** | The last run and its result (read only) | |

**When are days posted?** A month is calculated after it ends: December's days are posted on the night of 1 January. Each run covers every completed month since Accrue From Month that was never posted, plus the last N months for rechecking.

### Buttons on the settings form

| Button | What it does |
|---|---|
| **Run Now** | Runs the calculation now in the background instead of waiting for the night (Preview calculates only, Live posts) |
| **Recalculate From Month** | Recalculates every month from the one you choose; differences are posted as corrections. Use it after a big back-dated change |
| **Explain One Employee** | For one employee: every month, the days, unpaid leave, the rate and what was posted |
| **Accrual Log** | Every calculation (Preview, Posted, Skipped or Reversed) |
| **Accrual Statement** | The accrual statement report |
| **Settings Guide** | This guide |

### Pre-flight checks

Under the settings, a check lists anything that could go wrong:

- **Errors** (must be fixed before Live): the leave type is missing, Earned, unpaid or compensatory; Accrue From Month is empty; Allocation Period is Leave Period but no Leave Period is active.
- **Warnings**: allocations from a Leave Policy (skipped), manual allocations waiting for your approval, no leave type marked Is LWP, or a maximum allocation below 30.
- **Info**: the balance is not carried forward, negative balance is allowed, what payroll is based on.
- **Allocations table**: every allocation of this type from the start month, marked Leave Policy (skipped), Manual or KSA accrual.

You can't switch to **Live** while there are errors; the message says what is missing.

**Changing the leave type after Live** is refused once days were posted to the old type, so the balance is not split in two. Cancel those allocations first, or keep the type.

---

<a id="contract"></a>

## 3. Employment contract (KSA Employment Contract)

One screen instead of five or six: write the employee's terms once and, when you **submit** the contract, the system creates the usual HRMS records. Payroll, leave and attendance work on them as before.

**Where is it?** The **Contract** button on the Employee, or in the menu: **KSA HR**, then **Contracts**.

| In the contract | What the submission does |
|---|---|
| **From / To**, notice and probation | Contract End Date, Notice (days) and Confirmation Date on the Employee |
| **Salary Structure** and basic salary | A new Salary Structure Assignment |
| **Leave Category** | A new row in the employee's leave categories from the Apply From date |
| **Tickets For**: Employee and Family, Employee Only, or No Tickets | Ticket policy, destination and family table on the Employee |
| **Shift** | A new Shift Assignment; the old one ends the day before |
| **Holiday List** | ERPNext 16: a Holiday List Assignment. ERPNext 15: the Holiday List field of the Employee |

### Making a contract

1. Choose the employee. The fields are filled with what the employee has **now**. For a new employee with an **Employee Grade**, the salary comes from the grade.
2. Enter the dates of the contract and change only what is different. **A part you leave empty is not touched.**
3. Check the **What This Contract Changes** table below: the value now, the new one, from when, and what happens. Red lines must be fixed before submitting; orange ones are for your information.
4. Save. An **HR User** prepares the contract and an **HR Manager** submits it.

If anything fails during the submission, nothing is created at all. After it, the same table shows each record that was made, with its link.

### Apply From

The date on which the salary, leave, shift and holidays start.

- **A new employee:** the first day of the contract.
- **An existing employee whose contract you record for the first time:** today, so the past doesn't change.
- **Salary:** use the first day of a month. HRMS calculates the **whole** month on the last assignment that starts before the month ends, so a change on the 15th changes the whole month.
- **A date in the future:** the salary, leave category and shift (and the holiday list on 16) are created at once with their date. The tickets (and the holiday list on 15) are Employee fields without a date, so they stay **Waiting** and the system applies them on their day.

### Renew and Change Terms

From a submitted contract:

- **Renew:** a new contract that starts after the old one ends, just as long, with all the current terms. Change what you want and submit.
- **Change Terms:** the same contract and dates with other terms from a date, for example a raise or another shift. The first of next month by default.

A renewal **doesn't restart the service** (Article 56): leave and the end-of-service award go on from the date of joining.

### Cancelling

Cancelling a contract puts back everything it changed. It is refused, with the reason, in two cases:

- A **Salary Slip** was submitted on that salary.
- **Attendance or a check-in** is recorded on that shift.

In both cases use **Change Terms** from a new date. If somebody changed a value by hand after the contract, cancelling leaves it alone (**Left As Is**).

### Labor Law reminders

These only inform; they don't stop the submission:

| Article | When it appears |
|---|---|
| **53** | A probation longer than 180 days |
| **54** | A probation in a renewal |
| **55** | A fixed term renewed 3 times in a row, or terms that reach 4 years, whichever is less: if the work goes on, the contract becomes open-ended. Non-Saudi employees follow Article 37 |
| **75** | Notice shorter than 60 days in an open-ended contract |

For Article 55 on an existing employee, enter **First Contract Started On** and **Times Renewed** in the first contract you record. After that they are calculated.

### Before a contract ends

In **KSA HR Settings, Contracts tab**:

| Setting | Meaning | Suggested |
|---|---|---|
| **Contract End (Days Before)** | An alert to every HR Manager this many days before a fixed term ends. Once per contract, and not when it is already renewed | 60 |
| **Probation End (Days Before)** | The same before a probation ends | 14 |
| **Send the Alerts by Email Too** | Also sends the alert by email. Needs an outgoing email account | Your choice |

**The end of a contract doesn't stop the salary or the leave by itself.** If the employee is leaving, set the **Relieving Date** on the Employee.

### Recording the contracts of current employees

1. Open the **KSA Employment Contracts** report and choose **Employees Without a Contract**.
2. Open each employee and press **Contract**: everything the employee has is filled in, and you only enter the contract dates.
3. Check the table: every line except the contract end date should say **No change**. Submit.

This screen is for the system only; it doesn't document the contract with any government body. The number of the documented contract and the signed copy have fields at the bottom.

---

<a id="employee"></a>

## 4. Employee record

The app adds two sections to Employee.

**KSA Leave**

| Field | Meaning |
|---|---|
| **Exclude from KSA Leave Accrual** | No accrual from the app, for example the employee gets leave from a Leave Policy or has a different contract |
| **KSA Service Start Date** | Start of service for the 5-year count when it differs from the joining date (for example recognised prior service). Empty = Date of Joining |
| **Annual Leave Category** | The employee's categories with their dates (category, From Date, Reason). Empty = the settings' days. See [Annual leave categories](#categories) |

**KSA Travel Tickets**

| Field | Meaning |
|---|---|
| **Ticket Policy** | The employee's ticket policy. Without it there are no ticket entitlements |
| **Ticket Destination** | Home destination. Without it the entitlement is created without a price, with a note |
| **Dependents** | Family: name, relation (Spouse / Child), date of birth, ID / Iqama / Passport number, and **Ticket Eligible** |

**Dependents notes:**

- **A child's date of birth matters**: a child is covered up to the policy's age limit, counted on the travel date.
- Untick **Ticket Eligible** for a dependent the contract doesn't cover, such as a child living abroad.
- The policy limits the number of spouses and children. When there are more, they are taken in the order of the table, so order them by priority.

**Leave Application** gets a **Pay My Salary in Advance** tick the employee can set; HR sees it as a note on the leave.

**Leave Allocation**: allocations the app creates are marked **Managed by KSA Accrual**. Don't edit New Leaves Allocated by hand unless you mean to add or remove days.

---

<a id="destinations"></a>

## 5. Ticket destinations (KSA Ticket Destination)

| Field | Meaning |
|---|---|
| **Destination** | Name, for example "Cairo" or "Amman" |
| **Country** | Optional |
| **Airport Code** | For example CAI (optional, for reference) |
| **Disabled** | Stop using it without deleting |

The destination goes on the employee; its price goes in the policy's fares table.

---

<a id="ticket-policy"></a>

## 6. KSA Ticket Policy

You can have several policies, for example "Staff — Yearly", "Managers — Yearly Business" and "Workers — Every 2 Years".

### Basics

| Field | Meaning |
|---|---|
| **Policy Name** | Name of the policy |
| **Company** | Empty = every company |
| **Disabled** | No new entitlements are created |

### Entitlement

| Field | Default | Meaning |
|---|---|---|
| **Every N Years** | 1 | A ticket falls due every N years from the date of joining |
| **Valid For (Months)** | 12 | An unused entitlement expires this many months after it falls due |
| **Generate From** | — | Entitlements that fell due before this date are not created. Set it to the day you start using the app, so past years are not generated |
| **Class** | Economy | Economy, Business or First. The fare is taken for this class |

**Example:** joined 15-03-2019, yearly policy, valid 12 months, Generate From = 01-01-2026.

- Due 15-03-2026, valid until 14-03-2027.
- Due 15-03-2027, valid until 14-03-2028.
- 2020 to 2025 are not generated because they are before Generate From.

With **every 2 years**: due 15-03-2021, 15-03-2023, 15-03-2025, … (only those after Generate From).

### Family

| Field | Default | Meaning |
|---|---|---|
| **Covers Spouse** | No | The policy covers the spouse |
| **Max Spouses** | 1 | |
| **Covers Children** | No | The policy covers children |
| **Max Children** | 2 | |
| **Child Age Limit** | 18 | A child is covered until this age (on the travel date) |

### Proof of Leave

| Field | Default | Meaning |
|---|---|---|
| **Requires an Annual Leave** | On | A ticket or its cash is given only for an annual leave actually taken. The request is linked to the Leave Application and can't be approved before the leave is approved |
| **Minimum Leave (Days)** | 0 | Shortest leave that earns a ticket, for example 15. 0 = any length |
| **Travel Margin (Days)** | 2 | Departure may be this many days before the leave starts, and return this many days after it ends (weekend or public holiday next to the leave) |

**Example:** leave 10 to 25 January, margin 2 ⇒ departure from 8 to 25 January, return by 27 January.

If your company gives tickets without a leave, untick **Requires an Annual Leave**.

### Cash in Lieu

| Field | Meaning |
|---|---|
| **Allow Cash in Lieu** | The employee may take the fare as cash instead of a booking |
| **Salary Component** | The Earning component used. On approval an **Additional Salary** is created and appears on the salary slip of the month the employee chose |

### Fares

A fixed **round-trip** fare for each:

| Destination | Traveller | Class | Round-Trip Fare |
|---|---|---|---|
| Cairo | Employee | Economy | 2,500 |
| Cairo | Spouse | Economy | 2,500 |
| Cairo | Child | Economy | 1,050 |

- **Traveller**: Employee, Spouse or Child.
- Add a fare for every traveller type the policy covers, in the policy's class.
- Example: employee, spouse and one child to Cairo ⇒ 2,500 + 2,500 + 1,050 = **6,050**.
- A missing fare creates the entitlement with a note "No fare in policy …", and the Cost Forecast report counts it under "Missing Fare or Destination".

### Buttons

| Button | What it does |
|---|---|
| **Generate Entitlements Now** | Creates the entitlements that are due now, in the background, instead of waiting for the night. Useful after making a new policy or assigning it to employees |
| **Settings Guide** | This guide |

---

<a id="entitlement"></a>

## 7. Ticket entitlement (KSA Ticket Entitlement)

Created every night for every **Active** employee with a policy, on the due date (the joining anniversary every N years).

| Status | Meaning |
|---|---|
| **Available** | Can be requested |
| **Requested** | Has a request not approved yet (Draft or Pending Approval) |
| **Used** | A Company Booking request was approved |
| **Cashed** | A Cash in Lieu request was approved |
| **Expired** | Validity ended without use |
| **Cancelled** | HR withdrew it (**Cancelled by HR**) |

- **Estimated Cost** comes from the fares and dependents on the due date.
- When a request is cancelled or rejected, the entitlement goes back to **Available** by itself.
- The entitlement form has a **Request Ticket** button that opens a ready request.

---

<a id="ticket-request"></a>

## 8. Ticket request: from request to payment

### Workflow

```
Draft  ──(Send for Approval)──▶  Pending Approval  ──(Approve)──▶  Approved  ──(Mark Issued)──▶  Issued
                                         │
                                         └──(Reject)──▶  Rejected
Approved / Issued ──(Cancel)──▶ Cancelled
```

| Step | Who |
|---|---|
| Create and Send for Approval | The employee (mobile or Desk), HR User or HR Manager |
| Approve or Reject | **HR Manager** only, and not on their own request |
| Mark Issued with the booking number | HR Manager |

### Fields

| Field | Meaning |
|---|---|
| **Entitlement** | Empty = the employee's oldest available entitlement |
| **Leave Application** | The annual leave for this trip. Empty = the leave that covers the departure date; without a departure date, the next upcoming leave |
| **Leave Exception** and **Exception Reason** | HR only: a ticket without a leave (for example the company postponed the employee's leave). The reason is mandatory. The employee can't tick it |
| **Settlement** | **Company Booking**: HR books. **Cash in Lieu**: the fare is paid with the salary (if the policy allows) |
| **Destination** | Empty = the entitlement's destination |
| **Departure Date / Return Date** | For the booking. Filled from the leave when empty |
| **Pay With Salary Of** | Cash only: any day of the month whose salary carries the cash |
| **Travellers** | Empty = the employee and eligible dependents. **Refill Travellers** fills it again. Only the dependents on the employee record are allowed, within the age and number limits |
| **Total Fare** | From the policy fares |
| **Ticket / Booking Number**, **Issued On**, **Actual Cost** | Filled by HR after approval. An actual cost above the fare is flagged in the Ticket Register |

### Checks before approval (when the policy requires a leave)

1. The leave is the same employee's.
2. It is not cancelled or rejected.
3. It is **Approved** and submitted (at approval time).
4. Its type is the annual leave type from the settings.
5. It is not shorter than **Minimum Leave (Days)**.
6. It doesn't end before the entitlement's due date.
7. Departure and return are inside the leave, with the margin.
8. **One ticket per leave**.

If the leave is cancelled and amended, the ticket moves to the new leave by itself once it is approved.

### Cash in lieu

1. Settlement = **Cash in Lieu**, and choose **Pay With Salary Of**.
2. When HR approves, an **Additional Salary** is created with the policy's component.
3. The amount appears on that month's salary slip.
4. Cancelling the request cancels the Additional Salary.

---

<a id="salary-advance"></a>

## 9. Salary in advance (KSA Leave Salary Advance)

This is not a loan or an Employee Advance. It is the employee's own salary, paid before its usual date because of the leave. Article 109 says the leave is "paid in advance".

**Steps:**

1. Open the Leave Application. It must be **Approved** and submitted.
2. Click **Pay Salary in Advance**. You get one line per month of the leave, each with 3 choices:

| Choice | What happens | When |
|---|---|---|
| **Whole Month** | A **Payroll Entry** for this employee only, for the whole month; the company payroll for that month skips the employee | The employee is away on payday |
| **Leave Days Only** | The month's leave days × (monthly wage ÷ 30) are added to the salary of the **previous month** and taken back from this month's salary. The company payroll pays the rest as usual | The employee is back before payday, but the leave days are paid before the trip |
| **Don't Pay Early** | Nothing | The month is paid with everyone |

The dialog follows **Payday** in the settings (default: the last day of the month): Whole Month for a month whose payday falls inside the leave, Leave Days Only for a month the employee returns in before payday. You can change it.

To have it made without the button, use **Create It** on the **Salary** tab of KSA HR Settings ([explained here](#wage)).

**Example:** wage 9,000; leave 15-11 to 14-12, back on 15-12 (14 leave days in December).

| Month | Choice | Paid when | Amount |
|---|---|---|---|
| November | Whole Month | Before travel | 9,000 + 4,200 (14 × 300) = 13,200 |
| December | Leave Days Only | With December's regular payroll | 9,000 − 4,200 = 4,800 |

3. **Whole Month**: in the Payroll Entry, **Create Salary Slips**, then **Submit Salary Slip**. The advance status follows by itself: Payroll Entry Created, Salary Slip Created, Salary Slip Submitted.
4. **Leave Days Only**: two **Additional Salary** records are made, an earning on the previous month and a deduction on this month; the status is Additional Salary Created. A draft slip of the previous month is updated by itself.

| Field | Meaning |
|---|---|
| **Salary Month** | Any day of the month (saved as its first day) |
| **What to Pay Early** | Whole Month or Leave Days Only |
| **Payroll Posting Date** | Posting date (Whole Month only) |
| **Payment Account** | Bank or cash account (optional, Whole Month only) |
| **Monthly Wage** | Leave Days Only: from the Salary Structure Assignment (or the last salary slip, as in KSA HR Settings). Editable before submitting |
| **Amount Paid Early** | Leave days × wage ÷ 30 |

**One-time setup for Leave Days Only:** the app creates two salary components, **Leave Days Paid Early** (earning) and **Leave Days Paid Early Recovery** (deduction), and sets them in KSA HR Settings. Open each and add the same account for your company under **Accounts**. Use an asset account such as **Employee Advances**, so each month's salary cost stays in its month.

**Double-payment guards:**

- The company's regular payroll skips the employee only for a month paid **whole** in advance.
- One advance per month, whatever its type.
- Whole Month: refused if a salary slip already covers the month.
- Leave Days Only: refused if the previous month or this month is already paid (submitted slip), if the employee joined this month, or if a component has no account.
- Refused if the month is outside the leave, the leave is unpaid, or the employee is not active or leaves before that month.
- Cancelling: Whole Month can't be cancelled after the Payroll Entry made salary slips (cancel the Payroll Entry first). Leave Days Only can't be cancelled once a submitted slip paid part of it; otherwise cancelling cancels both Additional Salaries.

**Still by hand:** if the employee comes back late after the month was paid, deduct the late days from the next month with an Additional Salary.

---

<a id="end-of-service"></a>

## 10. End of service: leave settlement (KSA Leave Settlement)

Article 109 doesn't allow paying cash instead of leave while the employee is working. **Article 111** says that when the service ends, the employee is paid the wage of the leave days earned and not used, including the share of the last year. The settlement does exactly that, and nothing else (the end-of-service award is in [section 11](#eosb)).

**Steps:**

1. Set the **Relieving Date** on the employee record.
2. On the employee record, click **Leave Settlement** (HR Manager). It opens the existing settlement, or a new one.
3. Save: the days and the amount are calculated, with the explanation in **How the Days Were Calculated**.
4. Submit: an **Additional Salary** is created and submitted with the amount, so it is paid with the last salary slip.

**Days to pay** = the HRMS **balance on the relieving date** + the **accrual not yet posted** up to that date.

- The monthly run posts a month after it ends, so the last month (and any month not posted yet) is calculated here, with the same rules (unpaid leave, Article 116, the 5-year rate). Nothing is posted by the settlement; the nightly run still posts the last month later, so the accrual log stays complete.
- In **Preview** mode, or for an employee excluded from the accrual, only the HRMS balance is used.
- If no allocation covers the relieving date yet (for example early next year), the balance at the end of the last allocation is used, and the explanation says so.

**Settlement Amount** = days × daily wage, where daily wage = monthly wage ÷ 30 (the number is in the settings).

| Field | Meaning |
|---|---|
| **Wage Basis** | Salary Structure Assignment Base, Last Salary Slip Gross, **Gratuity Rule Components** (the same wage as the award), or **Manual** (enter the actual wage: basic plus fixed allowances, as in your contract) |
| **Payout Payroll Date** | The month whose salary slip carries the payout. Default: the relieving date. It must be between the joining and relieving dates |
| **Salary Component** | Default from the settings |

**Example:** 5 years and more (2.5 days a month), relieving date 15-06-2026, January to April posted (10 days), monthly wage 9,000.
May 2.5 + June 2.5 × 15 ÷ 30 = 1.25, so 3.75 days not posted yet. Days to pay = **13.75**. Daily wage 300. Amount = **4,125**.

**Guards:**

- One settlement per employee; cancel it to make another.
- Submitting is refused if there is nothing to pay or the wage is zero.
- A warning appears if the payout payroll date's salary slip is already submitted (it wouldn't include the payout).
- After the settlement is submitted, a new annual leave for that employee is refused (it would be paid twice), and the **Leave Liability** report leaves the employee out.
- Cancelling the settlement cancels its Additional Salary. If a submitted salary slip already used it, cancel that slip first.
- If the relieving date is still ahead, leaves or unpaid days before it change the result: cancel and amend the settlement.

---

<a id="eosb"></a>

## 11. End-of-service award and its provision (EOSB Provision)

This was the separate **eosb_provision** app; it is now part of this one, with **the same documents and the same data**. Its settings are a tab of the one settings screen. There are two parts:

- **The award itself (Gratuity):** the standard HRMS form when an employee leaves, calculated from a **Gratuity Rule**.
- **The monthly provision (EOSB Provision):** every month, what each employee has earned so far (end of service and unused leave), with a journal entry for the difference from last month only.

**First-time setup:**

1. Open **KSA HR Settings**, tab **End of Service**, and click **Create Saudi Gratuity Rule**. Choose the earnings that are part of the wage (basic, housing and every fixed allowance). It creates a Gratuity Rule as in Article 84: half a month for each of the first 5 years, a full month for each year after them, parts of a year in proportion.
2. In **Company Accounts**, add a row per company: expense and provision accounts, plus the leave accounts if you book the leave provision.
3. Save. Create an **EOSB Provision** dated the end of the month, click **Get Employees**, review and submit. Or set **Create the Provision** to **Every Month** and it is made for you.
4. If a provision is already booked in your accounts, start with an **Opening** document, so the next month books only the difference.

**Example:** exactly 7 years of service and a wage of 10,000. Due = 5 × 5,000 + 2 × 10,000 = **45,000**. The next month's entry is only 10,000 ÷ 12 = **833.33**.

| Setting | Meaning |
|---|---|
| **Gratuity Rule** | The main setting. Its earnings are **the wage**, and its slabs are the months for each year. The screen shows what the rule says next to it; change it on the rule itself |
| **Read the Earnings From** | The amounts of those earnings: Salary Structure Assignment or the last salary slip |
| **Slab Calculation** | Shown only when the rule says **Current Slab**: the sum of the slabs (Saudi), or as the rule says |
| **Award When an Employee Leaves** | Always the full award, or by the reason for leaving. Explained [below](#leaving) |
| **Create the Provision** | **By Hand**, or **Every Month** or **Every Quarter** by itself on the first day of the new period. An opening provision must exist first |
| **Employees with Relieving Date** | Once an employee has a relieving date: out of the provision at once, or kept until that date |
| **Unused Leave in the Provision** | Off, calculate only, or calculate and post |
| **Use the Saudi Annual Leave Balance** | Takes the leave type from the Annual Leave tab and adds the days earned up to the provision date that are not posted yet. Without it, the current month's days are booked a month late |
| **Company Accounts** | A row per company with its accounts. A salary component can have its own accounts on the Salary Component form |
| **Journal Entry Options** (folded) | Submit the entry automatically, one line per employee or grouped, and the opening provision with or without an entry |

The unpaid days taken off the service are on the **Unpaid Leave** tab and the days in a month on the **Salary** tab: one number for everything.

**Want the leave paid on the same wage as the end of service?** On the Salary tab, set **Monthly Wage Comes From** to **Gratuity Rule Components**. The rule's earnings are then the wage everywhere.

**Guards:** a provision's journal entry can't be cancelled or changed on its own; cancel the EOSB Provision and it cancels its entry. A provision can't be dated before the last one.

<a id="leaving"></a>

### The award by the reason for leaving (Articles 80, 85 and 87)

**Off until you switch it on.** On the **End of Service** tab, the field **Award When an Employee Leaves**:

| Choice | Meaning |
|---|---|
| **Always the Full Award** (default) | The full award for every reason. Nothing is taken off |
| **By the Reason for Leaving** | HR chooses the reason on the Gratuity, and the award follows the two tables below |

Choosing the second one fills in both tables with the law's values, and you can change them before saving:

**Reasons for Leaving:** add, rename or remove rows. Each reason gives the full award, an award by years of service, or no award.

| Reason | In the law |
|---|---|
| End of contract, or ended by the company (Article 84) | Full |
| Resignation (Article 85) | By years of service |
| Left within 6 months of her marriage or 3 months of giving birth (Article 87) | Full |
| Force majeure (Article 87) | Full |
| Left because the company broke its obligations (Article 81) | Full |
| Retirement, disability or death | Full |
| Dismissed for cause (Article 80) | None |

**Award by Years of Service:**

| Service | Share in the law |
|---|---|
| Less than 2 years | None |
| At least 2 years | 33.33 (exactly a third) |
| More than 5 years | 66.67 (exactly two thirds) |
| At least 10 years | 100 |

**On the Gratuity**, a **Reason for Leaving** section shows the reason, the full award, the share, the award to pay and a line that explains the calculation. If the employee has a resignation letter date, the form only points it out; the choice is yours.

**Example:** 8 years and a wage of 10,000. Full award = 5 × 5,000 + 3 × 10,000 = 55,000. Resignation = two thirds = **36,666.67**.

- **Exception:** an HR Manager can tick **Set the Share by Hand** and enter another share with a reason, which is kept on the document.
- **The limits follow the calendar:** one day short of 2 years gives nothing, and exactly 5 years is still a third. Days taken off the service (Unpaid Leave tab) come off first.
- **When the award is zero**, the document stays a draft. It can't be submitted, because there is nothing to pay.
- **The provision keeps counting the full award**, because the reason is known only at the end. If the employee gets less, the difference stays in the provision account until your accountant closes it with a journal entry (debit the provision, credit the expense).
- **No Submit button?** HRMS doesn't give HR Manager the Submit permission on Gratuity. Add it in the Role Permission Manager.

### Years on the Gratuity form

With a rule on the **KSA Labor Law** method, the Gratuity form now counts the years exactly as the provision does (30-day months, the last day included, unpaid days by your setting). HRMS used to divide calendar days by 360, so 7 years came out as 7.1 and the amount about 2% too high. Submitted documents don't change; drafts are corrected when they are next saved.

<a id="old-eosb-app"></a>

### If the old eosb_provision app is installed

**The order matters:** update hrsa first, then remove the old app.

1. Take a **backup** of the site.
2. Update **ksa_leave_tickets** and **migrate**. Provisions and journal entries stay as they are, and the values of **EOSB Provision Settings** move by themselves to the End of Service tab.
3. Open an old provision and the End of Service tab and check them. The settings screen shows a notice while the old app is still there.
4. Remove the old app from the site: `bench --site <site> uninstall-app eosb_provision` (or on Frappe Cloud: the site, Apps, Uninstall).

**If you remove the old app before updating hrsa, Frappe deletes the provision tables.** You would have to restore the backup.

Your amounts don't change by themselves: a site that used the old app keeps its choices, without the Saudi leave balance, until you change them.

**One exception:** the days in a month were two numbers (one for the provision, one for leave) and are one now. If they differed, the number you had changed by hand is used, and a comment under the settings screen gives both so you can check it.

**Where things went:**

| In EOSB Provision Settings | In KSA HR Settings |
|---|---|
| Deduct Unpaid Days + Unpaid Days to Deduct | **Unpaid Days Taken Off the Service** (Unpaid Leave tab) |
| Days in Month | **Days in a Month** (Salary tab) |
| Auto Create + Frequency | **Create the Provision** (End of Service tab) |
| Gratuity Rule Details | The table next to Gratuity Rule |
| Everything else | The same meaning, on the End of Service tab |

---

<a id="dashboard"></a>

## 12. Dashboard and reports

### Number cards on the workspace

| Card | Shows | Source |
|---|---|---|
| Leave Accrued This Year (Days) | Days posted this year | Accrual log (Posted) |
| Leave Liability | Value of leave balances for your company (refreshed every hour). HR Manager only because it uses salaries; other roles see N/A | Leave Liability report |
| Ticket Cost This Year | Fares of approved tickets this year | Ticket requests Approved or Issued |
| Salary Paid in Advance This Year | Net pay paid in advance | Salary advances (Salary Slip Submitted) |
| Contracts Ending in 60 Days | Fixed-term contracts about to end and not renewed yet | KSA Employment Contracts report |
| Ticket Entitlements Expiring in 60 Days | Entitlements about to expire; remind the employees | Entitlements |
| Ticket Requests Pending Approval | Waiting for HR | Requests |
| Ticket Requests Needing Attention | Requests with a problem (reasons below) | Ticket Register |

Clicking a card opens the list or report with the same filter.

### Charts

Monthly Leave Accrual, Ticket Cost by Month, Ticket Requests by Status, Ticket Cost Forecast. The **KSA Leave & Tickets** dashboard also has Unpaid Days by Month, Ticket Entitlements by Status and Leave Liability by Department.

### The reports

Each report has summary numbers on top and a chart.

| Report | Answers | Summary |
|---|---|---|
| **KSA Employment Contracts** | Whose contract ends soon, whose ended without a renewal, and who has no contract recorded | Running, ending, ended, in probation, without a contract |
| **KSA Leave Accrual Statement** | What each employee accrued each month, and why | Employees, entitlement, posted, not posted, unpaid days |
| **KSA Leave Balance Reconciliation** | Does the log match the Leave Allocations? | Allocations, need checking, balance |
| **KSA Unpaid Leave Impact** | Days lost to unpaid leave | Unpaid days, days not accrued |
| **KSA Leave Liability** | Value of leave balances (daily wage = monthly ÷ 30). Employees with a submitted leave settlement are left out | Balance, liability, employees without a wage |
| **KSA Service Milestones** | Who reaches 5 years soon (rate change) | Reached, coming up, extra days a year |
| **KSA Ticket Register** | Every ticket request with its leave, booking and cost | Requests, pending, approved fares, cash, actual cost, needs attention |
| **KSA Ticket Entitlements** | Entitlements, status and days left | Available, requested, used, expired, expiring in 30 days |
| **KSA Ticket Cost Forecast** | Expected ticket cost up to a date | Cost, open entitlements, will fall due, missing fare or destination |
| **KSA Leave Salary Advance Register** | Every advance, checked for double payment | Count, paid, waiting for payroll, need checking |
| **EOSB Provision Balance** | What each employee is due on a date, what is booked and the difference | |
| **Employee Salary Assignment Check** | Who has no Salary Structure Assignment (no provision is calculated for them) | |

**Ticket Register — "Needs Attention" appears when:**

- An exception has no reason.
- No leave is linked and the policy requires one.
- The linked leave was cancelled, rejected or deleted.
- The request is waiting for the leave's approval.
- An approved Company Booking's departure date has passed with no booking number.
- The actual cost is above the fare.

---

<a id="roles"></a>

## 13. Roles

| Role | Can |
|---|---|
| **HR Manager** | All settings and policies, submit and cancel contracts, approve and reject tickets, salary in advance, leave settlements, exceptions (including the minimum service) |
| **HR User** | Prepare contracts (without submitting), read settings, policies and leave settlements, create requests and destinations, set an exception. Can't approve |
| **Employee** | Create own ticket requests and send them for approval; see own entitlements and accrual log |

**Finance:** the reports read HRMS records (Leave Allocation, Salary Slip) and ticket requests, and the Accounts Manager role alone has no access to them in HRMS. If an accountant needs the cost and liability reports, give them the **HR User** role, or add **Read** and **Report** permission on those DocTypes in **Role Permissions Manager**.

---

<a id="mobile"></a>

## 14. Mobile app (Mobile App tab)

The mobile app (ESS Hub) is now **part of this app**: there is nothing else to install, and its settings are a tab in KSA HR Settings. The link is the same: **`https://your-site/ess`**

### How an employee starts

1. The employee has a **User**, set in **User ID** on the Employee record.
2. They open the link on the phone and log in. The link and a copy button are at the top of the tab.
3. **Profile**, then **Install the app**. It puts an icon on the phone like any other app.

The site must use **HTTPS** for installing and for the location to work.

### What employees can do

- Check in and out, and see their attendance month.
- See their leave balance and monthly accrual log, and apply for leave.
- Request a ticket with only a departure date; the server picks the entitlement, destination and leave.
- See payslips, custody and holidays, and file any other request you show.
- Managers approve or reject from the **Inbox**.

Employees see only what their permissions allow. The app never gives extra access.

### Settings

Only an **HR Manager** can change this tab. The same settings are inside the app (**Profile**, then **App control center**); a change in one place shows in the other.

| Setting | Default | Meaning |
|---|---|---|
| **App Name / Logo / App Color** | ESS Hub, teal | How the app looks for everyone |
| **Tile Style** | Unified | Every icon in the app color. **Colorful** = each screen keeps its own color |
| **Allow Check-in from the App** | On | Switch it off if attendance comes only from a device |
| **Require Location** | Off | No check-in without a location |
| **Enable Geofence** | Off | Check-in only at the workplace: latitude, longitude and radius (200 m) |
| **Allow Outside Geofence** | Off | Accepts a check-in from outside, but flags it |
| **Minimum Seconds Between Two Check-ins** | 30 | Protects against double taps |
| **Forgotten Check-out After (hours)** | 16 | After that the button goes back to Check-in |
| **Show Colleague Birthdays & Anniversaries** | Off | Name, photo and day only |
| **Always Show Own Custody** | On | Employees see the assets in their custody |
| **Hide Salary Amounts Until Tapped** | On | Amounts are hidden until tapped |
| **Home Screen** | All on | Parts of the home screen: switch each one on or off |
| **Add New DocTypes Automatically** | Off | A new DocType you create on screen appears in the app by itself |

### The screens employees see

The **Screens** table at the end of the tab. Drag to reorder, and open a row to change:

- **Enabled**: shown or not. **Pin on Home**: kept on the home screen.
- Arabic and English name, icon, color and group.
- **Only for Role**: shown to one role only.
- **List Scope**: **Mine** is the employee's own records, **All permitted** is everything their permissions allow.
- **Allow Create / Allow Edit**.

To add a request, press **Add DocTypes to the App** and choose. **Put Back the Recommended Screens** adds back what is missing without changing the rest.

### How each request looks (fields)

Press **Change How a Request Looks**, or open **Request Forms in the App** from the menu. Choose the document and save, press **Load Fields**, then for each field:

- **Visibility**: automatic, shown or hidden.
- **Show at the Top**: shown large at the top (up to 6 fields).
- Another name in Arabic or English.

Hiding only changes the look. Who may read a field is decided by the system's permissions.

<a id="old-ess-app"></a>

### If the old ess_hub app is installed

**The order matters:** update hrsa first, then remove the old app.

1. Take a **backup** of the site.
2. Update **ksa_leave_tickets** and **migrate**. Everything you set in **ESS Hub Settings** moves by itself to the Mobile App tab: name, colors, logo, geofence and the order of the screens. Request layouts stay as they are.
3. Open the tab and check it. A notice tells you the old app is still there.
4. Remove the old app from the site: `bench --site <site> uninstall-app ess_hub` (or on Frappe Cloud: the site, then Apps, then Uninstall).

Employees do nothing: same link, same icon, and the app updates itself when it is opened.

**If you remove the old app before updating hrsa, Frappe deletes the app's settings and the order of its screens.** Leaves, attendance and requests are not affected.

On version 16 the ESS Hub icon on the apps screen goes away with the old app. The link is now **Mobile App** in the KSA HR menu.

---

<a id="my-page"></a>

## 15. My Page: a page for each employee

One page on the desk with everything about the employee. It is close to what the mobile app shows, for people who work on a computer.

**Where is it?** On version 16: inside **Frappe HR**, the **My Page** icon in the side rail, above **KSA HR**. On version 15: the first line of the side menu. The address is `/desk/my-page` on 16 and `/app/my-page` on 15.

### What it shows

| Part | Shows |
|---|---|
| **New Request** | A button for each type of request the employee may make, in groups: leave, attendance and travel, money, and others. The request opens with the employee filled in |
| **Leave Balance** | Left, used and waiting for approval, the yearly entitlement, and the next leave |
| **Travel Tickets** | The ticket ready to request and how long it is valid, or the date of the next one, and which family members it covers. Shown when the employee has a ticket policy |
| **My Contract** | From and to, days left, end of probation, notice, and until when it was renewed |
| **Salary** | The basic salary and the last salary slip, hidden until the eye is clicked |
| **Shift and Holidays** | The shift and the next public holidays |
| **Custody and Advances** | Assets held and advances not settled yet |
| **My Requests** | Every request of every type: its state and who has it now. Filter by state and by type |
| **Waiting for Your Approval** | For a manager who has something to approve |

### Settings (My Page tab)

| Setting | Meaning | Suggested |
|---|---|---|
| **Open My Page After Sign-in** | Employees land on their page. Only for users whose roles are Employee (or approver of leave or expenses) and who have no Default Workspace or Default App. HR and accounting land where they always did | On |
| **Show the Salary** | The employee sees the salary card | On |
| **Hide Salary Amounts Until Tapped** (Mobile App tab) | Hides the amounts until the eye is clicked. One setting for the mobile app and this page | On |

**Where do the types of request come from?** From the **Screens** table in the Mobile App tab: every DocType screen with **Allow Create** is shown here with its name, icon, color and **Group**. Add or switch off a request there, and it changes in both places.

### HR can see anybody's page

The **Employee Page** button on the Employee, or **Another Employee** at the top of the page. An ordinary employee can't open somebody else's page.

**Note:** when an HR User is linked to an Employee record that has **Create User Permission** ticked, ERPNext limits them to their own record in the whole system, and so on this page. Remove their User Permission to let them see the others.

---

<a id="faq"></a>

## 16. Common problems

| Problem | Cause | Fix |
|---|---|---|
| No days posted at all | Settings in Preview, Enabled off, or scheduler stopped | Switch to Live, enable, start the scheduler or click Run Now |
| One employee gets nothing | Excluded, a manual allocation not yet accepted, or a Leave Policy allocation | Check the pre-flight list and Explain One Employee |
| Balance doubled | A Leave Policy or Earned Leave runs alongside the app | Cancel the policy allocation or turn off Earned Leave |
| Unpaid leave entered late | The month was already calculated | Fixed by the nightly recheck (last N months), or use Recalculate From Month |
| No ticket entitlement | No policy on the employee, due date before Generate From, or employee not Active | Set the policy, check Generate From, click Generate Entitlements Now |
| Entitlement without a price | No destination on the employee, or a missing fare | Complete destination and fares (the Cost Forecast report lists what is missing) |
| "There is no annual leave … covers the departure date" | The policy requires a leave and none covers the departure | Apply for the leave first, or HR sets a Leave Exception with a reason |
| "must be approved and submitted first" at approval | The leave is still waiting | Approve the leave, then the ticket |
| "already has ticket request" | Another request uses the same leave | One ticket per leave; cancel the wrong one |
| Salary in advance refused because of Payroll Settings | Payroll on attendance with unmarked days as Absent | Mark attendance, or set unmarked days to Present |
| Company payroll doesn't include an employee | The employee has an advance for that month | Intended, to avoid paying twice |
| Leave Liability card doesn't change at once | Refreshed every hour for speed | Open the report for the live figure |
| "Annual leave can start from …" | Minimum Service Before Annual Leave in the settings | Wait for the date, or an HR Manager saves it as an exception |
| "Set the Relieving Date … first" on a settlement | The settlement counts days up to the relieving date | Set the relieving date on the employee |
| "was paid in cash by …" on a leave | A leave settlement is submitted for the employee | Cancel the settlement if the leave must be taken, then make it again |
| The phone says "No active Employee record is linked to your user" | The user is not linked to an employee | Set the user in User ID on the Employee record |
| An employee does not see a screen on the phone | It is off in the Screens table, or for another role, or the employee may not read that document | Check the row, then Role Permissions Manager |
| A settlement's days look wrong | Leaves or unpaid days changed after it was saved | Save the draft again (it recalculates), or cancel and amend a submitted one |

> **Legal note:** the defaults (21 and 30 days, 5 years) follow Article 109 of the Saudi Labor Law; the leave settlement follows Article 111, and the Article 116 method its 20 days. The annual ticket is a contractual right under your contract or work regulations. Check with your legal adviser or regulations before going live.
