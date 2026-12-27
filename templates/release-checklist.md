# Agent Release Checklist

**Purpose:** decide whether an agent, or a change to one, may reach users.
**Use when:** first release, and any change to the model, prompt, tools, rules, permissions, or data sources.
**Owner:** the agent's owner fills it in. Someone who did not build the agent signs it.

Evidence means a link or a record. "Yes" is not evidence.

| # | Check | Tier | Evidence |
|---|---|---|---|
| 1 | Owner and backup owner are named, and both agreed | All | |
| 2 | Registry entry is current | All | |
| 3 | The people who will use it have tried it on their own work | All | |
| 4 | Evaluation passed for this exact version | Department, company | |
| 5 | Every authorization and must-refuse case passed | All | |
| 6 | Permission matrix was tested with real roles, including denied cases | All | |
| 7 | Every write action follows the approval policy | All | |
| 8 | Text inside data or documents cannot trigger an action (tested) | All | |
| 9 | Audit records exist for a sample of real calls | All | |
| 10 | Limits on steps, tool calls, and spend are set | All | |
| 11 | The suspend switch was used once in a test | Department, company | |
| 12 | The previous version can be restored, and someone has tried it | Department, company | |
| 13 | Users can see that it is an AI, what it is not for, and where to report problems | All | |
| 14 | A manual way to do the work exists if the agent stops | Company | |

**A "no" on 5, 6, 7, or 8 stops the release.** Other gaps can ship with a named person and a date.

## Example record (fictional)

| Agent | Version | Change | Decision | Open items | Signed by | Date |
|---|---|---|---|---|---|---|
| maintenance-planner | 0.3 | Added work order requests | Not yet. Stays in pilot | 12: restore test, platform on-call, 2031-03-20 | Maintenance manager | 2031-03-12 |
| | | | | | | |

## After release

- [ ] Day 1: open the live agent, ask three known questions, and read the audit records
- [ ] Week 1: review failures, denials, and unanswered questions with a user
- [ ] Month 1: compare results and cost with the reason it was approved
