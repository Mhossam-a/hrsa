# Employment contract

**In short**

- **One screen for everything:** the term, the salary, the annual leave, sick leave and the other leaves, the tickets, the shift and the holiday list.
- When the HR Manager **submits** the contract, the system makes all the records. Cancel it, and everything goes back as it was.
- **A part you leave empty does not change.**
- It alerts you 60 days before a contract ends.
- **It prints ready to sign**, in Arabic and English ([explained here](print.md#print-contract)).

<a id="contract"></a>

## What the contract does

One screen instead of five or six: write the employee's terms once and, when you **submit** the contract, the system creates the usual HRMS records. Payroll, leave and attendance work on them as before.

**Where is it?** The **Contract** button on the Employee, or in the menu: **KSA HR**, then **Contracts**.

| In the contract | What the submission does |
|---|---|
| **National ID or Iqama Number**, and **Iqama Expiry** for a non-Saudi | Both are written on the Employee, and the [alerts](residency.md#residency) work on them |
| **From / To**, notice and probation | Contract End Date, Notice (days) and Confirmation Date on the Employee |
| **Salary Structure**, basic salary and [other amounts](#salary-amounts) | A new Salary Structure Assignment |
| **Leave Category** (annual leave) | A new row in the employee's leave categories from the Apply From date |
| **Other Leaves**: sick leave, marriage, bereavement and the rest | The balance of each leave in the policy, and [it is added again every year](sick.md#leaves-in-contract) |
| **Tickets For**: Employee and Family, Employee Only, or No Tickets | Ticket policy, destination and family table on the Employee |
| **Shift** | A new Shift Assignment; the old one ends the day before |
| **Holiday List** | ERPNext 16: a Holiday List Assignment. ERPNext 15: the Holiday List field of the Employee |

## Making a contract

1. Choose the employee. The fields are filled with what the employee has **now**. For a new employee with an **Employee Grade**, the salary comes from the grade. If they were hired from an accepted job offer, the contract starts with [the terms of the offer](print.md#job-offer).
2. Enter the dates of the contract and change only what is different. **A part you leave empty is not touched.**
3. Check the **What This Contract Changes** table below: the value now, the new one, from when, and what happens. Red lines must be fixed before submitting; orange ones are for your information.
4. Save. An **HR User** prepares the contract and an **HR Manager** submits it.

If anything fails during the submission, nothing is created at all. After it, the same table shows each record that was made, with its link.

## Apply From

The date on which the salary, leave, shift and holidays start.

- **A new employee:** the first day of the contract.
- **An existing employee whose contract you record for the first time:** today, so the past doesn't change.
- **Salary:** use the first day of a month. HRMS pays the **whole** month on the salary that was running on its first day:
  - A raise on the 15th: this month is paid with the old salary, and the new one starts with the next month.
  - Another **Salary Structure** in the middle of a month: refused, because HRMS refuses the salary slip of that month.
  - An employee with no salary in the system yet: the salary starts by itself on the first of the month (or the date of joining), even when Apply From is later.
- **A date in the future:** the salary, leave category and shift (and the holiday list on 16) are created at once with their date. The tickets (and the holiday list on 15) are Employee fields without a date, so they stay **Waiting** and the system applies them on their day.

<a id="salary-amounts"></a>

## Housing, transport and other amounts

Everything you type is in one table, **Salary Amounts**, and it follows the **Salary Structure**: the basic, and every amount the formulas of that structure read. Choose another structure and the lines change with it.

The **Name on the Salary Slip** column tells you under which name each amount is paid. **Not Paid** in red means that the amount is in the contract but never reaches the employee ([how to fix it](#not-paid)).

Under the table you see the salary of a full month: the **earnings**, the **deductions** (GOSI included) and the **net**. They are read only, because the structure calculates them.

The amounts are fields you added to the **Salary Structure Assignment** (with **Customize Form**).

- On submission the amounts are written to the new Salary Structure Assignment.
- They are filled with what the employee has now, also in a renewal. Changing one amount makes a new salary assignment.
- The field must be a Currency, Float, Int or Percent, and not hidden or read only.

**An amount reaches the salary slip through a formula.** In the **Salary Structure**, open the housing line, tick **Amount based on formula** and write the field name. For a field named `housing_amount`:

| You want | Formula |
|---|---|
| Only the amount you type | `housing_amount` |
| **Sometimes an amount, sometimes a share:** the amount when you type one, and 25% of the basic when it is zero | `housing_amount or base * 0.25` |

A field that no formula of the structure reads is not in the table, and the line under the net salary names it. If it holds an amount, it is shown with **Not Paid**.

When housing is a separate amount, set **Monthly Wage Comes From** = **Gratuity Rule Components** in the **Salary** tab, so the leave wage includes housing and not only the basic ([explained here](salary.md#wage)).

<a id="not-paid"></a>

## Not Paid next to an amount?

No component of the salary structure takes that amount. The usual case: the basic salary is in the contract, and the basic component of the structure is a **fixed amount of zero**, so the net salary holds only the allowances.

1. Press the button in the red box under the table. It carries the name of the component that should pay the amount. This only shows you what would change.
2. Check **Salary Structures That Change**: the structure of the contract, and any other with the same mistake. Untick the ones you want to leave as they are.
3. Check **Net Salary of a Full Month**: the net of each employee now and after the correction. If a figure is wrong, press **Cancel** and correct the amount in that employee's Salary Structure Assignment first.
4. Press **Correct It**. The basic shows in the earnings, and the net salary is calculated again.

A structure where the component has another fixed amount or another formula stays as it is, and the window tells you why. The job offer has the same button.

**No button?** It needs permission to change the Salary Component and the Salary Structure. Ask somebody who has it to open the contract and press it. Or they do it by hand: open the component from the link in the box, tick **Amount based on formula**, write `base` in **Formula** and save, then **Update Salary Structures** and **Sync Formula**.

If you submit while an amount is still missing, the system tells you the net salary and asks first.

## Renew and Change Terms

From a submitted contract:

- **Renew:** a new contract that starts after the old one ends, just as long, with all the current terms. Change what you want and submit.
- **Change Terms:** the same contract and dates with other terms from a date, for example a raise or another shift. The first of next month by default.

A renewal **doesn't restart the service** (Article 56): leave and the end-of-service award go on from the date of joining.

## Cancelling

Cancelling a contract puts back everything it changed. It is refused, with the reason, in two cases:

- A **Salary Slip** was submitted on that salary.
- **Attendance or a check-in** is recorded on that shift.

In both cases use **Change Terms** from a new date. If somebody changed a value by hand after the contract, cancelling leaves it alone (**Left As Is**). The balances of sick leave and the others also stay when the employee took a leave from them.

## Labor Law reminders

These only inform; they don't stop the submission:

| Article | When it appears |
|---|---|
| **53** | A probation longer than 180 days |
| **54** | A probation in a renewal |
| **55** | A fixed term renewed 3 times in a row, or terms that reach 4 years, whichever is less: if the work goes on, the contract becomes open-ended. Non-Saudi employees follow Article 37 |
| **75** | Notice shorter than 60 days in an open-ended contract |

For Article 55 on an existing employee, enter **First Contract Started On** and **Times Renewed** in the first contract you record. After that they are calculated.

## Before a contract ends

In **KSA HR Settings**, **Contracts** tab:

| Setting | Meaning | Suggested |
|---|---|---|
| **Contract End (Days Before)** | An alert to every HR Manager this many days before a fixed term ends. Once per contract, and not when it is already renewed. If it [renews by itself](print.md#renews-itself): 30 days before the last day to refuse | 60 |
| **Probation End (Days Before)** | The same before a probation ends | 14 |

Want the alert by email too? Use the [Email tab](start.md#email).

**The end of a contract doesn't stop the salary or the leave by itself.** If the employee is leaving, set the **Relieving Date** on the Employee.

<a id="current-employees"></a>

## Existing employees: record only the current contract

**Don't enter the old contracts.** Record only the one running now; the earlier service is counted from **Date of Joining** on the Employee (leave and end of service).

**Before the contract, check on the Employee:** the original date of joining (not the start of the current contract).

**One by one:**

1. Open the **KSA Employment Contracts** report and choose **Employees Without a Contract**.
2. Open the employee and press **Contract**: everything the employee has is filled in. Enter **From** and **To** of the current contract.
3. Enter **First Contract Started On** (filled with the date of joining) and **Times Renewed** so far, so that [Article 55](#contract) is counted correctly.
4. **Apply From** is today when the employee already has a salary in the system, so the past doesn't change.
5. Check the table. If all the employee's data is in the system, every line except the dates should say **No change**. Submit.

**An employee with no salary in the system yet?** Enter the salary structure, the basic salary and the amounts in the same contract, and the salary assignment is made for you.

**Many at once:** in the list of contracts, **Menu**, then **Import** (needs the **System Manager** role). The columns: **Employee**, **This Contract Is** = New Contract, **Contract Type**, **From**, **To**, **First Contract Started On** and **Times Renewed**. Leave the other fields out, so nothing but the dates changes. Should they get [sick leave and the other leaves](sick.md#leaves-in-contract) too? Add the column **Leave Policy**. Try one employee first.

**Old balances outside the contract, once for each employee:**

| What | Where |
|---|---|
| The leave balance they already have | [A balance from before the system](leave.md#leave-settings) |
| An end of service provision already in the books | An **Opening** document ([explained here](leaving.md#eosb)) |

This screen doesn't document the contract with any government body. The printing, the signed copy and the Qiwa number have [a section at its end](print.md#print-contract).

