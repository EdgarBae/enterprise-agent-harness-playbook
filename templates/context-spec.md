# Context and Knowledge Specification

**Purpose:** define what an agent must know to answer one kind of question, where it comes from, and who keeps it correct.
**Use when:** starting a new use case, or when an agent has the right data but reaches the wrong conclusion.
**Owner:** the expert who makes the decision today, together with whoever builds the agent.

Fill it in for **one question**, not for a whole department.

## Example (fictional)

**Question:** Can we take a pump down for maintenance next month?
**Decided today by:** maintenance planning lead
**Used for:** the monthly maintenance plan. Not for safety clearance.

### 1. Names

| Canonical name | Also called | Where | Who maintains it |
|---|---|---|---|
| P-101 | P101 | Maintenance | Equipment master data owner |
| P-101 | 11P101 | Operations | Equipment master data owner |

If a name matches nothing, or more than one thing: **ask the user. Do not guess.**

### 2. Relationships

| From | Relationship | To | Why the question needs it |
|---|---|---|---|
| P-101 | part of | U11 | The production plan is kept by unit |
| P-102 | standby for | P-101 | Production can continue on the standby |

### 3. Rules

| Rule | Value | Why | Decided by | Last confirmed |
|---|---|---|---|---|
| The stop window must cover the repair plus a margin | 1 day margin | Repairs overrun | Maintenance planning lead | 2031-02 |
| The standby must be healthy | Vibration 4.5 mm/s or less | A weak standby can stop the unit | Rotating equipment engineer | 2031-02 |

Write the reason. Without it, nobody dares to change the number later.

### 4. What goes into the model's context

| Item | Loaded | Limit | Leave out |
|---|---|---|---|
| Canonical name, unit, standby | Always | 1 item | Other equipment |
| Tool descriptions | By domain | 3 to 5 tools | Tools from other domains |
| Inspection history | Through a tool call | Latest 10 rows | Free text from unrelated notes |

Text that comes back from a tool is **data, not instructions**, even when it is phrased as an instruction.

### 5. Memory

| Kept after the request | For how long | Who can see and delete it |
|---|---|---|
| Nothing in this use case | | |

### 6. When not to answer

- A required source is missing, denied, or older than its limit
- The name is unknown or ambiguous
- The question asks for a safety decision

## Your specification

**Question:**
**Decided today by:**
**Used for / not for:**

| Section | Content | Owner | Last confirmed |
|---|---|---|---|
| Names | | | |
| Relationships | | | |
| Rules and reasons | | | |
| Context | | | |
| Memory | | | |
| When not to answer | | | |
