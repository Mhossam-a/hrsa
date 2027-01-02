# Salary before a leave

**In short**

- An employee goes on annual leave and wants the salary before travelling? In the leave application click **Pay Salary in Advance**.
- The system chooses by itself: the **whole month** if they are away on payday, or **only the leave days** if they are back before it.
- Nobody is paid twice: the company payroll skips whoever was paid.

<a id="salary-advance"></a>

## Salary in advance (KSA Leave Salary Advance)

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

**What can stop it:** the system checks before it shows the choices. A choice that isn't possible is left out, with the reason under it. See [before the first advance](#before-first-advance).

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

<a id="before-first-advance"></a>

### Before the first advance: the settings in order

| # | What | Where | Needed for |
|---|---|---|---|
| 1 | **The employee's salary**, entered from the start of the month or earlier | The employee's contract: **Change Terms**, choose the **Salary Structure**, type the amounts and submit. That makes the Salary Structure Assignment by itself | Both |
| 2 | **The payroll payable account** of the company, with the right type | The **Company** screen, field **Default Payroll Payable Account**. Then open the account itself and look at its **Account Type**: **Payable** on HRMS 16, and empty on HRMS 15 | Whole Month |
| 3 | **An account for the two components** Leave Days Paid Early and Leave Days Paid Early Recovery | Open each **Salary Component** and add the company under **Accounts**, with the same account on both. Use an asset account such as **Employee Advances**, so each month's salary cost stays in its month | Leave Days Only |
| 4 | **Payday** | **KSA HR Settings**, tab **Salary**, field **Payday** | The right suggestion |

Number 1 is for each employee, the others once for the company. The app makes the two components by itself.

**Which account to choose for number 2?** One that nobody uses in manual entries. ERPNext asks for a party (the employee, for example) on every manual **Journal Entry** line whose account is of type **Payable**. The entries that payroll makes by itself don't need one.

**Choose it before you enter the salaries.** Each Salary Structure Assignment keeps the account it was made with, and the company payroll takes only the employees who have the same account as the payroll. If the salaries are already entered, change the type of that same account instead of choosing a new one.

The **Flow Chart** in **KSA HR Settings** names every account of the wrong type, under **Salary and GOSI**: the company's own, and any other account on the salary an employee has today. Press the line to open the account.

**What the messages mean:**

| Message | Reason | What to do |
|---|---|---|
| No salary is entered for the employee | The employee has no salary in that month, even with a contract (one for the leave or the tickets only) | Number 1 above. The message links to the contract |
| Choose the **Default Payroll Payable Account** in the company | The company has no account for salaries to pay | Number 2 |
| The **Account Type** of … must be **Payable** (on HRMS 15: must be empty) | HRMS doesn't submit a payroll on an account of another type | Number 2. The message links to the account |
| Salary Component … has no account | The component has no account for this company | Number 3 |
| The salary of … is already paid | The previous month was paid, so there is no slip to add the days to | Choose **Whole Month** |
| Salary Slip … already covers this month | The month has a salary slip, even a draft | Go on with that slip, or delete it and press the button again |

**The leave is already over?** Then nothing is "in advance" any more. The employee is paid with the company payroll as usual, and this button isn't needed.

**Double-payment guards:**

- The company's regular payroll skips the employee only for a month paid **whole** in advance.
- One advance per month, whatever its type.
- Whole Month: refused if a salary slip already covers the month.
- Leave Days Only: refused if the previous month or this month is already paid (submitted slip), if the employee joined this month, or if a component has no account.
- Refused if the month is outside the leave, the leave is unpaid, or the employee is not active or leaves before that month.
- Cancelling: Whole Month can't be cancelled after the Payroll Entry made salary slips (cancel the Payroll Entry first). Leave Days Only can't be cancelled once a submitted slip paid part of it; otherwise cancelling cancels both Additional Salaries.

**Still by hand:** if the employee comes back late after the month was paid, deduct the late days from the next month with an Additional Salary.

<a id="wage"></a>

## The wage and the days of a month

| Field | Meaning | Default |
|---|---|---|
| **Monthly Wage Comes From** | Where the leave settlement, the salary paid early and the leave liability take the monthly wage from. **Salary Structure Assignment Base**, **Last Salary Slip Gross**, **Gratuity Rule Components** (the earnings in the Gratuity Rule, such as basic and housing: the same wage as the end of service), or **Manual** | Salary Structure Assignment Base |
| **Days in a Month** | Daily wage = monthly wage ÷ this number, **everywhere**: leave liability, salary in advance, the settlement and the end of service provision | 30 |
| **Create It** | How the salary in advance is made: **By Hand** with HR's button, **When the Employee Asks** on approval if the employee ticked "Pay My Salary in Advance", or **Every Annual Leave** on approval of every annual leave | By Hand |
| **Only for Leaves of at Least (Days)** | Shorter leaves are not made automatically; the button stays. 0 = any length | 0 |
| **Payday (Day of the Month)** | An employee away on this day gets the whole month early; one who is back before it gets the leave days only. 0 = last day of the month | 0 |
| **Leave Days Only: Salary Components** | Two components created for you (earning and deduction), explained in [Salary in advance](#salary-advance) | |

If the automatic advance fails (for example a component has no account), **the leave is still approved**. The reason is shown and kept as a comment on the leave, and you can make the advance with the button.
