# Agent Lifecycle Management

**Purpose:** agree on what each stage allows, and what moves an agent to the next one.
**Use when:** a second agent appears. With only one, the registry is enough.
**Owner:** agent operations.

| Stage | What it may do | To enter | Leaves when |
|---|---|---|---|
| **Proposed** | Nothing | A named owner and a real task | Approved or dropped |
| **Pilot** | Interactive use by named users. No schedules. Half the normal budget | Permissions tested, first 10 evaluation cases pass | Release checklist signed, or 90 days pass |
| **Active** | Everything in its registry entry | Release checklist signed | Suspended or retired |
| **Suspended** | Nothing. It tells users that it is suspended and whom to ask | Anyone on the suspend list decides | Cause fixed and evaluation passed, or retired |
| **Retired** | Nothing. Removed from every list | Owner agrees, or no owner is found in 30 days | Final |

The time limits are examples.

## Suspend immediately when

- It shows data to someone who should not see it
- It takes an action without the required approval
- Audit records stop
- Its owner leaves and there is no backup

Suspend first, investigate second. Lifting a suspension is cheap.

## Change control

| Change | Evaluation | Release checklist |
|---|---|---|
| Wording of an answer | Affected cases | No |
| Prompt, rule, or data source | Full set | Short version: items 4 to 8 |
| Model or model version | Full set, compared with the previous model | Short version, plus cost |
| New tool or wider permission | Full set, plus new cases | Full |

## Retirement

- [ ] Users were told, and know what to use instead
- [ ] Schedules and triggers removed
- [ ] Service identities, credentials, and permissions revoked
- [ ] Tools that nobody else uses retired as well
- [ ] Memory and temporary data deleted under the retention policy
- [ ] Audit records kept under the retention policy
- [ ] Budget returned

## Example history (fictional)

| Agent | Date | From | To | Reason | Decided by |
|---|---|---|---|---|---|
| maintenance-planner | 2031-02-01 | Proposed | Pilot | Owner named, 10 of 10 cases passed | Maintenance manager |
| report-writer | 2031-03-05 | Active | Suspended | Owner changed teams, no backup | Agent operations |
| report-writer | 2031-04-04 | Suspended | Retired | No new owner in 30 days | Agent operations |
| | | | | | |
