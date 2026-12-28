# Job offer and printed contract

**In short**

- **The contract prints ready to sign**, in Arabic and English side by side, with the clauses of the form of the Ministry of Human Resources.
- The box over the print button tells you **what is still empty on the paper**, and **Fill In** writes it in its own place.
- The **job offer** prints in the same style. When the candidate accepts, it fills the employee and the contract.
- **The paper does not replace Qiwa:** document the contract there, and write its number here.

<a id="print-contract"></a>

## Printing the contract

At the end of the [contract](contract.md#contract), in the section **Printed Contract**:

1. Look at the box. If it is orange, some fields will print as dots, and it says where each one belongs.
2. Press **Fill In** and write what is missing. Everything is saved in its own place: the details of the employee on the employee, the job title on the **Designation**, the [city of the ticket](tickets.md#destinations) on its own screen, and the company in the settings. So you write it **only once**.
3. Check **City of Work**, **Other Benefits** and the [additional terms](#contract-terms).
4. Submit the contract, press **Print**, and print **two copies**. Both sides sign both of them, and each keeps one (Article 51). At the foot of every page are its number and a place for the initials of both sides, so nobody can swap a page.
5. Scan a signed copy and attach it in **Signed Copy**. From then on, what was printed can't change, and **Open the Signed Copy** opens it from the same place. Do the terms change? Use **Change Terms**.
6. Document the contract on Qiwa, and write its number in **Contract Number**. The number is printed too.

**Want to review it before submitting?** A draft prints as usual, and says on top that it is not for signing.

**Is the PDF cut, or is the Arabic printed over itself?** The server needs another version of its PDF program, called `wkhtmltopdf 0.12.6 (with patched qt)`, and the box tells you so. Until it is installed, press **Print** on the print screen: it prints from the browser, and comes out right.

| Print format | How it looks |
|---|---|
| `KSA Employment Contract` | Arabic and English side by side. This one opens by itself |
| `KSA Employment Contract Arabic` | Arabic only |

**The text follows the contract by itself:**

| If | It prints |
|---|---|
| Saudi | The GOSI deduction from the wage, and the net after it |
| Non-Saudi | The company pays the recruitment, the Iqama, the work permit and the return ticket (Article 40) |
| The contract is open-ended | The notice: 60 days by the company, and 30 by the employee (Article 75) |
| The contract is a renewal | It says on top that it renews contract number so and so |
| The terms changed | "Amendment to the Employment Contract", with the terms after the change |

The days of rest come from the **Holiday List**. If the list has no weekly days off, the days of work print as dots, and the box tells you.

<a id="company-details"></a>

## The company on the paper

**KSA HR Settings**, **Contracts** tab, the table **Companies**: a row for each company, once.

| Field | What to write |
|---|---|
| **Name in Arabic** and **Name in English** | The name as in the commercial register |
| **Establishment Type** | For example a limited liability company |
| **Unified National Number** | 10 digits, the first is 7 |
| **Number at the Ministry of Human Resources** | The number of the establishment's file at the ministry |
| **Short National Address** | 4 letters and 4 digits, for example RRRD2929 |
| **City** | Written by itself in each new contract and offer |
| **Signatory Name**, **Signatory Position** and **Signatory ID Number** | Whoever signs for the company |

The logo and the heading come from the **Letter Head** of the company.

<a id="contract-terms"></a>

## Additional terms (clause 15)

On the same tab, under the table of the companies:

1. Press **Add the Usual Terms** and choose from them: confidentiality, intellectual property, company property, place of work, and non-competition.
2. **Show them to a lawyer**, and change what does not fit your work.
3. A term with **In New Contracts** goes into every new contract by itself. You add the others from the contract, with the button **Add Saved Terms**.

A term against the Labor Law is void, even when the employee signed it (Article 8).

<a id="renews-itself"></a>

## A contract that renews by itself

In a fixed-term contract, tick **Renews by Itself**. The clause is printed in the contract. It means that the contract renews for the same period, unless one side tells the other **in writing** that they don't want it. They must do that before the end, by the number of days in **Notice Before It Renews (Days)**.

| When | What you get |
|---|---|
| 30 days before the last day to refuse | An alert, in time to decide |
| When it renewed | Another alert: press **Renew** on the contract and record the new term |

The salary and the leave go on all the time. The contract of a non-Saudi stays fixed-term however often it renews (Article 37).

<a id="job-offer"></a>

## Job offer

This is the usual screen of HRMS, and the app adds what an offer in Saudi Arabia needs. It is in the menu: **KSA HR**, then **Contracts**.

1. Make a new **Job Offer** and choose the applicant. The validity (7 days), the city and the holiday list are filled in.
2. Enter the nationality and the date of joining, the type and the length of the contract, and the probation.
3. Choose the **Salary Structure** and type the amounts in [the same table as in the contract](contract.md#salary-amounts). The net salary shows under it.
4. Add the tickets and the benefits, and complete what is missing with **Fill In**.
5. Submit the offer, and print it or email it to the candidate.
6. Is it back, signed? Attach it, change **Status** to **Accepted**, and press **Create Employee**. Add the gender and the date of birth, and save.
7. Go back to the offer and press **Make the Contract**: the contract opens, filled with the terms of the offer.

| In the offer | Where it goes |
|---|---|
| Name, nationality, ID number, job, department and date of joining | The employee |
| Type and length of the contract, probation, salary and its amounts, leave and tickets, working hours, benefits | The contract |

**Is the contract different from the offer?** That is allowed, but the table **What This Contract Changes** tells you what differs, so it is never a mistake.

**Do you have your own form of an offer?** It stays the one that opens. Ours is called `KSA Job Offer`, and you choose it on the print screen.

**Are you on version 16?** Printing and the email are in the last tab of the offer. You can attach a picture of your signature there, and it is printed where the company signs.

**An offer is not a contract.** Both sides still sign a contract after it, and the offer says so itself.
