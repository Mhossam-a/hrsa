# End of service

**In short**

- **Every month:** **EOSB Provision** calculates what each employee has earned so far and records only the difference.
- **When somebody leaves:** set the **Relieving Date** on their record, then **Leave Settlement** for the leave balance and **Gratuity** for the award.
- **The Gratuity also shows what is on the employee's account** (advances, custody and the rest), takes it off the award, and pays what is left. [How](#account).
- The wage and the slabs come from the **Gratuity Rule**, and the accounts from one row for each company in the settings.

<a id="eosb"></a>

## End-of-service award and its provision (EOSB Provision)

This was the separate **eosb_provision** app; it is now part of this one, with **the same documents and the same data**. Its settings are a tab of the one settings screen. There are two parts:

- **The award itself (Gratuity):** the standard HRMS form when an employee leaves, calculated from a **Gratuity Rule**.
- **The monthly provision (EOSB Provision):** every month, what each employee has earned so far (end of service and unused leave), with a journal entry for the difference from last month only.

**First-time setup:**

1. Open **KSA HR Settings**, tab **End of Service**, and click **Create Saudi Gratuity Rule**. Choose the earnings that are part of the wage (basic, housing and every fixed allowance). It creates a Gratuity Rule as in Article 84: half a month for each of the first 5 years, a full month for each year after them, parts of a year in proportion.
2. In **Company Accounts**, add a row per company: expense and provision accounts, plus the leave accounts if you book the leave provision.
3. Save. Create an **EOSB Provision** dated the end of the month, click **Get Employees**, review and submit. Or set **Create the Provision** to **Every Month** and it is made for you.
4. If a provision is already booked in your accounts, start with an **Opening** document, so the next month books only the difference.

**Example:** exactly 7 years of service and a wage of 10,000. Due = 5 × 5,000 + 2 × 10,000 = **45,000**. The next month's entry is only 10,000 ÷ 12 = **833.33**.

| Setting | Meaning |
|---|---|
| **Gratuity Rule** | The main setting. Its earnings are **the wage**, and its slabs are the months for each year. The screen shows what the rule says next to it; change it on the rule itself |
| **Read the Earnings From** | The amounts of those earnings: Salary Structure Assignment or the last salary slip |
| **Slab Calculation** | Shown only when the rule says **Current Slab**: the sum of the slabs (Saudi), or as the rule says |
| **Award When an Employee Leaves** | Always the full award, or by the reason for leaving. Explained [below](#leaving) |
| **Create the Provision** | **By Hand**, or **Every Month** or **Every Quarter** by itself on the first day of the new period. An opening provision must exist first |
| **Employees with Relieving Date** | Once an employee has a relieving date: out of the provision at once, or kept until that date |
| **Unused Leave in the Provision** | Off, calculate only, or calculate and post |
| **Use the Saudi Annual Leave Balance** | Takes the leave type from the Annual Leave tab and adds the days earned up to the provision date that are not posted yet. Without it, the current month's days are booked a month late |
| **Company Accounts** | A row per company with its accounts. A salary component can have its own accounts on the Salary Component form |
| **Journal Entry Options** (folded) | Submit the entry automatically, one line per employee or grouped, and the opening provision with or without an entry |

The unpaid days taken off the service are on the **Unpaid Leave** tab and the days in a month on the **Salary** tab: one number for everything.

**Want the leave paid on the same wage as the end of service?** On the Salary tab, set **Monthly Wage Comes From** to **Gratuity Rule Components**. The rule's earnings are then the wage everywhere.

**Guards:** a provision's journal entry can't be cancelled or changed on its own; cancel the EOSB Provision and it cancels its entry. A provision can't be dated before the last one.

<a id="leaving"></a>

## The award by the reason for leaving (Articles 80, 85 and 87)

**Off until you switch it on.** On the **End of Service** tab, the field **Award When an Employee Leaves**:

| Choice | Meaning |
|---|---|
| **Always the Full Award** (default) | The full award for every reason. Nothing is taken off |
| **By the Reason for Leaving** | HR chooses the reason on the Gratuity, and the award follows the two tables below |

Choosing the second one fills in both tables with the law's values, and you can change them before saving:

**Reasons for Leaving:** add, rename or remove rows. Each reason gives the full award, an award by years of service, or no award.

| Reason | In the law |
|---|---|
| End of contract, or ended by the company (Article 84) | Full |
| Resignation (Article 85) | By years of service |
| Left within 6 months of her marriage or 3 months of giving birth (Article 87) | Full |
| Force majeure (Article 87) | Full |
| Left because the company broke its obligations (Article 81) | Full |
| Retirement, disability or death | Full |
| Dismissed for cause (Article 80) | None |

**Award by Years of Service:**

| Service | Share in the law |
|---|---|
| Less than 2 years | None |
| At least 2 years | 33.33 (exactly a third) |
| More than 5 years | 66.67 (exactly two thirds) |
| At least 10 years | 100 |

**On the Gratuity**, a **Reason for Leaving** section shows the reason, the full award, the share, the award to pay and a line that explains the calculation. If the employee has a resignation letter date, the form only points it out; the choice is yours.

**Example:** 8 years and a wage of 10,000. Full award = 5 × 5,000 + 3 × 10,000 = 55,000. Resignation = two thirds = **36,666.67**.

- **Exception:** an HR Manager can tick **Set the Share by Hand (Exception)** and enter another share with a reason, which is kept on the document.
- **The limits follow the calendar:** one day short of 2 years gives nothing, and exactly 5 years is still a third. Days taken off the service (Unpaid Leave tab) come off first.
- **When the award is zero** and no balance is settled with it, the document stays a draft: there is nothing to pay. If the employee owes something, choose **Salary Slip** in **How It Is Paid** and submit it, and the debt comes off the last salary.
- **The provision keeps counting the full award**, because the reason is known only at the end. If the employee gets less, the difference stays in the provision account until your accountant closes it with a journal entry (debit the provision, credit the expense).
- **No Submit button?** HRMS gives no role the Submit permission on Gratuity. A line under **Before the Employee Leaves** says so. A System Manager presses it once, and HR Manager can submit from then on.

<a id="account"></a>

## The employee's account: advances, custody and the net to pay

As soon as you choose the employee on the Gratuity, **The Employee's Account with the Company** shows every balance booked on their name: advances, custody and anything else. It reads the accounts themselves, so a balance booked with a Journal Entry shows too, and not only the Employee Advance documents.

| Column | Meaning |
|---|---|
| **Account** | The account the balance is on. If it comes from an Employee Advance, its number is next to it |
| **Owed** | **By the Employee**: the employee has to pay it back. **To the Employee**: the company owes it |
| **Current Balance** | The balance now, read again every time you save |
| **Settle Now** | How much of it is settled with the award. You can change it, up to the balance |

- **What the employee owes** on advance and custody accounts is filled in by itself, up to the award.
- **What the company owes the employee** is shown but not paid, until you write the amount in **Settle Now**. Check first that it is really still due.
- **A custody that came back** as a thing or as receipts: book its return first, and it leaves the list. Or write 0.
- Some balances are only shown, with the reason next to them: a loan (paid back on the loan itself), another currency, and what has a document of its own to pay it, such as an expense claim.

**Example:** 7 years, a wage of 10,000 and a resignation. The award is 30,000. The employee owes 4,000 of an advance and 1,500 of custody. Net to pay = 30,000 − 4,000 − 1,500 = **24,500**.

**How It Is Paid** has two choices:

| Choice | What happens on Submit | What you fill in, in the Payment and Accounting tab |
|---|---|---|
| **Payment Entry** | The award is booked, the advance and the custody are closed, and the **Create Payment Entry** button pays the net | **Expense Account**, **Payable Account** (of the type Payable) and **Mode of Payment** |
| **Salary Slip** | The award comes as an earning on the last salary slip, and the debts as a deduction, so it is all paid with the salary | **Payroll Date** (the last day of work is filled in) and **Salary Component** |

- **The employee owes more than the award?** With a Payment Entry the rest stays in **Still Owed by the Employee**. To take it from the last salary, choose **Salary Slip** and raise **Settle Now**. Check that the salary covers it.
- **The Create Payment Entry button** is for whoever has the accounts permissions, such as Accounts User. HR submits the Gratuity, and the accountant pays it.
- **Cancelling the Gratuity** puts every balance back as it was.
- **The balance changed after you saved?** Submit stops and asks you to look at the new figures and save again.
- **The two components of the salary slip** are made for you: Balance Owed by the Employee, and Balance Owed to the Employee. You find them in the settings, **End of Service** tab, **The Employee's Balances on the Salary Slip**.
- **Before the Employee Leaves** is a list of what is done and what is still open: the last day of work, the salary slip the wage comes from, the unused leave, the return ticket, and the assets still with the employee. Press a line to open it.

**In the law:** Article 88 gives the company one week from the end of the contract to pay everything due, and two weeks if the employee ended it. The company may take off a debt that is due because of the work.

## Years on the Gratuity form

With a rule on the **KSA Labor Law** method, the Gratuity form now counts the years exactly as the provision does (30-day months, the last day included, unpaid days by your setting). HRMS used to divide calendar days by 360, so 7 years came out as 7.1 and the amount about 2% too high. Submitted documents don't change; drafts are corrected when they are next saved.

<a id="end-of-service"></a>

## End of service: leave settlement (KSA Leave Settlement)

Article 109 doesn't allow paying cash instead of leave while the employee is working. **Article 111** says that when the service ends, the employee is paid the wage of the leave days earned and not used, including the share of the last year. The settlement does exactly that, and nothing else (the end-of-service award is in [End-of-service award](#eosb)).

**Steps:**

1. Set the **Relieving Date** on the employee record.
2. On the employee record, click **Leave Settlement** (HR Manager). It opens the existing settlement, or a new one.
3. Save: the days and the amount are calculated, with the explanation in **How the Days Were Calculated**.
4. Submit: an **Additional Salary** is created and submitted with the amount, so it is paid with the last salary slip.

**The component that pays the balance:** in the settings, **End of Service** tab, **Leave Payout Salary Component**: an **Earning** (for example "Leave Encashment").

**Days to pay** = the HRMS **balance on the relieving date** + the **accrual not yet posted** up to that date.

- The employee gets the days **up to the last working day**, whatever you chose for [when the days are added](leave.md#timing). A last month that was not added yet is calculated here, and one that was added in full loses the extra days. The settlement only calculates; the nightly run posts to the balances.
- In **Preview** mode, or for an employee excluded from the accrual, only the HRMS balance is used.
- If no allocation covers the relieving date yet (for example early next year), the balance at the end of the last allocation is used, and the explanation says so.

**Settlement Amount** = days × daily wage, where daily wage = monthly wage ÷ 30 (the number is in the settings).

| Field | Meaning |
|---|---|
| **Wage Basis** | Salary Structure Assignment Base, Last Salary Slip Gross, **Gratuity Rule Components** (the same wage as the award), or **Manual** (enter the actual wage: basic plus fixed allowances, as in your contract) |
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

<a id="return-ticket"></a>

## Final return ticket (KSA Return Ticket Decision)

**Article 40:** when the employment ends, the company pays the ticket home of a **non-Saudi** worker. The employee pays it in two cases: found unfit for the work, or left without a legitimate reason. It is separate from the yearly ticket and takes nothing from it.

**Steps:**

1. On the employee, check **Nationality Group** and **Relieving Date**.
2. Press **Return Ticket Decision**, choose the **Leaving Reason** and write the **HR Note**.
3. Save: **Ticket Paid By** says who pays, and **Basis** says why.
4. Submit. After booking, enter the **Ticket Number** and **Actual Cost**.

| Case | Who pays |
|---|---|
| The contract ended, or the company ended it | The company |
| The employee resigned without a legitimate reason | The employee |
| The employee left for a legitimate reason (such as Article 81) | The company |
| Unfit for the work | The employee |
| Stays in the Kingdom, or is Saudi | No ticket |

- The law does not define a "legitimate reason", so HR decides. The list of reasons is yours to edit in **KSA Ticket Leaving Reason**.
- **GCC Citizen**: the rule is not decided yet, so the decision shows **On Hold** and stays a draft that cannot be submitted.
- Family tickets are added only when **Include Dependents** is ticked.

<a id="old-eosb-app"></a>

## If the old eosb_provision app is installed

**The order matters:** update hrsa first, then remove the old app.

1. Take a **backup** of the site.
2. Update **ksa_leave_tickets** and **migrate**. Provisions and journal entries stay as they are, and the values of **EOSB Provision Settings** move by themselves to the End of Service tab.
3. Open an old provision and the End of Service tab and check them. The settings screen shows a notice while the old app is still there.
4. Remove the old app from the site: `bench --site <site> uninstall-app eosb_provision` (or on Frappe Cloud: the site, Apps, Uninstall).

**If you remove the old app before updating hrsa, Frappe deletes the provision tables.** You would have to restore the backup.

Your amounts don't change by themselves: a site that used the old app keeps its choices, without the Saudi leave balance, until you change them.

**One exception:** the days in a month were two numbers (one for the provision, one for leave) and are one now. If they differed, the number you had changed by hand is used, and a comment under the settings screen gives both so you can check it.

**Where things went:**

| In EOSB Provision Settings | In KSA HR Settings |
|---|---|
| Deduct Unpaid Days + Unpaid Days to Deduct | **Unpaid Days Taken Off the Service** (Unpaid Leave tab) |
| Days in Month | **Days in a Month** (Salary tab) |
| Auto Create + Frequency | **Create the Provision** (End of Service tab) |
| Gratuity Rule Details | The table next to Gratuity Rule |
| Everything else | The same meaning, on the End of Service tab |
