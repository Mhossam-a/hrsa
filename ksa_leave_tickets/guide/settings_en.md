# Settings Guide — KSA Leave & Tickets

This guide explains every setting in the app: what it means, the suggested value and when to change it. The same guide is inside the system on the **Settings Guide** page, with a button on KSA Leave Settings and on every Ticket Policy.

**Contents**

- [Quick map: settings and salary](#flow-chart)
1. [Before you start: HRMS setup](#hrms)
2. [KSA Leave Settings](#leave-settings)
3. [Employee record](#employee)
    - [Nationality, GOSI and salary](#nationality-gosi)
4. [Ticket destinations](#destinations)
5. [KSA Ticket Policy](#ticket-policy)
6. [Ticket entitlement](#entitlement)
7. [Ticket request: from request to payment](#ticket-request)
8. [Salary in advance](#salary-advance)
9. [End of service: leave settlement](#end-of-service)
    - [Final return ticket (Article 40)](#return-ticket)
10. [Dashboard and reports](#dashboard)
    - [Employee leave balance report](#employee-balance-report)
11. [Roles](#roles)
12. [ESS Hub mobile app](#mobile)
13. [Common problems](#faq)

**First-time setup order (checklist):**

| # | Step | Where |
|---|---|---|
| 1 | Annual leave type and unpaid leave type | Leave Type |
| 2 | Monthly salary structure assigned to employees | Salary Structure / Assignment |
| 3 | Leave settings in **Preview** mode | KSA Leave Settings |
| 4 | Opening balances (if any) | Leave Allocation |
| 5 | Review the pre-flight list and the accrual statement, then switch to **Live** | KSA Leave Settings |
| 6 | Destinations | KSA Ticket Destination |
| 7 | Ticket policy and fares | KSA Ticket Policy |
| 8 | Policy, destination and dependents on each employee | Employee |
| 9 | Make sure the scheduler is running | System Settings / bench |

---

<a id="hrms"></a>

<a id="flow-chart"></a>

## Quick map: from settings to balance, and from salary to net pay

### 1) Settings and balance (every month)

```
Start of month
   │
   ▼
[Entitlement]  annual leave days by years of service (Article 109)
   │
   ▼
[Unpaid Leave]  how many unpaid days did the employee take this month?
   ├── at or below the limit ──► normal accrual
   └── above the limit ────────► (Stop Above Threshold) the whole month stops, no accrual
   │
   ▼
[Accrual]  monthly accrual = the month's days after the stop rule
   │
   ▼
[Schedule]  posted monthly: Leave Allocation + Leave Ledger Entry
   │
   ▼
[Using Leave]  employee takes leave ──► balance goes down
   │
   ▼
[End of Service]  at exit: settle the remaining balance (Article 111)
```

### 2) Salary: GOSI deduction every month (the order)

The app **does not calculate GOSI itself**. HRMS does the deduction from the Salary Structure components, in this order each month:

```
1. Salary Structure
      Earnings: Basic, Housing, Transport ... (each a fixed amount or a formula)
   │
   ▼
2. Salary Slip (the month)
      formulas use the employee's current data, including nationality
   │
   ▼
3. Gross Pay = sum of Earnings
   │
   ▼
4. Deductions
      ├── Employee GOSI: Saudis only, a percentage of the insurable wage
      └── other deductions (advances, absence...)
   │
   ▼
5. Net Pay = Gross − Deductions   ◄── the amount paid to the employee
   │
   ▼
6. Employer contribution (not deducted from the employee)
      recorded as a company expense; the accountant decides how to book it
```

**Timing:** the deduction is calculated when the month's salary slips are created (after the month ends), not on the 1st. The contributions are then paid to GOSI by the deadline it sets. The base is the month's own salary.

**Example (illustrative numbers):** Basic 5,000 + Housing 2,000 = insurable wage 7,000.
- Saudi employee deduction = 7,000 × 9.75% = **682.50** (taken from net pay).
- Employer contribution for a Saudi = 7,000 × 11.75% = **822.50** (company cost).
- Non-Saudi employee: no deduction from the employee; the company pays occupational hazards only.

> **Note:** these rates follow the rules as commonly published, and the cap on the insurable wage changes over time. Confirm with the General Organization for Social Insurance (GOSI) before relying on them.

**How to set it up in HRMS:**
- **Clearest:** two structures, one for Saudis and one for non-Saudis, each with its own components.
- **Or one structure:** a GOSI component with a condition such as `ksa_nationality == "Saudi Arabia"`. The formula can read the employee's nationality directly.

---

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

## 2. KSA Leave Settings

### Accrual

| Field | Meaning | Suggested |
|---|---|---|
| **Enabled** | Runs the monthly accrual. When off, the nightly job does nothing | On |
| **Mode** | **Preview** only calculates and writes the accrual log; balances are not touched. **Live** posts the days to Leave Allocations | Start in Preview, review, then Live |
| **Annual Leave Type** | The leave type that receives the days. A normal type (not Earned, not unpaid, not compensatory) | "Annual Leave" |
| **Company** | Whose employees accrue. Empty = every company | Your company |
| **Accrue From Month** | First month to calculate, saved as its first day. Any balance before it must come from an opening (manual) Leave Allocation | The month you start |
| **Allocation Period** | Period of the Leave Allocations the app creates. **Calendar Year** = 1 Jan to 31 Dec. **Leave Period** follows the active HRMS Leave Period | Calendar Year |
| **Add accrual to existing manual allocations** | Manual allocations (such as opening balances) get the monthly accrual only when this is ticked. Tick it after checking they hold only opening balances | Tick after review |

**Opening balance example:** you start in January 2027 and an employee has 12.5 days left from 2026.

1. Make a manual **Leave Allocation** for the annual leave type, 01-01-2027 to 31-12-2027, 12.5 days, and submit it.
2. In the settings: Accrue From Month = 01-01-2027, and tick **Add accrual to existing manual allocations**.
3. Every month 1.75 (or 2.5) days are added to that allocation.

### Entitlement (Labor Law Article 109)

| Field | Default | Meaning |
|---|---|---|
| **Days per Year Before Threshold** | 21 | 21 ÷ 12 = **1.75** days a month |
| **Days per Year After Threshold** | 30 | 30 ÷ 12 = **2.5** days a month |
| **Threshold (Years of Service)** | 5 | The higher rate starts on the exact anniversary day, not at the start of the month |

**Example:** an employee completes 5 years on 10-07-2026. July has 31 days: 9 days at 1.75 and 22 days at 2.5.
9 × 1.75 ÷ 31 + 22 × 2.5 ÷ 31 = **2.282** days.

Years of service count from **KSA Service Start Date** on the employee, or the **Date of Joining** when it is empty.

### Unpaid Leave

| Field | Meaning |
|---|---|
| **Unpaid Days Method** | How unpaid leave reduces the accrual (examples below) |
| **Ignore First N Unpaid Days per Month** | Threshold and Stop Above Threshold. Threshold: the first N unpaid days of a month are not counted. Stop Above Threshold: up to N unpaid days change nothing; more than N and the whole month accrues nothing |
| **Days of Each Unpaid Leave That Still Accrue** | Article 116 method only (default 20): the first N days of each unpaid leave still accrue |
| **Count Partially Paid Leave** | Partially paid leave reduces the accrual by its unpaid share. Half pay = half an unpaid day for each day |
| **Count Absent Attendance as Unpaid** | Submitted Attendance marked Absent counts as an unpaid day; Half Day without a leave type counts as half |

**The four methods:** April (30 days), 1.75 days a month, one unpaid leave of 10 days.

| Method | Calculation | Accrued |
|---|---|---|
| **Proportional** (suggested) | 1.75 × (30 − 10) ÷ 30 | **1.167** |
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

> Saudi law does not fix one method. Proportional is the most accurate and the easiest to explain. Use the one in your company's work regulations.

### Using Annual Leave

| Field | Meaning | Default |
|---|---|---|
| **Minimum Service Before Annual Leave (Months)** | An annual leave can start only after this many months from the **KSA Service Start Date** (or the Date of Joining). 0 = no limit | 0 |

- **Example:** joined 15-03-2026 and the setting is 3. A leave starting on 10-06-2026 is refused with the message "Annual leave can start from 15-06-2026"; a leave from 15-06-2026 is accepted.
- The rule applies to the annual leave type only, and also to requests from the ESS Hub mobile app.
- **HR Manager** (and System Manager) gets a warning instead of an error, for an agreed exception. The approver can then approve it even without the HR Manager role. Changing the start date checks the rule again.
- It works even when the accrual is off. Days still accrue from the first month; only **using** them waits.

### End of Service (Labor Law Article 111)

| Field | Meaning |
|---|---|
| **Leave Payout Salary Component** | An **Earning** (for example "Leave Encashment"). KSA Leave Settlement pays the unused balance with it as an Additional Salary |
| **Settlement Wage Basis** | Where each settlement takes the monthly wage from: Salary Structure Assignment Base, Last Salary Slip Gross, or Manual. It can be changed on each settlement |

How the settlement works is in [section 9](#end-of-service).

### Schedule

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

<a id="employee"></a>

## 3. Employee record

The app adds two sections to Employee.

**KSA Leave**

| Field | Meaning |
|---|---|
| **Exclude from KSA Leave Accrual** | No accrual from the app, for example the employee gets leave from a Leave Policy or has a different contract |
| **KSA Service Start Date** | Start of service for the 5-year count when it differs from the joining date (for example recognised prior service). Empty = Date of Joining |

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

<a id="nationality-gosi"></a>

### Nationality, social insurance (GOSI) and salary

**Nationality** on the employee record: a link to the Country list. If it is **Saudi Arabia**, the employee is Saudi; any other country means non-Saudi. It is used for:
- **Return ticket (Article 40):** applies to non-Saudis only. A Saudi gets "No Ticket".
- **Employee leave balance report:** the residence status (Saudis are not counted).
- **Salary formulas:** a component can use a condition such as `ksa_nationality == "Saudi Arabia"`.

**See the deduction map above** for the full order.

**Salary Structure Assignment** fields:

| Field | Meaning |
|---|---|
| Employee, Employee Name, Department, Designation, Grade | Employee details (fetched from the record) |
| Salary Structure | The structure the employee is on |
| From Date | Start date of this structure for the employee |
| Company, Currency | Fetched from the structure |
| Base | Basic salary. Fetched from the Grade if it has one, or typed |
| Variable | Variable pay, when the structure allows it |
| Income Tax Slab, Tax Deducted Till Date, Taxable Earnings Till Date | Tax figures (if the company computes them) |
| Payroll Payable Account, Payroll Cost Centers | Accounts and cost centers |
| Leave Encashment Amount Per Day | Daily pay for leave encashment, when the structure sets it |

**Important:** the Assignment does **not store component amounts** (such as housing or transport). Those live on the **Salary Structure**, as a fixed amount or a formula (for example `base * 0.25`). The formula is evaluated when the salary slip is created, not when the assignment is saved.

---

<a id="destinations"></a>
## 4. Ticket destinations (KSA Ticket Destination)

| Field | Meaning |
|---|---|
| **Destination** | Name, for example "Cairo" or "Amman" |
| **Country** | Optional |
| **Airport Code** | For example CAI (optional, for reference) |
| **Disabled** | Stop using it without deleting |

The destination goes on the employee; its price goes in the policy's fares table.

---

<a id="ticket-policy"></a>

## 5. KSA Ticket Policy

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

## 6. Ticket entitlement (KSA Ticket Entitlement)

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

## 7. Ticket request: from request to payment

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

## 8. Salary in advance (KSA Leave Salary Advance)

**Steps:**

1. Open the Leave Application. It must be **Approved** and submitted.
2. Click **Pay Salary in Advance** and pick the month.
3. A **Payroll Entry** is made for this employee only, for the whole month.
4. In the Payroll Entry: **Create Salary Slips**, then **Submit Salary Slip**.
5. The advance status follows by itself: Payroll Entry Created, then Salary Slip Created, then Salary Slip Submitted.

| Field | Meaning |
|---|---|
| **Salary Month** | Any day of the month; the whole month is paid (saved as its first day) |
| **Payroll Posting Date** | Posting date |
| **Payment Account** | Bank or cash account (optional, for the bank entry later) |

**Double-payment guards:**

- The company's regular payroll for that month skips this employee automatically.
- Refused if a salary slip already covers the month, or another advance exists.
- Refused if the month is outside the leave, the leave is unpaid, or the employee is not active or leaves before that month.
- Can't be cancelled after the Payroll Entry made salary slips. Cancel the Payroll Entry first.

---

<a id="end-of-service"></a>

## 9. End of service: leave settlement (KSA Leave Settlement)

Article 109 doesn't allow paying cash instead of leave while the employee is working. **Article 111** says that when the service ends, the employee is paid the wage of the leave days earned and not used, including the share of the last year. The settlement does exactly that, and nothing else (the end-of-service award is separate).

**Steps:**

1. Set the **Relieving Date** on the employee record.
2. On the employee record, click **Leave Settlement** (HR Manager). It opens the existing settlement, or a new one.
3. Save: the days and the amount are calculated, with the explanation in **How the Days Were Calculated**.
4. Submit: an **Additional Salary** is created and submitted with the amount, so it is paid with the last salary slip.

**Days to pay** = the HRMS **balance on the relieving date** + the **accrual not yet posted** up to that date.

- The monthly run posts a month after it ends, so the last month (and any month not posted yet) is calculated here, with the same rules (unpaid leave, Article 116, the 5-year rate). Nothing is posted by the settlement; the nightly run still posts the last month later, so the accrual log stays complete.
- In **Preview** mode, or for an employee excluded from the accrual, only the HRMS balance is used.
- If no allocation covers the relieving date yet (for example early next year), the balance at the end of the last allocation is used, and the explanation says so.

**Settlement Amount** = days × daily wage, where daily wage = monthly wage ÷ 30.

| Field | Meaning |
|---|---|
| **Wage Basis** | Salary Structure Assignment Base, Last Salary Slip Gross, or **Manual** (enter the actual wage: basic plus fixed allowances, as in your contract) |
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

<a id="return-ticket"></a>

### Final return ticket (KSA Return Ticket Decision)

Labor Law Article 40: the employer pays the employee's return ticket when the relationship ends. The employee pays it only when found unfit for the work, or when leaving without a legitimate reason. The law doesn't define a legitimate reason, so each decision carries an HR note.

**Leaving reasons (KSA Ticket Leaving Reason)**

| Field | Meaning |
|---|---|
| Reason | The name, for example "Resignation" |
| Initiated By | Who ended the service: Employee, Employer or Contract End |
| Legitimate Reason | Default for "legitimate reason". Only matters when the employee left |
| Labor Law Reference | The article, for reference |

Five reasons are created while the list is empty: End of Contract, Termination by Employer, Dismissal (Article 80), Resignation, and Resignation for Employer Breach (Article 81, legitimate). They are a starting point; edit or delete them.

**The decision**

1. Set the employee's **Relieving Date** and click **Return Ticket Decision**.
2. Pick the **Leaving Reason**. **Legitimate Reason** is filled from it; change it for this case if needed.
3. **Unfit for Work**: the employee was found unfit for the work.
4. **Leaving the Kingdom**: clear it if the employee stays (for example moves to another employer).
5. Write the **HR Note** (required) and save.

| Case | Ticket paid by |
|---|---|
| Not leaving the Kingdom | No ticket |
| Unfit for the work | Employee |
| The employee left without a legitimate reason | Employee |
| Any other case | Company |

When the company pays, the fare comes from the **Ticket Policy** and the employee's destination, for the employee only. Tick **Include Dependents** when the contract covers the family's return. No entitlement or leave is needed. After submit, record the booking number and actual cost: the status becomes **Issued**. One decision per employee.

---

<a id="employee-balance-report"></a>

### Employee leave balance report (KSA Employee Leave Balance)

One row per active employee:
- **Annual Leave Balance:** the current HRMS balance as of the date you pick (As On).
- **Accrued This Year:** days the monthly accrual added this year (posted months only).
- **Unpaid Days This Year:** unpaid leave days this year.
- **Last Accrued Month:** the last month that was posted.
- **Residence Expiry and Residence:** the expiry date and its status (valid, expiring within 60 days, or expired). Saudis are not counted.

Filters: company, employee, and As On. The cards above summarise employees, balance, unpaid days, and residences expiring or expired.

<a id="dashboard"></a>

## 10. Dashboard and reports

### Number cards on the workspace

| Card | Shows | Source |
|---|---|---|
| Leave Accrued This Year (Days) | Days posted this year | Accrual log (Posted) |
| Leave Liability | Value of leave balances for your company (refreshed every hour). HR Manager only because it uses salaries; other roles see N/A | Leave Liability report |
| Ticket Cost This Year | Fares of approved tickets this year | Ticket requests Approved or Issued |
| Salary Paid in Advance This Year | Net pay paid in advance | Salary advances (Salary Slip Submitted) |
| Available Ticket Entitlements | Entitlements ready to request | Entitlements |
| Ticket Entitlements Expiring in 60 Days | Entitlements about to expire; remind the employees | Entitlements |
| Ticket Requests Pending Approval | Waiting for HR | Requests |
| Ticket Requests Needing Attention | Requests with a problem (reasons below) | Ticket Register |

Clicking a card opens the list or report with the same filter.

### Charts

Monthly Leave Accrual, Ticket Cost by Month, Ticket Requests by Status, Ticket Cost Forecast. The **KSA Leave & Tickets** dashboard also has Unpaid Days by Month, Ticket Entitlements by Status and Leave Liability by Department.

### The nine reports

Each report has summary numbers on top and a chart.

| Report | Answers | Summary |
|---|---|---|
| **KSA Leave Accrual Statement** | What each employee accrued each month, and why | Employees, entitlement, posted, not posted, unpaid days |
| **KSA Leave Balance Reconciliation** | Does the log match the Leave Allocations? | Allocations, need checking, balance |
| **KSA Unpaid Leave Impact** | Days lost to unpaid leave | Unpaid days, days not accrued |
| **KSA Leave Liability** | Value of leave balances (daily wage = monthly ÷ 30). Employees with a submitted leave settlement are left out | Balance, liability, employees without a wage |
| **KSA Service Milestones** | Who reaches 5 years soon (rate change) | Reached, coming up, extra days a year |
| **KSA Ticket Register** | Every ticket request with its leave, booking and cost | Requests, pending, approved fares, cash, actual cost, needs attention |
| **KSA Ticket Entitlements** | Entitlements, status and days left | Available, requested, used, expired, expiring in 30 days |
| **KSA Ticket Cost Forecast** | Expected ticket cost up to a date | Cost, open entitlements, will fall due, missing fare or destination |
| **KSA Leave Salary Advance Register** | Every advance, checked for double payment | Count, paid, waiting for payroll, need checking |

**Ticket Register — "Needs Attention" appears when:**

- An exception has no reason.
- No leave is linked and the policy requires one.
- The linked leave was cancelled, rejected or deleted.
- The request is waiting for the leave's approval.
- An approved Company Booking's departure date has passed with no booking number.
- The actual cost is above the fare.

---

<a id="roles"></a>

## 11. Roles

| Role | Can |
|---|---|
| **HR Manager** | All settings and policies, approve and reject tickets, salary in advance, leave settlements, exceptions (including the minimum service) |
| **HR User** | Read settings, policies and leave settlements, create requests and destinations, set an exception. Can't approve |
| **Employee** | Create own ticket requests and send them for approval; see own entitlements and accrual log |

**Finance:** the reports read HRMS records (Leave Allocation, Salary Slip) and ticket requests, and the Accounts Manager role alone has no access to them in HRMS. If an accountant needs the cost and liability reports, give them the **HR User** role, or add **Read** and **Report** permission on those DocTypes in **Role Permissions Manager**.

---

<a id="mobile"></a>

## 12. ESS Hub mobile app

With ESS Hub installed, employees can on their phone:

- See their leave balance and monthly accrual log.
- Apply for annual leave.
- Request a ticket with only a departure date; the server picks the entitlement, destination and leave.
- Follow the request's status.

---

<a id="faq"></a>

## 13. Common problems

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
| A settlement's days look wrong | Leaves or unpaid days changed after it was saved | Save the draft again (it recalculates), or cancel and amend a submitted one |

> **Legal note:** the defaults (21 and 30 days, 5 years) follow Article 109 of the Saudi Labor Law; the leave settlement follows Article 111, and the Article 116 method its 20 days. The annual ticket is a contractual right under your contract or work regulations. Check with your legal adviser or regulations before going live.
