# App Tiers

**Purpose:** give apps built by business users enough control without reviewing everything.
**Use when:** people outside IT start building apps with AI and sharing them.
**Owner:** the AI team, with IT and security.

> A proposal, not a standard. Tiers depend on **who uses the app** and **what happens when it stops**.

| | Personal | Department | Company |
|---|---|---|---|
| **Users** | The author and close colleagues | One department | Several departments, or work that must not stop |
| **Owner** | Author | Person named by the department, plus a backup | Business department and IT together |
| **To start** | No review | Department head agrees | Data, security, and operations reviewed |
| **To change** | Freely | A second person checks | Test and approve, then release |
| **When it stops** | Author fixes it | Owner fixes it | Restored within an agreed time, with a manual fallback |

## Choose a tier

1. If it stops for a day, does work stop in several departments or the company? **Company**
2. Does anyone other than the author rely on it for work? **Department**
3. Otherwise, **Personal**

Move up one tier if the app handles personal or sensitive data, or writes to a business system, even with few users.

## App list

| App | Tier | Owner | Backup | Data used | Last used | Next check |
|---|---|---|---|---|---|---|
| *Example: shift handover notes* | *Department* | *Shift supervisor* | *Deputy supervisor* | *Handover notes* | *2031-03-14* | *2031-06-01* |
| | | | | | | |

Check the tier again when users increase, the owner moves, or nobody has used the app for 90 days.
