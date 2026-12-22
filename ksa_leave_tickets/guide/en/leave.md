# Annual leave

**In short**

- The system adds each employee's leave days **every month by itself**: 21 days a year, and 30 after 5 years.
- Start in **Preview**: it calculates and shows you without touching a balance. Check it, then switch to **Live**.
- A person or a group with another contract? Give them a **leave category** and leave the general numbers alone.
- Unpaid leave lowers the accrual after its first 20 days (Article 116). You can change that.

<a id="leave-settings"></a>

## Turning the accrual on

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

## Days per Year (Labor Law Article 109)

| Field | Default | Meaning |
|---|---|---|
| **Days per Year Before Threshold** | 21 | 21 ÷ 12 = **1.75** days a month |
| **Days per Year After Threshold** | 30 | 30 ÷ 12 = **2.5** days a month |
| **Threshold (Years of Service)** | 5 | The higher rate starts on the exact anniversary day, not at the start of the month |

**Example:** an employee completes 5 years on 10-07-2026. July has 31 days: 9 days at 1.75 and 22 days at 2.5.
9 × 1.75 ÷ 31 + 22 × 2.5 ÷ 31 = **2.282** days.

Years of service count from **KSA Service Start Date** on the employee, or the **Date of Joining** when it is empty.

These numbers are the **default** for everyone. For a group whose contract differs (for example 30 days from the first year), create a **leave category** (next section) instead of changing them here.

## Minimum service before annual leave

| Field | Meaning | Default |
|---|---|---|
| **Minimum Service Before Annual Leave (Months)** | An annual leave can start only after this many months from the **KSA Service Start Date** (or the Date of Joining). 0 = no limit | 0 |

- **Example:** joined 15-03-2026 and the setting is 3. A leave starting on 10-06-2026 is refused with the message "Annual leave can start from 15-06-2026"; a leave from 15-06-2026 is accepted.
- The rule applies to the annual leave type only, and also to requests from the mobile app.
- **HR Manager** (and System Manager) gets a warning instead of an error, for an agreed exception. The approver can then approve it even without the HR Manager role. Changing the start date checks the rule again.
- It works even when the accrual is off. Days still accrue from the first month; only **using** them waits.

<a id="categories"></a>

## Annual leave categories (KSA Leave Category)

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

<a id="unpaid"></a>

## Unpaid leave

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

<a id="employee-leave"></a>

## Leave on the employee record

| Field | Meaning |
|---|---|
| **Exclude from KSA Leave Accrual** | No accrual from the app, for example the employee gets leave from a Leave Policy or has a different contract |
| **KSA Service Start Date** | Start of service for the 5-year count when it differs from the joining date (for example recognised prior service). Empty = Date of Joining |
| **Annual Leave Category** | The employee's categories with their dates (category, From Date, Reason). Empty = the settings' days. See [Annual leave categories](#categories) |

**Leave Application** gets a **Pay My Salary in Advance** tick the employee can set; HR sees it as a note on the leave.

**Leave Allocation**: allocations the app creates are marked **Managed by KSA Accrual**. Don't edit New Leaves Allocated by hand unless you mean to add or remove days.

## Advanced tab: monthly run

| Field | Meaning | Suggested |
|---|---|---|
| **Recheck Last N Months** | Every night the last N completed months are recalculated; any difference is posted as a **Correction**. This catches unpaid leave entered late or a changed joining date. 0 to 24 | 3 |
| **Last Run On / Last Run Summary** | The last run and its result (read only) | |

**When are days posted?** A month is calculated after it ends: December's days are posted on the night of 1 January. Each run covers every completed month since Accrue From Month that was never posted, plus the last N months for rechecking.

## Buttons on the settings form

| Button | What it does |
|---|---|
| **Run Now** | Runs the calculation now in the background instead of waiting for the night (Preview calculates only, Live posts) |
| **Recalculate From Month** | Recalculates every month from the one you choose; differences are posted as corrections. Use it after a big back-dated change |
| **Explain One Employee** | For one employee: every month, the days, unpaid leave, the rate and what was posted |
| **Accrual Log** | Every calculation (Preview, Posted, Skipped or Reversed) |
| **Accrual Statement** | The accrual statement report |
| **Settings Guide** | This guide |

## Pre-flight checks

Under the settings, a check lists anything that could go wrong:

- **Errors** (must be fixed before Live): the leave type is missing, Earned, unpaid or compensatory; Accrue From Month is empty; Allocation Period is Leave Period but no Leave Period is active.
- **Warnings**: allocations from a Leave Policy (skipped), manual allocations waiting for your approval, no leave type marked Is LWP, or a maximum allocation below 30.
- **Info**: the balance is not carried forward, negative balance is allowed, what payroll is based on.
- **Allocations table**: every allocation of this type from the start month, marked Leave Policy (skipped), Manual or KSA accrual.

You can't switch to **Live** while there are errors; the message says what is missing.

**Changing the leave type after Live** is refused once days were posted to the old type, so the balance is not split in two. Cancel those allocations first, or keep the type.

<a id="law"></a>

## Labor Law Check tab

A table shows each rule (annual leave, unpaid leave, the daily wage, the end of service award and resignation): your value, the law's value and the result:

| Result | Meaning |
|---|---|
| **As in the law** (green) | The same as the law |
| **Better for the employee** (blue) | Gives the employee more than the law, which is allowed |
| **Less than the law** (orange) | Below the law; review it with your legal adviser |

**Use the Labor Law Values** puts the Saudi values back (21 / 30 / 5 years, Article 116 with 20 days for the leave and the end of service, a 30-day month). Nothing is kept until you save. The award row is read from the **Gratuity Rule** and the resignation row from [the reasons and shares](leaving.md#leaving); the button leaves both alone. The table only compares; it doesn't block any value.
