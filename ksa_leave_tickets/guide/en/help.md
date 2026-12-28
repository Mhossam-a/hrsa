# Roles and problems

**In short**

- Who can do what: the first table.
- Something does not work? Look for the message or the problem in the second table.

<a id="roles"></a>

## Roles

| Role | Can |
|---|---|
| **HR Manager** | All settings and policies, submit and cancel contracts, approve and reject tickets, salary in advance, leave settlements, exceptions (including the minimum service and the rules of [the other leaves](sick.md#law-leaves)) |
| **HR User** | Prepare contracts (without submitting), read settings, policies and leave settlements, create requests and destinations, set an exception. Can't approve |
| **Employee** | Create own ticket requests and send them for approval; see own entitlements and accrual log |

**Finance:** the reports read HRMS records (Leave Allocation, Salary Slip) and ticket requests, and the Accounts Manager role alone has no access to them in HRMS. If an accountant needs the cost and liability reports, give them the **HR User** role, or add **Read** and **Report** permission on those DocTypes in **Role Permissions Manager**.

<a id="faq"></a>

## Common problems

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
| Sick or marriage leave is not in an employee's list of leave types | There is no balance of it | In the contract: **Change Terms**, and choose the **Leave Policy** ([how](sick.md#leaves-in-contract)) |
| "Please set a default Holiday List …" when a leave is approved | HRMS needs a holiday list | Choose the **Holiday List** in the employee's contract, or on the company |
| The employee was ill and the salary is still in full | The leave was approved after the slip, or the type is not known as sick leave | Save the slip again if it is a draft. On the **Leave Type** choose **Sick Leave** in **Labor Law Leave** |
| The salary went down in a month with sick leave | More than 30 sick days in the employee's year, so the rest is at 75% or unpaid | See the calculation in the **Sick Leave** section of the slip ([how](sick.md#sick-pay)) |
| "Hajj leave starts after …" or "is given once in the whole service" | Hajj leave comes after two years of service, and once (Article 114) | If the company agrees, an **HR Manager** saves the request as an exception |
| "The other leaves of … could not be added for the year" | Something stopped the balances of the new year; the alert says what | Correct it, and the system tries again every night |
| "Set the Relieving Date … first" on a settlement | The settlement counts days up to the relieving date | Set the relieving date on the employee |
| "was paid in cash by …" on a leave | A leave settlement is submitted for the employee | Cancel the settlement if the leave must be taken, then make it again |
| The phone says "No active Employee record is linked to your user" | The user is not linked to an employee | Set the user in User ID on the Employee record |
| An employee does not see a screen on the phone | It is off in the Screens table, or for another role, or the employee may not read that document | Check the row, then Role Permissions Manager |
| A settlement's days look wrong | Leaves or unpaid days changed after it was saved | Save the draft again (it recalculates), or cancel and amend a submitted one |
| An employee is not counted in the insurance | No nationality group, a GCC citizen without rates, or no basic and housing | The Needs Attention column of the insurance report says what is missing for each one |
| The share in the salary slip is not the report's | An old formula in the structure, or another registered wage | Correct the formula, or enter Wage Registered at GOSI on the employee |
| The net salary in the contract is short | The basic component of the salary structure is a fixed amount, and does not read what you typed in the contract | Open the contract, and press the button in the red box ([Not Paid](contract.md#not-paid)) |
| No alert about an Iqama | No date entered, alert days = 0, or the scheduler is off | Open the residency report on No Date, and check the alert days |
| The employee requested a ticket alone and the family's tickets are gone | The policy does not let the family travel separately | Turn on Family Can Travel Separately in the policy: their tickets are available again if the entitlement has not expired |

> **Legal note:** the defaults (21 and 30 days, 5 years) follow Article 109 of the Saudi Labor Law; the leave settlement follows Article 111, and the Article 116 method its 20 days. Sick leave and the others follow Articles 82, 113, 114, 115, 117, 151 and 160. The annual ticket is a contractual right under your contract or work regulations. Check with your legal adviser or regulations before going live.
