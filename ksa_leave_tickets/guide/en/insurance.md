# Social insurance (GOSI)

**In short**

1. Choose the **Nationality Group** of each employee. With an ID number it is filled for you: 1 is Saudi and 2 is a resident.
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
- Unpaid leave does not lower the insurance.

## The month of joining and the month of leaving

The default is GOSI's way: the **month of joining counts in full**, and the **month of leaving does not count** unless the employee leaves on its last day. If your company counts by days, choose **By Days**.

## The entry for the company's share

The employee's share is recorded with the payroll. The company's share is a cost of its own, so it has its own entry:

1. Open the report for the month and click **Entry for the Employer Share**.
2. Choose the expense account and the GOSI payable account. They are remembered next time.
3. A draft **Journal Entry** is made, split by cost center. The accountant submits it.

A month has one entry; if it was made before, you get a link to it.

**The last day to pay** is the 15th of the next month. Late payment costs 2% for each month.
