# Readiness assessment

[한국어](checklist.ko.md)

27 questions about whether AI can do real work in your company. There is no score. The purpose is to **decide what to do next**.

**How to use it**

1. Answer with three people: one from the business, one from IT, one who leads AI. Answer separately first. The questions where you disagree are the useful ones.
2. Answer yes, partly, or no. "Yes" means you can show the evidence now.
3. From the "no" answers, pick **three** that block the work you want to do this quarter.

### A. People already using it

| # | Question | Evidence | Answer |
|---|---|---|---|
| 1 | Does the team leading AI use it every day for its own work? | Work finished with AI last week | |
| 2 | Can a colleague reuse a method that worked? | Shared skills, prompts, or tools | |
| 3 | Are AI mistakes recorded and prevented? | [Incident log](../templates/incident-log.md) | |

### B. Agent runtime and identity

| # | Question | Evidence | Answer |
|---|---|---|---|
| 4 | Can you tell who used what, for every AI call? | Audit records | |
| 5 | Does an agent see only the tools that fit the question? | Tool sets by domain | |
| 6 | Does every agent have a named owner? | [Agent registry](../templates/agent-registry.yaml) | |

### C. Connection to company systems

| # | Question | Evidence | Answer |
|---|---|---|---|
| 7 | Does an agent read only what the person asking may read? | A record of a denied call, [permission matrix](../templates/permission-matrix.md) | |
| 8 | Are "none", "failed", and "not allowed" different results? | [Tool result contract](../templates/tool-result.md) | |
| 9 | Do writes run only after a person approves? | [Approval policy](../templates/approval-policy.md), approval records | |

### D. Data you can rely on

| # | Question | Evidence | Answer |
|---|---|---|---|
| 10 | Is loaded data compared with its source? | Row counts and totals | |
| 11 | Does someone find out when a refresh stops? | Alert and owner | |
| 12 | Do the tables AI reads describe meaning and units? | [Data source catalog](../templates/data-source-catalog.yaml) | |

### E. Company knowledge

| # | Question | Evidence | Answer |
|---|---|---|---|
| 13 | Are different names for the same thing linked? | Name mapping | |
| 14 | Are relationships between things defined, such as equipment, process, and product? | Definitions and owners | |
| 15 | Are expert decision criteria written down, with reasons? | [Context specification](../templates/context-spec.md) | |

### F. Evaluation

| # | Question | Evidence | Answer |
|---|---|---|---|
| 16 | Do you have test questions from real work? | [Evaluation dataset](../templates/evaluation-dataset.yaml) | |
| 17 | Do some of them require "I don't know" or a refusal? | Those cases | |
| 18 | Is the full set run again after every change? | Before and after results | |

### G. Direction

| # | Question | Evidence | Answer |
|---|---|---|---|
| 19 | Has the company named the problems it wants AI to solve? | A list agreed by leadership | |
| 20 | Can teams try things on their own? | Accounts, training, data access | |
| 21 | Is there a way to choose between ideas? | [Use case selection](../templates/use-case-selection.md) | |

### H. Leadership

| # | Question | Evidence | Answer |
|---|---|---|---|
| 22 | Do department heads use AI themselves? | Work they changed | |
| 23 | Do departments know how long their work takes? | Task list with times | |
| 24 | Is someone responsible for shared foundations? | [Roles](../templates/roles.md) | |

### I. Life after launch

| # | Question | Evidence | Answer |
|---|---|---|---|
| 25 | Does every app built by business users have an owner and a tier? | [App tiers](../templates/app-tiers.md) | |
| 26 | Can you say where tokens go and what changed? | [Token budget](../templates/token-budget.md) | |
| 27 | Are unused agents found and retired? | [Lifecycle](../templates/agent-lifecycle.md), last retired agent | |

## Reading the result

| Pattern | Start here |
|---|---|
| A, G, and H are mostly "no" | Do not build a platform yet. Change one task with one team. |
| A is "yes", C and D are "no" | People use AI well alone, but it cannot reach company work. Connect one system that people often ask about. |
| C and D are "yes", E and F are "no" | You get answers that nobody can rely on. Write ten evaluation cases. |
| Only I is "no" | Adoption is working. Name owners before it grows further. |
| **7 or 9 is "no", and agents already reach company systems** | **Fix this first, whatever the rest says.** |

This reading is a practitioner's opinion, not the result of a study. Your order may differ.

Next: [reference architecture](../docs/architecture.md) for the design, [templates](../templates) for the working documents.
