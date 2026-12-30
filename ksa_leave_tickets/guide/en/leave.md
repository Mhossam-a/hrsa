# Annual leave

**In short**

- The system adds annual leave days to each employee's balance **by itself**: 21 days a year, and 30 after 5 years.
- Some people get 21 days and others 30? Add a **leave category** and tick its employees.
- You choose when the days are added: **at the start of the month, at its end, on the joining day, or every day**.
- Start in **Preview** to see the result without changing a balance, then switch to **Live**.
- Want everybody's balance at once, or somebody's on a date ahead? [The leave balances report](board.md#leave-balances).
- Sick leave, marriage, bereavement and the rest have [their own topic](sick.md#other-leaves).

<a id="leave-settings"></a>

## Turn it on in 4 steps

Open **KSA HR Settings**, **Annual Leave** tab. The steps are in the same order on the screen:

1. **Leave type and start:** tick **Enabled**, choose the **Annual Leave Type**, and enter **Accrue From Month**: the first month the system calculates.
2. **Days per year:** the values you find are the Labor Law: 21, and 30 after 5 years. If some people have other days, [give them a category](#categories).
3. **When the days are added:** choose in **Add the Days** ([the difference](#timing)).
4. **Check, then go live:** leave **Mode** on **Preview**, save, and press **Run Now**. Check the numbers in the **Accrual Statement**. When they are right, set **Mode** to **Live** and save.

> The screen opens with the basic settings only. The others follow the Labor Law and you don't have to touch them. To see them, press **Show All Settings**.

<a id="categories"></a>

## 21 days for some, 30 for others

On the **Annual Leave** tab, press **Add a Leave Category**:

1. Enter the **Days per Year**, for example 30. The name fills in by itself and you can change it.
2. Leave **Same Days Every Year** ticked if the days are the same from the first year. Untick it if they go up after some years.
3. Tick the employees in the list. You can search by name or choose a department, and each employee shows the days they have now.
4. Save.

| What you want | What you do |
|---|---|
| Employees with 30 days from the first year | A category of 30 days, and tick them |
| Employees with 21 days, then 30 after 5 years | Nothing: that is what anyone without a category gets |
| Employees with 21 days always | A category of 21 days, the same every year. You get a warning, because the law gives 30 after 5 years |
| 25 days, then 35 after 3 years | Untick **Same Days Every Year** and enter 25, 35 and 3 |

- **More employees later:** the **Add Employees** button next to the category.
- **A promotion that changes the days:** **Add Employees** on the new category, with **From a Date** set to the date of the promotion. The months before it stay as they are.
- **One exception:** the same way, or the **Annual Leave Category** table on the employee. Write the reason in **Reason**.
- **Changing the days of a category in use:** the system recalculates its employees and posts the difference as a correction.

<a id="timing"></a>

## When the days are added

| Choice | When | Suits |
|---|---|---|
| **End of the Month** (the default) | The days of January are added in the night of 1 February | Giving only what was already worked |
| **Start of the Month** | All the days of January are added on 1 January | A balance that is ready from the first day |
| **Joining Day of Each Month** | Joined on the 15th: days are added on the 15th of every month | Counting by months of service |
| **Every Day** | Every night, the share of the day that has ended | A balance that is right on any day |

**Example:** an employee with 21 days a year, joined on a 15th, with a balance of zero on 1 January. The balance on 20 February:

| Choice | Balance | Why |
|---|---|---|
| **End of the Month** | 1.75 | January only; February has not ended |
| **Start of the Month** | 3.5 | January and February |
| **Joining Day of Each Month** | 2.54 | 1 January to 14 February |
| **Every Day** | 2.938 | 1 January to 19 February |

- The total over the year is the same in all four: 21 days.
- **You can change the choice at any time.** What was added stays, and the new timing starts from the first day that was not added yet, so no day is counted twice or lost.
- **Days added at the start of the month, and then the employee leaves or takes unpaid leave?** The difference is taken back by itself as a correction.
- **A settlement in the middle of a month** pays the days up to the last working day, whichever you chose.

## Balances from before the system

Example: you start in January 2027 and an employee has 12.5 days left from 2026.

1. Make a **Leave Allocation** from 01-01-2027 to 31-12-2027 with 12.5 days, and submit it.
2. In the settings, **Accrue From Month** = 01-01-2027.
3. Check the list in step 4 and tick **Add accrual to existing manual allocations**. Without it nothing is added to an allocation made by hand.

## Minimum service before the first leave

**Minimum Service Before Annual Leave (Months)**: with 12, an employee can't take annual leave before completing a year. 0 means no limit.

- The days still count from the first month. Only **using** them waits.
- An **HR Manager** gets a warning instead of an error, so an exception is possible.

<a id="unpaid"></a>

## What unpaid leave changes

**The default (Labor Law Article 116):** the first 20 days of each unpaid leave count as usual. No days are earned for the rest.

**Example:** an employee with 1.75 days a month takes unpaid leave from 6 April to 10 May (35 days).

| Month | Days that stop the balance | Days added |
|---|---|---|
| April | 5 (25 days, less the first 20) | 1.75 × 25 ÷ 30 = **1.458** |
| May | 10 | 1.75 × 21 ÷ 31 = **1.185** |

- Each leave is counted on its own. Two requests with no day between them are one leave.
- If your policy says otherwise, press **Show All Settings** and change it on the **Unpaid Leave** tab.

**The choices in Unpaid Days Method**, with a leave of 10 days in April as the example:

| Choice | Meaning | Days added |
|---|---|---|
| **Article 116** (the default) | The first 20 days of each leave count | **1.75** |
| **Proportional** | Every unpaid day lowers the balance | **1.167** |
| **Whole Month Only** | The balance stops only when the whole month is unpaid | **1.75** |
| **Threshold** (for example 5) | The first 5 days of the month count, the rest lower the balance | **1.458** |
| **Stop Above Threshold** (for example 5) | Up to 5 days in the month change nothing; more than 5 and the whole month adds nothing | **0** |

| Other fields | Meaning |
|---|---|
| **Days of Each Unpaid Leave That Still Accrue** | The 20 days of Article 116, if you want another number |
| **Count Partially Paid Leave** | A leave on half pay counts as half an unpaid day |
| **Count Absent Attendance as Unpaid** | An absence counts as an unpaid day |

**Unpaid Days Taken Off the Service:** the same idea for the end-of-service award. The default is **Labor Law Article 116**: only what goes beyond 20 days in each leave is taken off the service. **All Unpaid Days** takes off every day, and **Do Not Deduct** takes off none.

<a id="employee-leave"></a>

## Leave on the employee record

| Field | Meaning |
|---|---|
| **Exclude from KSA Leave Accrual** | This employee doesn't earn days here, for example because a Leave Policy gives them |
| **KSA Service Start Date** | Where the five years start, if it is not the date of joining. Empty = Date of Joining |
| **Annual Leave Category** | The employee's categories with their dates. Empty = the general days |

The **leave application** has **Pay My Salary in Advance**: the employee ticks it to be paid before the leave. Under the dates, **Travel Tickets** shows [how many tickets the employee has](tickets.md#ticket-ledger).

## Buttons on the settings screen

| Button | What it does |
|---|---|
| **Show All Settings** | Shows the other settings; the same button goes back to the basic ones |
| **Run Now** | Calculates now instead of waiting for the night |
| **Explain One Employee** | Shows one employee's calculation: the days, the unpaid leave, and what was added |
| **Recalculate From Month** | Calculates again from a month you choose, after a large change to old data |
| **Accrual Log** | The record of every calculation |
| **Accrual Statement** | The accrual report |

## The checks before going live

In step 4 the system checks by itself and tells you what is missing:

- **Red:** must be fixed before **Live**. For example a leave type with **Is Earned Leave**: HRMS would add days too and the balance would be counted twice.
- **Orange:** look at it. For example allocations made by hand, or by a **Leave Policy** (the system leaves those alone).
- **Blue:** for your information, for example that the balance is not carried forward to the next year.

**Changing the leave type after going live** is refused once days were added to the old one, so that a balance is never split over two types.

## Settings that seldom change

They appear after **Show All Settings**:

| Field | Meaning |
|---|---|
| **Company** | For one company only. Empty = every company |
| **Allocation Period** | The period of each balance: the calendar year, or the active HRMS **Leave Period** |
| **Recheck Last N Months** | Every night the last months are checked again, and anything recorded late is posted as a correction. The default is 3 |

<a id="law"></a>

## Labor Law Check tab

A table shows each rule (annual leave, unpaid leave, sick pay, the daily wage, the end of service award and resignation): your value, the law's value and the result:

| Result | Meaning |
|---|---|
| **As in the law** (green) | The same as the law |
| **Better for the employee** (blue) | Gives the employee more than the law, which is allowed |
| **Less than the law** (orange) | Below the law; review it with your legal adviser |

**Use the Labor Law Values** puts the Saudi values back (21 / 30 / 5 years, Article 116 with 20 days for the leave and the end of service, sick leave of 30, 60 and 30 days, a 30-day month). Nothing is kept until you save. The award row is read from the **Gratuity Rule** and the resignation row from [the reasons and shares](leaving.md#leaving); the button leaves both alone. The table only compares; it doesn't block any value.
