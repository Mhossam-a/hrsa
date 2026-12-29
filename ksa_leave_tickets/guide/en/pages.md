# My Page and the mobile app

**In short**

- **My Page:** a page for each employee on the computer, with their balance, tickets, contract, documents, salary and requests.
- **Mobile:** the same on `https://your-site/ess`, with check-in and check-out.
- **You decide what shows** in the **Screens** table of the **Mobile App** tab, and it changes in both places.

<a id="my-page"></a>

## My Page: a page for each employee

One page on the desk with everything about the employee. It is close to what the mobile app shows, for people who work on a computer.

**Where is it?** On version 16: inside **Frappe HR**, the **My Page** icon in the side rail, above **KSA HR**. On version 15: the first line of the side menu. The address is `/desk/my-page` on 16 and `/app/my-page` on 15.

### What it shows

| Part | Shows |
|---|---|
| **New Request** | A button for each type of request the employee may make, in groups: leave, attendance and travel, money, and others. The request opens with the employee filled in |
| **Leave Balance** | The annual leave first, then sick leave and the others: left, used and waiting for approval, the yearly entitlement, and the next leave |
| **Travel Tickets** | The ticket ready to request and how long it is valid, or the date of the next one, and which family members it covers. Shown when the employee has a ticket policy |
| **My Contract** | From and to, days left, end of probation, notice, and until when it was renewed |
| **My Documents** | Iqama, medical insurance and passport: the first to end first |
| **Salary** | The basic salary and the last salary slip, hidden until the eye is clicked |
| **Shift and Holidays** | The shift and the next public holidays |
| **Custody and Advances** | Assets held and advances not settled yet |
| **My Requests** | Every request of every type: its state and who has it now. Filter by state and by type |
| **Waiting for Your Approval** | For a manager who has something to approve |

### Settings (My Page tab)

| Setting | Meaning | Suggested |
|---|---|---|
| **Open My Page After Sign-in** | Employees land on their page. Only for users whose roles are Employee (or approver of leave or expenses) and who have no Default Workspace or Default App. HR and accounting land where they always did | On |
| **Show the Salary** | The employee sees the salary card | On |
| **Hide Salary Amounts Until Tapped** (Mobile App tab) | Hides the amounts until the eye is clicked. One setting for the mobile app and this page | On |

**Where do the types of request come from?** From the **Screens** table in the Mobile App tab: every DocType screen with **Allow Create** is shown here with its name, icon, color and **Group**. Add or switch off a request there, and it changes in both places.

### HR can see anybody's page

The **Employee Page** button on the Employee, or **Another Employee** at the top of the page. An ordinary employee can't open somebody else's page.

**Note:** when an HR User is linked to an Employee record that has **Create User Permission** ticked, ERPNext limits them to their own record in the whole system, and so on this page. Remove their User Permission to let them see the others.

<a id="mobile"></a>

## Mobile app (Mobile App tab)

The mobile app (ESS Hub) is now **part of this app**: there is nothing else to install, and its settings are a tab in KSA HR Settings. The link is the same: **`https://your-site/ess`**

### How an employee starts

1. The employee has a **User**, set in **User ID** on the Employee record.
2. They open the link on the phone and log in. The link and a copy button are at the top of the tab.
3. **Profile**, then **Install the app**. It puts an icon on the phone like any other app.

The site must use **HTTPS** for installing and for the location to work.

### What employees can do

- Check in and out, and see their attendance month.
- See their leave balance and monthly accrual log, and apply for leave. For a sick leave they see how the days are paid before they send it ([how](sick.md#sick-pay)).
- Request a ticket with only a departure date; the server picks the entitlement, destination and leave. When the Iqama or the passport of anybody who travels is too short for the trip, the [warning](tickets.md#before-travel) is on the request.
- See payslips, custody and holidays, and file any other request you show.
- Managers approve or reject from the **Inbox**, with the warning about the Iqamas and passports right above the buttons.

Employees see only what their permissions allow. The app never gives extra access.

### Settings

Only an **HR Manager** can change this tab. The same settings are inside the app (**Profile**, then **App control center**); a change in one place shows in the other.

| Setting | Default | Meaning |
|---|---|---|
| **App Name / Logo / App Color** | ESS Hub, teal | How the app looks for everyone |
| **Tile Style** | Unified | Every icon in the app color. **Colorful** = each screen keeps its own color |
| **Allow Check-in from the App** | On | Switch it off if attendance comes only from a device |
| **Require Location** | Off | No check-in without a location |
| **Enable Geofence** | Off | Check-in only at the workplace: latitude, longitude and radius (200 m) |
| **Allow Outside Geofence** | Off | Accepts a check-in from outside, but flags it |
| **Minimum Seconds Between Two Check-ins** | 30 | Protects against double taps |
| **Forgotten Check-out After (hours)** | 16 | After that the button goes back to Check-in |
| **Show Colleague Birthdays & Anniversaries** | Off | Name, photo and day only |
| **Always Show Own Custody** | On | Employees see the assets in their custody |
| **Hide Salary Amounts Until Tapped** | On | Amounts are hidden until tapped |
| **Home Screen** | All on | Parts of the home screen: switch each one on or off |
| **Add New DocTypes Automatically** | Off | A new DocType you create on screen appears in the app by itself |

### The screens employees see

The **Screens** table at the end of the tab. Drag to reorder, and open a row to change:

- **Enabled**: shown or not. **Pin on Home**: kept on the home screen.
- Arabic and English name, icon, color and group.
- **Only for Role**: shown to one role only.
- **List Scope**: **Mine** is the employee's own records, **All permitted** is everything their permissions allow.
- **Allow Create / Allow Edit**.

To add a request, press **Add DocTypes to the App** and choose. **Put Back the Recommended Screens** adds back what is missing without changing the rest.

### How each request looks (fields)

Press **Change How a Request Looks**, or open **Request Forms in the App** from the menu. Choose the document and save, press **Load Fields**, then for each field:

- **Visibility**: automatic, shown or hidden.
- **Show at the Top**: shown large at the top (up to 6 fields).
- Another name in Arabic or English.

Hiding only changes the look. Who may read a field is decided by the system's permissions.

<a id="old-ess-app"></a>

## If the old ess_hub app is installed

**The order matters:** update hrsa first, then remove the old app.

1. Take a **backup** of the site.
2. Update **ksa_leave_tickets** and **migrate**. Everything you set in **ESS Hub Settings** moves by itself to the Mobile App tab: name, colors, logo, geofence and the order of the screens. Request layouts stay as they are.
3. Open the tab and check it. A notice tells you the old app is still there.
4. Remove the old app from the site: `bench --site <site> uninstall-app ess_hub` (or on Frappe Cloud: the site, then Apps, then Uninstall).

Employees do nothing: same link, same icon, and the app updates itself when it is opened.

**If you remove the old app before updating hrsa, Frappe deletes the app's settings and the order of its screens.** Leaves, attendance and requests are not affected.

On version 16 the ESS Hub icon on the apps screen goes away with the old app. The link is now **Mobile App** in the KSA HR menu.
