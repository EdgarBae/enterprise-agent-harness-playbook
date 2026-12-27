# Human Approval Policy

**Purpose:** decide which actions an agent may take alone, which need a person, and what that person must see.
**Use when:** before the first tool that changes anything is connected.
**Owner:** the owner of the system being changed. The platform team enforces it.

A sentence in a prompt is not an approval control. The harness must be unable to run the action without one.

## 1. Classify the action

Answer in order. Stop at the first "yes".

| Question | Level |
|---|---|
| Is it irreversible, safety-related, or legally binding? | **AP-03** Agent prepares, a person acts in the system of record |
| Does it affect other people or a business system? | **AP-02** A different authorized person approves |
| Does it change or send anything beyond the requester's own private draft? | **AP-01** The requester confirms a preview |
| None of the above: reading, or a private draft | **AP-00** Automatic |

## 2. Define each level

| | AP-01 | AP-02 |
|---|---|---|
| **Approver** | The requester | An authorized person who is not the requester |
| **Valid for** | 10 minutes | 30 minutes |
| **Use** | Once | Once |
| **Checked again before running** | Permission | Permission of both people, and the evidence |
| **No response** | Nothing happens | Nothing happens. Tell the requester |

The times are examples. Set them by how quickly the underlying data changes.

## 3. What the approver sees

- [ ] The exact action and values, not a summary written by the model
- [ ] Who asked, and why
- [ ] The evidence, with dates
- [ ] What is uncertain
- [ ] What happens if it is wrong, and how to undo it

## 4. What the approval is bound to

Requester, tool, exact arguments, and evidence. **If any of them changes, the approval is void** and a new request is needed.

## Example (fictional)

| Action | Level | Approver | Preview shows | Undo |
|---|---|---|---|---|
| Create a work order | AP-02 | Maintenance manager for that unit | Equipment, month, conditions, evidence dates | Cancel the order |
| Send a summary to yourself | AP-01 | Requester | Full text | Not needed |
| Bypass a safety interlock | AP-03 | Not available to agents | | |

## Your actions

| Action | Level | Approver | Preview shows | Undo |
|---|---|---|---|---|
| | | | | |

## Check that approval still works

- [ ] How many requests does each approver get a day? Too many, and they stop reading
- [ ] How often is something rejected? If never, ask whether the step is still useful
- [ ] Pick five approvals. Can the approver explain them?
