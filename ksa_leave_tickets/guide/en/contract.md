# Employment contract

**In short**

- **One screen for everything:** the term, salary, leave category, tickets, shift and holiday list.
- When the HR Manager **submits** the contract, the system makes all the records. Cancel it, and everything goes back as it was.
- **A part you leave empty does not change.**
- It alerts you 60 days before a contract ends.

<a id="contract"></a>

## What the contract does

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

## Making a contract

1. Choose the employee. The fields are filled with what the employee has **now**. For a new employee with an **Employee Grade**, the salary comes from the grade.
2. Enter the dates of the contract and change only what is different. **A part you leave empty is not touched.**
3. Check the **What This Contract Changes** table below: the value now, the new one, from when, and what happens. Red lines must be fixed before submitting; orange ones are for your information.
4. Save. An **HR User** prepares the contract and an **HR Manager** submits it.

If anything fails during the submission, nothing is created at all. After it, the same table shows each record that was made, with its link.

## Apply From

The date on which the salary, leave, shift and holidays start.

- **A new employee:** the first day of the contract.
- **An existing employee whose contract you record for the first time:** today, so the past doesn't change.
- **Salary:** use the first day of a month. HRMS calculates the **whole** month on the last assignment that starts before the month ends, so a change on the 15th changes the whole month.
- **A date in the future:** the salary, leave category and shift (and the holiday list on 16) are created at once with their date. The tickets (and the holiday list on 15) are Employee fields without a date, so they stay **Waiting** and the system applies them on their day.

## Renew and Change Terms

From a submitted contract:

- **Renew:** a new contract that starts after the old one ends, just as long, with all the current terms. Change what you want and submit.
- **Change Terms:** the same contract and dates with other terms from a date, for example a raise or another shift. The first of next month by default.

A renewal **doesn't restart the service** (Article 56): leave and the end-of-service award go on from the date of joining.

## Cancelling

Cancelling a contract puts back everything it changed. It is refused, with the reason, in two cases:

- A **Salary Slip** was submitted on that salary.
- **Attendance or a check-in** is recorded on that shift.

In both cases use **Change Terms** from a new date. If somebody changed a value by hand after the contract, cancelling leaves it alone (**Left As Is**).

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
| **Contract End (Days Before)** | An alert to every HR Manager this many days before a fixed term ends. Once per contract, and not when it is already renewed | 60 |
| **Probation End (Days Before)** | The same before a probation ends | 14 |
| **Send the Alerts by Email Too** | Also sends the alert by email. Needs an outgoing email account | Your choice |

**The end of a contract doesn't stop the salary or the leave by itself.** If the employee is leaving, set the **Relieving Date** on the Employee.

## Recording the contracts of current employees

1. Open the **KSA Employment Contracts** report and choose **Employees Without a Contract**.
2. Open each employee and press **Contract**: everything the employee has is filled in, and you only enter the contract dates.
3. Check the table: every line except the contract end date should say **No change**. Submit.

This screen is for the system only; it doesn't document the contract with any government body. The number of the documented contract and the signed copy have fields at the bottom.

