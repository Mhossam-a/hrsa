# Social insurance (GOSI)

**In short**

1. Enter the **Nationality** of each employee, and the **Nationality Group** is filled for you. The ID number fills it too: 1 is Saudi and 2 is a resident.
2. In the settings, **Insurance and Residency** tab, choose the components GOSI is calculated on in **Components GOSI Is Calculated On**. You can choose as many as you need, and normally they are basic and housing. **Find Them for Me** looks for them.
3. Every month open **KSA Social Insurance**: the share of each employee, the share of the company, the total, and the last day to pay.
4. **Entry for the Employer Share** makes a draft entry for the company's share, and the accountant checks and submits it.

<a id="insurance"></a>

## The rates, and what they are a percentage of

| Group | Employee | Company | Total |
|---|---|---|---|
| **Saudi** | 9.75% | 11.75% | 21.5% |
| **Saudi (New System)**, from July 2026 | 10.75% | 12.75% | 23.5% |
| **Non-Saudi** | 0 | 2% | 2% |
| **GCC Citizen** | Home country | Home country | Entered on the employee |

**What are these rates made of, and whose is the 2%?**

| Part | From a Saudi employee | From the company | For a non-Saudi |
|---|---|---|---|
| Pension | 9% | 9% | None |
| SANED (unemployment) | 0.75% | 0.75% | None |
| **Occupational hazards** (injuries at work) | **None** | **2%** | **2% from the company** |
| Total | 9.75% | 11.75% | 2% from the company, zero from the employee |

- **The 2% is always on the company.** The system never deducts it from an employee, Saudi or not. It appears in the company's share of the report, and in the company's entry only.
- **Is it deducted on a resident's salary slip?** Then an old component in the salary structure does it. Choose that component in **Salary Component of the Employee Share**, and the **KSA Social Insurance** report flags every employee whose deduction differs from the right one. Then take it out of the structure of the residents.
- **There is another 2%, unrelated:** the penalty for paying late, for each month of delay.

- **The new system** is for a Saudi first insured on or after 3 July 2024. It grows by half a point on each side every July, up to 11.75% and 13.75% in 2028. The coming steps are already in the table.
- **The insured wage** is basic + housing: at least SAR 1,500 for a Saudi and 400 for a non-Saudi, and at most 45,000.
- **If GOSI changes a rate:** add a row to the **Rates** table with its start date. Leave the old row, so past months keep their rate.

Source: [the new system](https://beta.gosi.gov.sa/new-system) and [contribution questions](https://www.gosi.gov.sa/GOSIOnline/FAQ_Contribution?locale=ar_SA) on the GOSI site. Check the rates there before your first month.

## The employee's details

On the employee, **Saudi HR** tab:

| Field | Meaning |
|---|---|
| **Nationality Group** | Saudi, GCC citizen or non-Saudi. Without it the employee is not counted, and the report says so |
| **New System: First Insured on or After 3 July 2024** | Saudis only |
| **Wage Registered at GOSI** | If the wage registered at GOSI is not the basic and housing. Empty: read from the salary |
| **Own Rates (Exception)** | Rates for this employee: a GCC citizen, or somebody who is not insured (0 and 0) |

## Deducting the employee's share

Two ways, in **Employee Share in the Salary Slip**:

| Choice | When | What happens |
|---|---|---|
| **Already in My Salary Structure** (default) | Your salary structures have the component | The system does not touch the slip. The report compares and shows the difference |
| **Add It Automatically** | Your structures have no GOSI component | The system adds it to every salary slip with the right amount |

- Choose the component in **Salary Component of the Employee Share**. If there is none, **Create One** makes it, and you add the GOSI payable account on it.
- If an employee's structure has the component, it is left as it is even with the automatic choice, so nothing is deducted twice.
- Unpaid leave does not lower the insurance. If the formula in your structure uses the abbreviations of components, such as `(B + H) * 0.0975`, it goes down with days of absence and the report shows the difference. Write it with `base` to keep it the same, such as `base * 1.25 * 0.0975`, and untick **Depends on Payment Days** on the component.

## Show the company's share on the slip without lowering the pay

Optional. The report and the entry calculate the company's share without it.

1. Make a **Salary Component** of type **Deduction** with a clear name, such as "GOSI paid by the company", and untick **Depends on Payment Days**.
2. Tick **both of these**. The second appears after you tick the first:

| Tick | Without it |
|---|---|
| **Do Not Include in Total** | The amount is taken from the employee's pay |
| **Do Not Include in Accounting Entries** | The slip has the right net, but the payroll entry records less than it for the employee |

3. Further down the same screen, tick **Amount based on formula**. For non-Saudis the condition is `ksa_nationality_group == "Non-Saudi"`, and the formula `base * 1.25 * 0.02` if housing is 25% of the basic. If housing is an amount in a field of its own, add it to `base` by its field name, such as `(base + housing) * 0.02`.
4. Choose it in the **Deductions** table of the **Salary Structure**. The formula and the ticks come with it.
5. The company's share is still booked with **Entry for the Employer Share**.

- **A submitted structure takes no new row.** Open it, choose **Duplicate** in the ⋯ menu, add the component to the copy and submit it. Then assign the copy to each employee from the first of a new month, with the same amounts. If your allowances are in fields of their own, do not use **Bulk Salary Structure Assignment** here: it carries only the basic and the variable, and submits at once, so the allowances would be lost.
- **This is for the company's share only.** The share of a Saudi employee is really taken from the salary, so its component has neither tick.
- **Do not choose it** in **Salary Component of the Employee Share**. The system refuses it, because it takes nothing from the employee.
- This formula is only for show, and does not know the highest insured wage or the month of leaving. The amount to pay is the one in the report.

## The month of joining and the month of leaving

The default is GOSI's way: the **month of joining counts in full**, and the **month of leaving does not count** unless the employee leaves on its last day. If your company counts by days, choose **By Days**.

## The entry for the company's share

The employee's share is recorded with the payroll. The company's share is a cost of its own, so it has its own entry:

1. Open the report for the month and click **Entry for the Employer Share**.
2. Choose the expense account and the GOSI payable account. They are remembered next time.
3. A draft **Journal Entry** is made, split by cost center. The accountant submits it.

A month has one entry; if it was made before, you get a link to it.

**The last day to pay** is the 15th of the next month. Late payment costs 2% for each month.
