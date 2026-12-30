# Start here

**In short**

- **All settings are on one screen:** **KSA HR Settings**. The values you find there are those of the Saudi Labor Law, and you can change every one.
- **How does it all work?** The first tab of the settings has [a flow chart](#flow-chart) with your own numbers, and it says what is missing.
- **Your day starts from** **People Board**: who is on leave, which Iqama ends soon, the social insurance of the month, and the tickets.
- **The details of each employee** are on their record, in the **Saudi HR** tab.
- **Each tab above is one topic:** the short version first, the details below it. Click a heading to open it.

## The first time: start with these only

Leave works after these four steps. Everything else stands on its own and can wait.

1. **The annual leave type:** make sure **Is Earned Leave** is off ([why](#hrms)).
2. **Turn it on:** [4 steps on the settings screen](leave.md#leave-settings), and leave it on **Preview**.
3. **Categories:** if [some people get 21 days and others 30](leave.md#categories).
4. **Check the numbers, then switch to Live.**

**After that, each subject when you need it:**

| You want | What you do | Explained in |
|---|---|---|
| Sick leave, marriage, bereavement and the other leaves of the law | One click in the settings, then the contract | [Sick leave and the others](sick.md#other-leaves) |
| A contract for each employee with salary, leaves, tickets and shift | Employment contract | [Contracts](contract.md#contract) |
| A job offer for a candidate, and a printed contract to sign | The company details, once, on the **Contracts** tab | [Printing and job offers](print.md#print-contract) |
| Travel tickets | Destinations, then the ticket policy and fares | [Tickets](tickets.md#ticket-policy) |
| Salary before a leave | A monthly salary structure for each employee | [Salary](salary.md#wage) |
| An alert before an Iqama ends | Expiry dates on each employee | [Iqamas](residency.md#residency) |
| Social insurance | The nationality of each employee, and the basic and housing components | [Insurance](insurance.md#insurance) |
| End-of-service award | The Saudi Gratuity Rule and the provision accounts | [End of service](leaving.md#eosb) |
| The mobile app | Check the screens and send employees the link | [Mobile](pages.md#mobile) |

## Where the screens are

- **ERPNext 16:** open **Frappe HR**; **KSA HR** is the last icon in the side bar.
- **ERPNext 15:** in the side menu open the arrow next to **HR**; **KSA HR** is under it.

| In the menu | What is in it | When to open it |
|---|---|---|
| **People Board** | A live board: leave, Iqamas, insurance and tickets | Every day |
| **Contracts** | Job offer, employment contract, and the contracts report | A new employee, a renewal, or new terms |
| **Leave and Tickets** | Leave application, ticket request, salary in advance | Every day |
| **Residency and Insurance** | Document renewal, residency report, insurance report | Every month, and after an alert |
| **End of Service** | Monthly provision, award, leave settlement | Every month, and when somebody leaves |
| **Setup** | All settings on one screen, and this guide | The first time, and when a rule changes |
| **Rules and Lists** (folded) | Gratuity rule, leave categories, ticket policies, destinations | The first time |
| **Automatic Records** (folded) | Records the system makes by itself | Only to check |
| **Reports** (folded) | All reports | |

<a id="flow-chart"></a>

## The flow chart: how everything works together

The first tab of **KSA HR Settings** is **Flow Chart**. It draws how the system works for you, from the employment contract to the balance, the salary, the tickets and the end of service.

1. **Choose the path** you want to understand: **Annual Leave**, **Sick and Other Leaves**, **Salary and GOSI**, **Travel Tickets**, **End of Service** or **Alerts**.
2. **Follow the arrows.** A rectangle is a step and a diamond is a question. Each answer (yes or no) has its own way, and the two meet again in the next step.
3. **Press any box** to open its field or its screen.
4. **Orange means missing**, such as an account nobody chose or employees without a salary. Press it to go where you complete it.

The numbers in the drawing are **your saved settings** (days a year, GOSI rates, alert days). Change a setting and save, and the drawing changes with it. Under each path a button opens its explanation here.

<a id="settings"></a>

## The settings screen, tab by tab

The screen opens with the **basic settings**. The **Unpaid Leave** and **Advanced** tabs and the other fields appear when you press **Show All Settings**; they follow the Labor Law or a usual value.

| Tab | What is in it | Explained in |
|---|---|---|
| **Flow Chart** | A drawing of how the system works with your numbers, and what is missing | [Explained](#flow-chart) |
| **Annual Leave** | Turning the accrual on, days a year, and leave categories | [Annual leave](leave.md#leave-settings) |
| **Other Leaves** | Sick leave, marriage, bereavement, Hajj and the rest, and their policies for the contracts | [Sick leave and the others](sick.md#other-leaves) |
| **Unpaid Leave** | What unpaid leave changes | [Unpaid leave](leave.md#unpaid) |
| **Salary** | The wage, the days of a month, and salary before a leave | [Salary](salary.md#wage) |
| **Travel Tickets** | Ticket policies | [Tickets](tickets.md#ticket-policy) |
| **Contracts** | The alert before a contract or probation ends, and the company and the terms on the paper | [Contracts](contract.md#contract), [Printing](print.md#company-details) |
| **Insurance and Residency** | GOSI rates, and the alerts before Iqamas end | [Insurance](insurance.md#insurance), [Iqamas](residency.md#residency) |
| **Email** | The email account the alerts are sent from | [Email](#email) |
| **End of Service** | The award, the provision and the accounts | [End of service](leaving.md#eosb) |
| **My Page** | The employee's page | [My Page](pages.md#my-page) |
| **Mobile App** | The app's link, look and screens | [Mobile](pages.md#mobile) |
| **Labor Law Check** | Your values compared with the law | [Comparison](leave.md#law) |
| **Advanced** | What seldom changes | |

**HR Manager** edits every tab. **Accounts Manager** edits only **End of Service**.

<a id="email"></a>

## The email account that sends the alerts

**KSA HR Settings**, **Email** tab:

1. If no account sends email yet, press **Add an Email Account**: enter the address and password and tick **Enable Outgoing**. Only a **System Manager** can do this, and the password is kept there, not on our screen. Gmail and Microsoft usually need an **App Password** instead of the normal one.
2. Choose the account in **Send From**. **Empty** means the site's default outgoing account. You can change it at any time.
3. Tick what should also arrive by email: **Contracts and Probations**, and **Residency and Documents**.
4. Save, and press **Send Me a Test Email**. If something is wrong, you see the answer of the mail server itself.

The name the reader sees is the **name of the account** (for example "HR – your company"). The alerts go to every **HR Manager**, and the tab lists them. The alert inside the system always arrives, even when email stops.

<a id="employee"></a>

## The employee record: Saudi HR tab

All the app needs to know about an employee is in one tab:

| Section | What you enter |
|---|---|
| **Nationality and Documents** | Nationality and its group, ID or Iqama number, and expiry dates ([Iqamas](residency.md#residency)) |
| **Printed Contract** | The name in the other language, and the short national address ([Printing](print.md#print-contract)) |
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
- **Sick leave needs no partially paid type:** it is an ordinary type, and the app works out the pay of its days on the slip ([how](sick.md#sick-pay)).
- Another leave at half pay? Make a type with **Is Partially Paid Leave** and **Fraction of Daily Salary per Leave**, and tick **Count Partially Paid Leave** in the app settings if it should reduce the accrual. **Careful on HRMS 15:** with **Payroll Based On** = **Attendance** such a type is deducted wrongly (a leave at 75% loses 75% and not 25%). With **Leave** it is right.

**Don't use a Leave Policy for annual leave**

- A Leave Policy Assignment gives the whole year at once. With the monthly accrual on top, days are counted twice.
- The app skips allocations made by a Leave Policy (it never adds to them) and shows how many there are in the pre-flight list. Cancel them, or tick **Exclude from KSA Leave Accrual** on those employees.
- Sick leave and the others are the opposite: their balance comes once a year, so they belong in a **Leave Policy** without the annual leave. [The app makes it for you](sick.md#other-leaves).

**Payroll (for cash in lieu and salary in advance)**

- A monthly **Salary Structure** (Payroll Frequency = Monthly) assigned with a **Salary Structure Assignment**. Salary in advance is refused without an assignment or with a non-monthly structure.
- An **Earning** **Salary Component** for ticket cash, for example "Ticket Allowance".
- **Payroll Settings**: if "Payroll Based On" = **Attendance** and "Consider Unmarked Attendance As" = **Absent**, salary in advance is refused, because a slip made before the month ends would deduct every day not marked yet. Mark the month's attendance first, or set unmarked days to Present.

**Scheduler**

- The monthly accrual and the ticket entitlements run every night (`daily_long` job). The scheduler must be on:
  `bench --site <site> enable-scheduler`
- On Frappe Cloud the scheduler is already on.
