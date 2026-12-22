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
