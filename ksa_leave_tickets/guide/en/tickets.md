# Travel tickets

**In short**

1. The **policy** says how often there is a ticket, for whom in the family, and at what fare.
2. Give the employee a **policy**, a **destination** and their **family members**. The entitlement appears by itself on its date.
3. The employee requests it and chooses **Who Is Travelling**: with the family, or alone.
4. The request tells you by itself when the Iqama of anybody who travels ends before the return, or the passport is too short for the visa.
5. HR approves, and writes the ticket number after booking.
6. How many tickets are left? The number is **on the leave application itself**, and every movement is in the [ticket ledger](#ticket-ledger).

<a id="ticket-family"></a>

## Alone or with the family?

**Who is the ticket for?** Two places decide, and then the employee chooses in the request:

| Where | What it decides |
|---|---|
| Policy: **Covers Spouse** and **Covers Children** | Whether the family is covered, how many, and the age of the children |
| Employee: the **Dependents** table | The names, and which of them are **Ticket Eligible** |
| Ticket request: **Who Is Travelling** | Who travels this time. The table and the cost change at once |

**The cases:**

| Case | Choose | What happens |
|---|---|---|
| The policy is for the employee only, or no family is recorded | Nothing | One ticket |
| Travels with the family | **Employee and Family** | A ticket each. Remove a row if somebody stays |
| Travels alone | **Employee Only** | One ticket. The family's tickets are **lost**, and the request says so before you approve |
| Travels alone, and the family later | **Employee Only**, with **Family Can Travel Separately** on the policy | The family's tickets stay available until the entitlement expires |
| The family travels while the employee works | **Family Only** (with the same policy option) | Their tickets only, and no leave of the employee is needed |

**Which is better?** If your contracts say "a ticket for the employee and family with the annual leave", leave the option off. If the family may travel in summer and the employee at another time, turn it on.

Nobody gets two tickets: once the employee has requested theirs, a second request of the same entitlement takes only the others.

**Where do you see who is alone and who is with family?** On **People Board** under tickets, in **KSA Ticket Entitlements** (filter **Tickets For**) and in **KSA Ticket Register** (filter **Who Is Travelling**).

<a id="before-travel"></a>

## Before the travel: the Iqamas and passports of the travellers

The request checks **everybody who travels**, the employee and the family:

| Document | How long it has to last |
|---|---|
| Iqama | Beyond the return date |
| Passport | Beyond the return date, **and** more than 90 days from the travel, because the exit and re-entry visa asks for it |

**Example:** the travel is on 10-01-2027 and the return on 05-02-2027. A passport that ends on 20-03-2027 has 69 days left from the travel, so the request warns. It takes a passport that ends on 11-04-2027 or later.

When something is too short, a box on top of the request gives the name and the date:

| Colour of the box | Meaning | What to do |
|---|---|---|
| Orange: **Renew before the travel:** | It ends while they are away, or the passport is too short for the visa | Renew an Iqama in Absher or Muqeem, and a passport at the embassy, then update it in Absher. Then come back and press **Renew** next to the name. The [renewal](residency.md#residency) opens with the name and the old date filled in |
| Red: **Renew now:** | It ended already, or the day of the travel has passed | Renew it now, in the same way |
| Blue | The system could not check: somebody has no date, or the request has no **Return Date** | Press **Enter the Date** and fill it in on the employee, or enter the return date |

**Who sees it?** The employee while writing the request, and HR while approving it, on the computer and on the [phone](pages.md#mobile).

**It only warns, and never stops:** you can still send the request and approve it, because the renewal may be done before the travel.

- **Is somebody in the family a Saudi?** Enter their ID number in the **Dependents** table, so that the system does not ask for the date of an Iqama.
- **A Saudi citizen** needs no exit and re-entry visa, but the 90 days are checked too when the passport has a date: Arab countries need at least 3 months and the others 6, so check the 6 months yourself.
- **The 90 days** are in **KSA HR Settings**, **Insurance and Residency** tab, after **Show All Settings**: **Passport Validity After the Travel (Days)**. Raise it if you need more. 0 = compare with the return date only.
- **Cash in lieu** is not checked, because nobody travels on it.

<a id="ticket-policy"></a>

## KSA Ticket Policy

You can have several policies, for example "Staff — Yearly", "Managers — Yearly Business" and "Workers — Every 2 Years".

### Basics

| Field | Meaning |
|---|---|
| **Policy Name** | Name of the policy |
| **Company** | Empty = every company |
| **Disabled** | No new entitlements are created |

### Entitlement

| Field | Default | Meaning |
|---|---|---|
| **Every N Years** | 1 | A ticket falls due every N years from the date of joining |
| **Valid For (Months)** | 12 | An unused entitlement expires this many months after it falls due |
| **Generate From** | — | Entitlements that fell due before this date are not created. Set it to the day you start using the app, so past years are not generated |
| **Class** | Economy | Economy, Business or First. The fare is taken for this class |

**Example:** joined 15-03-2019, yearly policy, valid 12 months, Generate From = 01-01-2026.

- Due 15-03-2026, valid until 14-03-2027.
- Due 15-03-2027, valid until 14-03-2028.
- 2020 to 2025 are not generated because they are before Generate From.

With **every 2 years**: due 15-03-2021, 15-03-2023, 15-03-2025, … (only those after Generate From).

### Family

| Field | Default | Meaning |
|---|---|---|
| **Covers Spouse** | No | The policy covers the spouse |
| **Max Spouses** | 1 | |
| **Covers Children** | No | The policy covers children |
| **Max Children** | 2 | |
| **Child Age Limit** | 18 | A child is covered until this age (on the travel date) |
| **Family Can Travel Separately** | No | The employee can travel alone and the family's tickets stay available for later ([cases](#ticket-family)) |

### Proof of Leave

| Field | Default | Meaning |
|---|---|---|
| **Requires an Annual Leave** | On | A ticket or its cash is given only for an annual leave actually taken. The request is linked to the Leave Application and can't be approved before the leave is approved |
| **Minimum Leave (Days)** | 0 | Shortest leave that earns a ticket, for example 15. 0 = any length |
| **Travel Margin (Days)** | 2 | Departure may be this many days before the leave starts, and return this many days after it ends (weekend or public holiday next to the leave) |

**Example:** leave 10 to 25 January, margin 2 ⇒ departure from 8 to 25 January, return by 27 January.

If your company gives tickets without a leave, untick **Requires an Annual Leave**.

### Cash in Lieu

| Field | Meaning |
|---|---|
| **Allow Cash in Lieu** | The employee may take the fare as cash instead of a booking |
| **Salary Component** | The Earning component used. On approval an **Additional Salary** is created and appears on the salary slip of the month the employee chose |

### Fares

A fixed **round-trip** fare for each:

| Destination | Traveller | Class | Round-Trip Fare |
|---|---|---|---|
| Cairo | Employee | Economy | 2,500 |
| Cairo | Spouse | Economy | 2,500 |
| Cairo | Child | Economy | 1,050 |

- **Traveller**: Employee, Spouse or Child.
- Add a fare for every traveller type the policy covers, in the policy's class.
- Example: employee, spouse and one child to Cairo ⇒ 2,500 + 2,500 + 1,050 = **6,050**.
- A missing fare creates the entitlement with a note "No fare in policy …", and the Cost Forecast report counts it under "Missing Fare or Destination".

### Buttons

| Button | What it does |
|---|---|
| **Generate Entitlements Now** | Creates the entitlements that are due now, in the background, instead of waiting for the night. Useful after making a new policy or assigning it to employees |
| **Settings Guide** | This guide |

<a id="employee-tickets"></a>

## Tickets on the employee record

| Field | Meaning |
|---|---|
| **Ticket Policy** | The employee's ticket policy. Without it there are no ticket entitlements |
| **Ticket Destination** | Home destination. Without it the entitlement is created without a price, with a note |
| **Dependents** | Family: name, relation (Spouse / Child), date of birth, **Iqama Expiry**, **Passport Expiry** and **Ticket Eligible**. When you open the row: the ID or Iqama number, and the passport number |

**Dependents notes:**

- **The passport number** is what the ticket request writes next to the traveller. Without it, it writes the ID or Iqama number.
- **A child's date of birth matters**: a child is covered up to the policy's age limit, counted on the travel date.
- Untick **Ticket Eligible** for a dependent the contract doesn't cover, such as a child living abroad.
- The policy limits the number of spouses and children. When there are more, they are taken in the order of the table, so order them by priority.

<a id="entitlement"></a>

## Ticket entitlement (KSA Ticket Entitlement)

Created every night for every **Active** employee with a policy, on the due date (the joining anniversary every N years).

| Status | Meaning |
|---|---|
| **Available** | Can be requested |
| **Requested** | Has a request not approved yet (Draft or Pending Approval) |
| **Used** | A Company Booking request was approved |
| **Cashed** | A Cash in Lieu request was approved |
| **Expired** | Validity ended without use |
| **Cancelled** | HR withdrew it (**Cancelled by HR**) |

- **Estimated Cost** comes from the fares and dependents on the due date.
- When a request is cancelled or rejected, the entitlement goes back to **Available** by itself.
- The entitlement form has a **Request Ticket** button that opens a ready request.

<a id="ticket-ledger"></a>

## How many tickets are left? On the leave, and in the ledger

### On the Leave Application

As soon as you choose the employee and the annual leave type, a **Travel Tickets** part appears under the dates. The request doesn't have to be saved first.

| Column | Meaning |
|---|---|
| **Tickets Due On** | The day these tickets fell due. Click it to open the entitlement |
| **Tickets For** | Who they are for: the employee alone, or with the family |
| **Tickets Due** | How many. One for each person: the employee, a wife and a son = 3 |
| **Used** | Those with an approved request, booked or paid in cash |
| **Requested** | Those with a request that is not approved yet |
| **Available to Request** | What the employee can still ask for |
| **Valid Until** | The last day to use them. After it they are lost |

- When the leave has a ticket request, the first number is **the tickets of this leave**, with the request, its status and its cost under it.
- When no ticket is available, it says when the next ones fall due.
- The **Request Ticket** button on top opens a request with the leave and the dates filled in.
- You don't see this part? The employee has no **Ticket Policy**, or the leave type is not the annual one.

### The ticket ledger (KSA Ticket Ledger)

Like an account statement: a line for each movement, and what is left after it. It opens from the **Ticket Ledger** button on the leave, on the employee and on the entitlement, or from the list of reports.

| Movement | When | Tickets |
|---|---|---|
| **Due** | On the due date | + |
| **Used** | When a company booking request is approved | − |
| **Cashed** | When a cash in lieu request is approved | − |
| **Expired** | The day after the last valid day | − |
| **Not Taken With the Request** | The employee travelled alone, and the policy doesn't let the family travel later | − |
| **Cancelled by HR** | HR withdrew the entitlement | − |

**Example:** Khaled joined on 10-03-2025, and the policy gives a ticket every year for him, his wife and his son.

| Date | Movement | Tickets | Left |
|---|---|---|---|
| 10-03-2026 | Due | +3 | 3 |
| 10-03-2027 | Expired | −3 | 0 |
| 10-03-2027 | Due | +3 | 3 |
| 20-05-2027 | Used | −3 | 0 |

- A request still waiting for approval **takes nothing off** what is left. It has its own number on top: **Asked for, Not Approved Yet**.
- When an approved request is cancelled, its line goes and the tickets are back.
- The ledger is worked out from the entitlements and the requests each time you open it, so nothing is typed in it.

<a id="ticket-request"></a>

## Ticket request: from request to payment

### Workflow

**Draft** → **Pending Approval** → **Approved** → **Issued**

A rejected request becomes **Rejected** and the entitlement is available again. Cancelled after approval, it becomes **Cancelled**.

| Step | Who |
|---|---|
| Create and Send for Approval | The employee (mobile or Desk), HR User or HR Manager |
| Approve or Reject | **HR Manager** only, and not on their own request |
| Mark Issued with the booking number | HR Manager |

### Fields

| Field | Meaning |
|---|---|
| **Entitlement** | Empty = the employee's oldest available entitlement |
| **Leave Application** | The annual leave for this trip. Empty = the leave that covers the departure date; without a departure date, the next upcoming leave |
| **Leave Exception** and **Exception Reason** | HR only: a ticket without a leave (for example the company postponed the employee's leave). The reason is mandatory. The employee can't tick it |
| **Settlement** | **Company Booking**: HR books. **Cash in Lieu**: the fare is paid with the salary (if the policy allows) |
| **Destination** | Empty = the entitlement's destination |
| **Departure Date / Return Date** | For the booking. Filled from the leave when empty |
| **Pay With Salary Of** | Cash only: any day of the month whose salary carries the cash |
| **Who Is Travelling** | Employee and family, employee only, or family only. Empty = everybody with a ticket ([cases](#ticket-family)) |
| **Travellers** | Empty = the employee and eligible dependents. **Refill Travellers** fills it again. Only the dependents on the employee record are allowed, within the age and number limits |
| **Total Fare** | From the policy fares |
| **Ticket / Booking Number**, **Issued On**, **Actual Cost** | Filled by HR after approval. An actual cost above the fare is flagged in the Ticket Register |

### Checks before approval (when the policy requires a leave)

1. The leave is the same employee's.
2. It is not cancelled or rejected.
3. It is **Approved** and submitted (at approval time).
4. Its type is the annual leave type from the settings.
5. It is not shorter than **Minimum Leave (Days)**.
6. It doesn't end before the entitlement's due date.
7. Departure and return are inside the leave, with the margin.
8. **One ticket per leave**.

If the leave is cancelled and amended, the ticket moves to the new leave by itself once it is approved.

### Cash in lieu

1. Settlement = **Cash in Lieu**, and choose **Pay With Salary Of**.
2. When HR approves, an **Additional Salary** is created with the policy's component.
3. The amount appears on that month's salary slip.
4. Cancelling the request cancels the Additional Salary.

<a id="destinations"></a>

## Ticket destinations (KSA Ticket Destination)

| Field | Meaning |
|---|---|
| **Destination** | Name, for example "Cairo" or "Amman" |
| **Name in the Other Language** | In English if the name is in Arabic, or the other way round. Printed on the [contract and the job offer](print.md#print-contract) |
| **Country** | Optional |
| **Airport Code** | For example CAI (optional, for reference) |
| **Disabled** | Stop using it without deleting |

The destination goes on the employee; its price goes in the policy's fares table.
