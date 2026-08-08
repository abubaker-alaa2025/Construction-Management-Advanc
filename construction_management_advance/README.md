# Construction Management Advance

A complete construction ERP built natively inside Odoo. It covers the full project
lifecycle — cost planning, estimation, work orders, subcontractors, procurement,
timesheets and a real-time financial dashboard — with a three-level approval
workflow (Project Manager, Financial Manager, General Manager).

- **Version:** 19.0.8.0.0
- **Odoo Series:** 19.0
- **License:** OPL-1

---

## Table of Contents

1. [Requirements](#requirements)
2. [Installation](#installation)
3. [Main Menu Overview](#main-menu-overview)
4. [Core Screens](#core-screens)
5. [The Approval Workflow](#the-approval-workflow)
6. [Configuration](#configuration)
7. [Typical End-to-End Flow](#typical-end-to-end-flow)
8. [Roles & Access](#roles--access)
9. [Support](#support)

---

## Requirements

This module depends on the following standard Odoo applications, which must be
installed first:

`base`, `mail`, `account`, `stock`, `hr`, `project`, `purchase`,
`sale_management`, `analytic`, `hr_timesheet`.

Odoo installs these automatically when you install Construction Management Advance.

---

## Installation

1. Copy the `construction_management_advance` folder into your Odoo `addons`
   directory.
2. Restart the Odoo service.
3. Open **Apps**, click **Update Apps List**, then search for
   *Construction Management Advance*.
4. Click **Install**.

After installation a new top-level **Construction** menu appears in the main
navigation bar.

---

## Main Menu Overview

The **Construction** menu groups every feature of the module:

- **Dashboard** — the Project Financial Control Center: live KPIs and status
  counters across the whole business.
- **Job Costs** — plan and track project costs (Job Cost Sheets).
- **Projects** — the standard Odoo projects, scoped for construction use.
- **Job Orders** — on-site work orders and their execution progress.
- **Estimations** — priced estimates (BOQ) built from cost sheets.
- **Sub Contractors** — the subcontractor directory and their job orders.
- **Materials / BOQ** — material requisitions and their procurement flow.
- **Configuration** — master data: Job Types, Timesheet Entry Types and
  Public Holidays.

Every main screen shows a short title and description at the top so users
always know what the screen is for.

---

## Core Screens

### Dashboard — Project Financial Control Center

A single control center that reads live data from across the module. It shows:

- **Financial tiles:** Contracts Value, Project Income, Total Cost, Materials,
  Labour, Overhead and active Workers.
- **Status panels:** Job Cost Sheets, Job Estimations, Job Orders and Purchase
  Requisitions — each broken down by state (Draft, Confirmed, Approved,
  Completed, and so on).
- **Global filters:** Project, Customer and a From/To date range. Every tile and
  panel updates instantly when a filter changes. Use **Clear** to reset.

Clicking any tile or status counter opens the underlying list, already filtered
to the same scope.

### Job Cost Sheet

The planning and cost-control document for a project. It captures planned versus
actual cost across five categories, each in its own tab:

- **Materials**
- **Labour**
- **Other Costs**
- **Replacement Items**
- **Equipment**

Key points:

- Planned totals come from planned quantity multiplied by unit cost.
- Actual figures are pulled automatically from real Purchase Orders, posted
  Vendor Bills and Timesheets, so the sheet always reflects reality.
- A **Cost Status** indicator flags each sheet and line as *On Cost*,
  *At Risk* (75%–100% of plan) or *Over Cost*.
- Smart buttons give one-click access to related Purchase Orders, Timesheets,
  Vendor Bills, Cost Lines and Estimations.
- When approved, use **Create Estimation** to generate a priced estimate from
  the sheet's lines.

### Job Estimation (BOQ)

A priced estimate generated from a Job Cost Sheet. Estimation lines carry the
product **sale price** (not cost), split across the same five category tabs.
Once fully approved, use **Create Quotation** to generate a standard Odoo Sale
Order for the customer.

### Job Order

On-site work orders used to organize and track construction activities. Each
order moves through its own lifecycle and reports progress back to the
dashboard.

### Sub Contractors

A directory of subcontractors with their contact details and the job orders
linked to each one.

### Purchase Requisition (Materials / BOQ)

Raise material requests, route them through approval, and convert approved
requests into internal pickings and purchase orders. Each requisition line can
be linked back to a Job Cost Sheet and cost line for full cost traceability.

---

## The Approval Workflow

Job Cost Sheets and Job Estimations share a three-level approval chain:

```
Draft → Confirmed → PM Approved → FM Approved → GM Approved → (Done / Quotation)
```

- **PM Approved** — Project Manager approval.
- **FM Approved** — Financial Manager approval.
- **GM Approved** — General Manager approval (final).

At each step the system raises an activity for the users who hold the matching
role, so the right person always knows an approval is waiting. A single trusted
user may hold more than one role when the business needs it.

**Delegation:** when the General Manager is away, an active GM **delegate**
(configured on the GM's user record with a valid From/To window) can perform the
GM approval in their place.

Purchase Requisitions follow their own approval chain:

```
New → Waiting GM Approval → Waiting Purchase Manager Approval → Approved → Picking / PO Created → Received
```

---

## Configuration

Open **Construction → Configuration**:

- **Job Types** — reusable classifications for cost lines (Material, Labour,
  Other Costs, Replacement Items, Equipment). Selecting a Job Type on a cost
  line keeps its category consistent.
- **Timesheet Entry Types** — categories used when recording timesheets against
  a cost sheet.
- **Public Holidays** — the Saudi public-holiday calendar. Remaining-duration
  calculations exclude Fridays and any holiday configured here, so month/day
  countdowns reflect real working time.

---

## Typical End-to-End Flow

1. Create a **Job Cost Sheet** for the project and fill in the cost lines across
   the five tabs.
2. Move it through the approval chain: **Confirm → PM → FM → GM**.
3. From the approved sheet, click **Create Estimation** to produce a priced BOQ.
4. Approve the estimation through the same chain, then **Create Quotation** to
   generate the customer Sale Order.
5. As the project runs, raise **Purchase Requisitions** and record
   **Timesheets** against the sheet. Actual costs update automatically.
6. Watch overall performance in the **Dashboard**, and use the Cost Status
   indicators to catch any sheet drifting *At Risk* or *Over Cost* early.

---

## Roles & Access

The module ships with dedicated security groups:

- **Construction User** — day-to-day users: create and edit cost sheets,
  estimations, requisitions and timesheets.
- **Construction Manager** — full management access, including cancel/reset and
  the ability to mark records done.

Approval-role rights (PM / FM / GM) are assigned on the user record and control
who may perform each approval step.

---

## Support

For questions, configuration help or feature requests, please contact the
module author through your Odoo Apps Store purchase page.
