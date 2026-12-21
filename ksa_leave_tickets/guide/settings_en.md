# Settings Guide — KSA Leave & Tickets

This guide explains every setting in the app: what it means, the suggested value and when to change it. The same guide is inside the system on the **Settings Guide** page, with a button on KSA Leave Settings and on every Ticket Policy.

**Contents**

1. [Before you start: HRMS setup](#hrms)
2. [KSA Leave Settings](#leave-settings)
3. [Employee record](#employee)
4. [Ticket destinations](#destinations)
5. [KSA Ticket Policy](#ticket-policy)
6. [Ticket entitlement](#entitlement)
7. [Ticket request: from request to payment](#ticket-request)
8. [Salary in advance](#salary-advance)
9. [Dashboard and reports](#dashboard)
10. [Roles](#roles)
11. [ESS Hub mobile app](#mobile)
12. [Common problems](#faq)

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
| **Ignore First N Unpaid Days per Month** | Threshold method only: the first N unpaid days of a month are not counted |
| **Count Partially Paid Leave** | Partially paid leave reduces the accrual by its unpaid share. Half pay = half an unpaid day for each day |
| **Count Absent Attendance as Unpaid** | Submitted Attendance marked Absent counts as an unpaid day; Half Day without a leave type counts as half |

**The three methods:** April (30 days), 1.75 days a month, 10 unpaid days.

| Method | Calculation | Accrued |
|---|---|---|
| **Proportional** (suggested) | 1.75 × (30 − 10) ÷ 30 | **1.167** |
| **Whole Month Only** | The month is not fully unpaid, so nothing is deducted | **1.75** |
| **Threshold**, N = 5 | Only 10 − 5 = 5 days count: 1.75 × 25 ÷ 30 | **1.458** |

A month that is entirely unpaid gives **zero** with every method.

> Saudi law does not fix one method. Proportional is the most accurate and the easiest to explain. Use the one in your company's work regulations.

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

<a id="dashboard"></a>

## 9. Dashboard and reports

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
| **KSA Leave Liability** | Value of leave balances (daily wage = monthly ÷ 30) | Balance, liability, employees without a wage |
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

## 10. Roles

| Role | Can |
|---|---|
| **HR Manager** | All settings and policies, approve and reject tickets, salary in advance, exceptions |
| **HR User** | Read settings and policies, create requests and destinations, set an exception. Can't approve |
| **Employee** | Create own ticket requests and send them for approval; see own entitlements and accrual log |

**Finance:** the reports read HRMS records (Leave Allocation, Salary Slip) and ticket requests, and the Accounts Manager role alone has no access to them in HRMS. If an accountant needs the cost and liability reports, give them the **HR User** role, or add **Read** and **Report** permission on those DocTypes in **Role Permissions Manager**.

---

<a id="mobile"></a>

## 11. ESS Hub mobile app

With ESS Hub installed, employees can on their phone:

- See their leave balance and monthly accrual log.
- Apply for annual leave.
- Request a ticket with only a departure date; the server picks the entitlement, destination and leave.
- Follow the request's status.

---

<a id="faq"></a>

## 12. Common problems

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

> **Legal note:** the defaults (21 and 30 days, 5 years) follow Article 109 of the Saudi Labor Law. The annual ticket is a contractual right under your contract or work regulations. Check with your legal adviser or regulations before going live.
