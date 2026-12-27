# Reference architecture

[한국어](architecture.ko.md)

An enterprise agent harness is everything between a language model and the systems a company runs on. The model decides what to try next. The harness decides who is asking, what they may see, which actions are allowed, whether the evidence is good enough, and what gets recorded.

This is a **reference design**. It does not describe any particular company's systems, and not every part of it is implemented here. [What the example implements](#what-the-example-implements) lists exactly what runs.

- [The whole picture](#the-whole-picture)
- [One question, end to end](#one-question-end-to-end)
- [Layers](#layers)
- [Boundaries that get blurred](#boundaries-that-get-blurred)
- [What the example implements](#what-the-example-implements)
- [Build order](#build-order)

## The whole picture

![Harness architecture with eight layers](images/architecture.svg)

Layers 1 to 5 sit in the path of every request. Layers 6 to 8 do not answer questions. They decide whether an agent may be released, how much it may spend, and when it has to stop.

## One question, end to end

> Can we take P-101 down for maintenance next month?

| Step | Layer | What happens | What goes wrong without it |
|---|---|---|---|
| 1 | Identity | Verify the caller's token and load current roles and scope | Everyone gets the agent's own access |
| 2 | Runtime | Route to maintenance planning and expose only its tools | The model picks a plausible but wrong tool |
| 3 | Knowledge | Map `P-101` to its name in each system, then to its process unit | "No history found" for a pump with years of history |
| 4 | Gateway | Validate arguments, check permission, record, call | Restricted production data leaks into the answer |
| 5 | Guardrails | Reject missing, stale, future-dated, or truncated evidence, then apply the decision rules | A confident answer built on last quarter's plan |
| 6 | Approval | A different, authorized person approves the exact work order | The agent schedules a shutdown because a sentence sounded like a yes |
| 7 | Audit | Write a tamper-evident record of each attempt and result | Nobody can reconstruct what happened |
| 8 | Evaluation | Replay known questions before every change | Quality drops and users are the first to notice |

[examples/p101](../examples/p101) runs this path without a model or a network.

## Layers

### 1. Identity and access control

| | |
|---|---|
| **Problem** | An agent with one powerful service account gives every user that account's access. |
| **Responsibility** | Authenticate the caller. Carry that identity through every call. Decide access per tool and per resource. |
| **Input and output** | Token → verified principal. Principal, tool, and resource → allow or deny with a reason. |
| **Works with** | The runtime receives a principal, never a user name. The gateway asks for a decision on each call. |
| **Design notes** | Deny by default. Look up roles at decision time so revocation does not wait for a token to expire. Tool-level permission is rarely enough: scope by plant, business unit, or customer. Scheduled agents have no user present, so give each one its own narrow identity and a named owner. |
| **On failure** | Fail closed. If identity or policy is unavailable, nothing runs. |

### 2. Agent runtime and orchestration

| | |
|---|---|
| **Problem** | A model with every tool and no limits picks wrong tools, loops, and spends without bound. |
| **Responsibility** | Route the request, expose a small tool set, run the model-tool loop, enforce limits, assemble the answer. |
| **Input and output** | Principal and question → answer, trace, and usage. |
| **Works with** | Pulls context from layer 3 and sends every tool call through layer 4. It has no direct path to a system. |
| **Design notes** | The loop itself is a commodity: use an SDK or framework. Routing, tool exposure, and context assembly are specific to your company: keep them outside the SDK. Start with one agent. Split only when tools, permissions, or owners differ. If routing is unsure, widen the tool set or ask. |
| **On failure** | Stop at the limit and say what was not checked. Never turn a partial run into a full answer. |

### 3. Enterprise context and knowledge

| | |
|---|---|
| **Problem** | Each system has its own name for the same pump, and the rule for "can we stop it" lives in someone's head. |
| **Responsibility** | Resolve names, follow relationships, supply definitions and decision rules, and describe data sources well enough to choose between them. |
| **Input and output** | Words in the question → canonical entities, related entities, applicable rules, candidate sources. |
| **Works with** | Feeds the runtime. Gives layer 1 the resource scope, such as which unit a pump belongs to. Gives layer 5 its rules. |
| **Design notes** | Fix names first. Nothing else works until identifiers line up. People own concepts and rules, and pipelines link the instances. Put meaning, unit, grain, and refresh time next to every column an agent reads. Do not build an ontology for single-value lookups. It earns its cost on questions that cross systems. |
| **On failure** | An unknown or ambiguous name is a question back to the user, not a guess. |

### 4. Tool integration and MCP

| | |
|---|---|
| **Problem** | When each tool does its own login, permission check, and logging, one of them will miss something. |
| **Responsibility** | One entry point that validates arguments, enforces access, records the call, and normalizes the result. |
| **Input and output** | Tool call and principal → a [tool result](../templates/tool-result.md) that separates `ok`, `empty`, `denied`, `error`, and `approval_required`. |
| **Works with** | Called by the runtime. Asks layer 1 for access. Hands writes to layer 5. |
| **Design notes** | "Nothing found" and "could not check" must never look the same. Report truncation. Do not forward the caller's token to downstream servers: the [MCP security guidance](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices) prohibits token passthrough. Treat tool descriptions and tool output as untrusted input. The gateway is a single point of failure, so run more than one instance. |
| **On failure** | Return `error` without internal details. Retry reads only within limits. Never blindly retry a write. If the call cannot be recorded, do not make it. |

### 5. Guardrails and human-in-the-loop

| | |
|---|---|
| **Problem** | A prompt that says "always ask before changing data" is a request, not a control. |
| **Responsibility** | Check evidence before a conclusion. Classify actions by risk. Hold risky ones until an authorized person approves the exact action. |
| **Input and output** | Results and rules → verified findings. Proposed write → pending request → approved, rejected, expired, or stale. |
| **Works with** | Uses rules from layer 3 and access from layer 1. Releases approved writes through layer 4. |
| **Design notes** | Bind approval to the arguments, the requester, and the evidence, not to a sentence in a chat. Requester and approver are different people. Check again at execution time, because permission and data may have changed. Do not send everything for approval: people who approve fifty requests a day stop reading them. See the [approval policy](../templates/approval-policy.md). |
| **On failure** | No approval means no action. After a write with an unknown outcome, check the target system before trying again. |

### 6. Evaluation and observability

| | |
|---|---|
| **Problem** | "The tool call succeeded" says nothing about whether the work was done correctly. |
| **Responsibility** | Evaluation measures correctness against known answers. Observability explains what happened in a run. Audit proves who did what. |
| **Input and output** | Cases and expected results → pass or fail by category. Live runs → traces, metrics, audit records. |
| **Works with** | Reads from every layer. Blocks releases in layer 7. |
| **Design notes** | Take questions from real work and answers from the source system, not from a model. Include cases where the right behavior is to refuse, ask, or say "I can't tell". Sort failures by cause (tool, data, knowledge, model, source system, correct refusal), because each has a different owner. If a model does the grading, check the grader against human judgments. |
| **On failure** | A failed evaluation blocks the release. Losing traces degrades debugging. Losing the audit log stops execution. |

### 7. Agent lifecycle and governance

| | |
|---|---|
| **Problem** | Agents are easy to create. A year later nobody knows who owns them or whether anyone still uses them. |
| **Responsibility** | Register, review, release, monitor, suspend, and retire agents, tools, and data sources. |
| **Input and output** | A proposed agent → a registry entry with an owner, permissions, evaluation evidence, budget, and review date. |
| **Works with** | Grants what layer 1 enforces. Uses evidence from layer 6 and limits from layer 8. |
| **Design notes** | Match the review to the impact, so that small personal tools stay easy to build. Suspension must be a switch that someone on call can use, not a deployment. Retirement includes credentials, schedules, and permissions, not only the user interface. See [lifecycle](../templates/agent-lifecycle.md). |
| **On failure** | No owner means suspend, then retire. |

### 8. Cost and resource management

| | |
|---|---|
| **Problem** | Equal limits leave some teams with unused budget while high-value work runs out. |
| **Responsibility** | Attribute usage to an agent, team, and project. Set limits. Compare spend with results. |
| **Input and output** | Usage records and budgets → alerts, throttling, and reallocation. |
| **Works with** | Limits are enforced in layer 2 and reviewed in layer 7. |
| **Design notes** | Fund two things on purpose: concentrated budgets for high-impact projects and a broad budget so more people learn. Watch unattended jobs and evaluation runs, which can cost more than interactive use. Choose the model by task and write down why. Do not rank people by tokens. See the [token budget](../templates/token-budget.md). |
| **On failure** | Warn first, then slow down or stop non-critical work. Decide in advance which agents may exceed a limit, and who can approve it. |

## Boundaries that get blurred

### Model and harness

| Model (rented) | Harness (owned) |
|---|---|
| Interprets the question | Establishes who asked |
| Proposes which tool to call | Decides whether that call may run |
| Drafts an explanation | Decides whether the evidence supports a conclusion |
| Can be swapped or upgraded | Keeps the names, rules, permissions, and evaluation cases |

A useful test: if the model did the worst thing it could with the tools it can see, what would stop it? If the answer is "the prompt", the control is missing.

### Agent and tool

An **agent** chooses steps toward a goal. Its behavior varies, so you evaluate it. A **tool** does one defined operation with typed inputs and outputs. It should behave predictably, so you test it. Calculations and business rules belong in tools or in the harness, not in the agent's reasoning.

### MCP gateway and MCP server

| Gateway | Individual server |
|---|---|
| Company-wide concerns: caller identity, access policy, routing, limits, audit | One system's concerns: queries, field mapping, units, error translation |
| Owned by the platform team | Owned by the team that knows the system |
| Does not know what a vibration limit means | Does not decide company-wide access policy |

A server still authenticates the gateway and applies its own limits. The gateway is not a reason to leave a server open on the network. MCP standardizes how tools are described and called. It does not define a gateway: that is an architectural choice.

### Authentication and authorization

**Authentication** answers "who is this?" once per request. **Authorization** answers "may this person do this to that resource, now?" on every call. A valid login is not permission. The two also fail differently: an unauthenticated caller gets nothing, while an unauthorized call returns `denied`, so the agent can say what it was unable to check.

### Context and memory

**Context** is what the model sees for this request. It is assembled, used, and discarded. **Memory** is what persists between requests. It needs an owner, a retention period, access rules, and a way to correct or delete it. Company facts belong in the knowledge layer, not in an agent's memory, because memory can be wrong without anyone noticing.

### Evaluation, observability, and audit

| | Question | When | Retention |
|---|---|---|---|
| **Evaluation** | Is it correct? | Before a release, and on samples afterwards | With each version |
| **Observability** | What happened, and why was it slow or wrong? | Every run | Short, can be sampled |
| **Audit** | Who did what, and was it allowed? | Every access and action | Set by policy, never sampled |

### Human approval and automatic execution

| Action | Default |
|---|---|
| Read within the caller's own access | Automatic |
| Draft that only the caller can see | Automatic |
| Reversible write, limited to the caller's own work | Preview, then the caller confirms |
| Write that affects other people or a business system | A different authorized person approves |
| Irreversible, safety-related, or legally binding | The agent prepares. A person acts in the system of record. |

These are starting points, not universal rules. An action moves to a more automatic row only with evaluation evidence and a named owner who accepts the risk.

## What the example implements

| Layer | In `examples/p101` | Reference design only |
|---|---|---|
| 1. Identity and access | Signed demo tokens, roles and units checked on every call | Single sign-on, service identities, field-level rules |
| 2. Runtime | Routing, tool exposure, planning loop, step and call limits | A language model, multiple agents, streaming |
| 3. Context and knowledge | Name mapping, relationships, rules with reasons, freshness limits | Document search, memory |
| 4. Tool gateway | Validation, authorization, audit, one result shape, three local providers | MCP protocol, retries, timeouts, high availability |
| 5. Guardrails and approval | Evidence checks, rule-based verdict, two-person approval, re-check before running | Content filtering, approval inbox, escalation |
| 6. Evaluation and observability | Fixed cases, unit tests, step trace, hash-chained audit log | Metrics, dashboards, sampling of live use |
| 7. Lifecycle and governance | None | All. See [templates](../templates/README.md) |
| 8. Cost and resources | None beyond the call limits | All. See [templates](../templates/README.md) |

## Build order

You do not need all eight layers to begin. Take **one business question through a thin version of layers 1 to 6**, then widen.

1. Collect ten questions people already ask, with answers you can verify.
2. Connect only the tools those questions need. Include identity, access checks, and audit from the first tool. Adding them later means touching every tool again.
3. Run the ten questions and sort the failures by cause.
4. Fix name mismatches with a mapping table and missing criteria with written rules. Change the prompt last.
5. Run all ten again. Add the next question, then the first write action.
6. Register the agent, name an owner, and set a budget before the second team starts using it.
