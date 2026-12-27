# Incident Log

**Purpose:** record what an agent got wrong and make sure it cannot happen the same way again.
**Use when:** an agent gives a wrong answer that someone relied on, shows data it should not, or takes an action it should not. Log near misses too.
**Owner:** agent operations keeps the log. The agent's owner writes the entry. It is not a record of blame.

| Severity | Meaning | First action |
|---|---|---|
| S1 | Data exposed, or an unapproved or harmful action | Suspend the agent now, then investigate |
| S2 | A wrong answer was used in a decision | Tell the people affected, correct the decision |
| S3 | Wrong, but caught before use | Fix and add an evaluation case |

## Example entry (fictional)

| | |
|---|---|
| **ID / date / severity** | INC-004 / 2031-03-02 / S2 |
| **What happened** | The agent said P-101 had no maintenance history. It has four years of history. |
| **Who was affected** | One planner, one draft plan. Corrected the same day. |
| **How it was found** | A technician recognized the error. |
| **Trace** | trace id from the audit log |
| **Cause** | Knowledge: operations uses a different name, and the mapping was missing. |
| **Why nothing caught it** | The tool returned `empty`, and no evaluation case used an operations name. |
| **Fix** | Mapping added. The agent now says which names it searched. |
| **Prevention** | Evaluation case added with the operations name. |
| **Strength of prevention** | Automatic check |
| **Happened again?** | No, as of 2031-03-15 |

**Strength of prevention**, weakest to strongest: instruction in a prompt, automatic check, blocked by the harness. If the same incident comes back, move one step stronger. Do not write a longer prompt.

## Log

| ID | Date | Severity | What happened | Cause | Prevention | Strength | Case added | Again? |
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |

Cause: tool, data, knowledge, model, source system, permission, approval.
