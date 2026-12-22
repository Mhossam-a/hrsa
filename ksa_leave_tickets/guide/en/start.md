# Start here

**In short**

- **All settings are on one screen:** **KSA HR Settings**. The values you find there are those of the Saudi Labor Law, and you can change every one.
- **Your day starts from** **People Board**: who is on leave, which Iqama ends soon, the social insurance of the month, and the tickets.
- **The details of each employee** are on their record, in the **Saudi HR** tab.
- **Each tab above is one topic:** the short version first, the details below it. Click a heading to open it.

## Where the screens are

- **ERPNext 16:** open **Frappe HR**; **KSA HR** is the last icon in the side bar.
- **ERPNext 15:** in the side menu open the arrow next to **HR**; **KSA HR** is under it.

| In the menu | What is in it | When to open it |
|---|---|---|
| **People Board** | A live board: leave, Iqamas, insurance and tickets | Every day |
| **Contracts** | Employment contract, and the contracts report | A new employee, a renewal, or new terms |
| **Leave and Tickets** | Leave application, ticket request, salary in advance | Every day |
| **Residency and Insurance** | Document renewal, residency report, insurance report | Every month, and after an alert |
| **End of Service** | Monthly provision, award, leave settlement | Every month, and when somebody leaves |
| **Setup** | All settings on one screen, and this guide | The first time, and when a rule changes |
| **Rules and Lists** (folded) | Gratuity rule, leave categories, ticket policies, destinations | The first time |
| **Automatic Records** (folded) | Records the system makes by itself | Only to check |
| **Reports** (folded) | All reports | |

## The first time: steps in order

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
| 9 | Nationality group and expiry dates of each employee, and the basic and housing components | Employee, and KSA HR Settings, Insurance and Residency tab |
| 10 | The Saudi Gratuity Rule and the provision accounts | KSA HR Settings, End of Service tab |
| 11 | Check the screens shown on phones and send employees the link | KSA HR Settings, Mobile App tab |
| 12 | Make sure the scheduler is running | System Settings / bench |

<a id="settings"></a>

## The settings screen, tab by tab

| Tab | What is in it | Explained in |
|---|---|---|
| **Annual Leave** | Turning the accrual on, days a year, and leave categories | [Annual leave](leave.md#leave-settings) |
| **Unpaid Leave** | What unpaid leave changes | [Unpaid leave](leave.md#unpaid) |
| **Salary** | The wage, the days of a month, and salary before a leave | [Salary](salary.md#wage) |
| **Travel Tickets** | Ticket policies | [Tickets](tickets.md#ticket-policy) |
| **Contracts** | The alert before a contract or probation ends | [Contracts](contract.md#contract) |
| **Insurance and Residency** | GOSI rates, and the alerts before Iqamas end | [Insurance](insurance.md#insurance), [Iqamas](residency.md#residency) |
| **End of Service** | The award, the provision and the accounts | [End of service](leaving.md#eosb) |
| **My Page** | The employee's page | [My Page](pages.md#my-page) |
| **Mobile App** | The app's link, look and screens | [Mobile](pages.md#mobile) |
| **Labor Law Check** | Your values compared with the law | [Comparison](leave.md#law) |
| **Advanced** | What seldom changes | |

**HR Manager** edits every tab. **Accounts Manager** edits only **End of Service**.

<a id="employee"></a>

## The employee record: Saudi HR tab

All the app needs to know about an employee is in one tab:

| Section | What you enter |
|---|---|
| **Nationality and Documents** | Nationality group, ID or Iqama number, and expiry dates ([Iqamas](residency.md#residency)) |
| **Social Insurance (GOSI)** | Subscriber number, and exceptions if any ([Insurance](insurance.md#insurance)) |
| **KSA Leave** | Leave category, and the service start if it is another date ([Leave](leave.md#employee-leave)) |
| **KSA Travel Tickets** | Policy, destination and family members ([Tickets](tickets.md#employee-tickets)) |

A new employee? The [contract](contract.md#contract) fills most of it at once.

<a id="hrms"></a>

## Before you start: HRMS setup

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
