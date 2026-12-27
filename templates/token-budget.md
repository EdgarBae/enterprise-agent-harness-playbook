# Token and Cost Budget

**Purpose:** put AI spend where it matters and still give everyone room to learn.
**Use when:** more than one team shares a budget, or people start hitting limits.
**Owner:** the AI lead allocates. Project owners and team leads manage their lines.

| | Project budget | Everyday budget |
|---|---|---|
| **Goal** | Concentrate on work with high impact | Widen the number of people who can use AI well |
| **Unit** | Project | Team |
| **Set by** | What will be built, and by when | Headcount and actual use |
| **Managed by** | Project owner | Team lead |
| **At the end** | Return what is left and move it to the next project | Adjust from actual use |
| **Ask** | What changed for the money? (*Return on Token*) | How much work got done? (*Task per Token*) |

*Return on Token* and *Task per Token* are working names used in this repository, not industry standards. Task per Token is still an idea: "one task" is hard to count consistently, and we have not used it in practice.

## Example (fictional amounts)

| Line | Type | Owner | Period | Budget | Alert at | At the limit | Spent | What changed |
|---|---|---|---|---|---|---|---|---|
| maintenance-ai-project | Project | Maintenance manager | 2031 Q1 | 3,000 | 80% | Owner approves more, or it stops | 1,900 | Monthly plan is ready 2 days earlier |
| finance-team | Everyday | Finance team lead | Monthly | 400 | 80% | Falls back to a cheaper model | 120 | |
| evaluation-runs | Shared | Agent operations | Monthly | 500 | 70% | Nightly runs become weekly | 310 | |

## Your budget

| Line | Type | Owner | Period | Budget | Alert at | At the limit | Spent | What changed |
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |

## Ask every month

- [ ] Did any project stop because it ran out?
- [ ] Which teams barely use it? Is there no need, or does nobody know how?
- [ ] How many people still use what was built last quarter?
- [ ] Are scheduled jobs or evaluation runs spending more than expected?
- [ ] Is an expensive model doing work that a cheaper one passes in evaluation?

Heavy use is not good use, and light use is not thrift. Do not publish usage rankings.
