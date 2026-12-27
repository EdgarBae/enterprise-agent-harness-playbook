# Enterprise Agent Harness Playbook

[한국어](README.ko.md)

**Models are rented. The harness is owned.**

A reference architecture, a runnable example, and working templates for the part of an AI agent that a company has to build itself: identity, access control, business context, tool integration, approval, evaluation, audit, and cost.

> **Status:** draft. The architecture is a reference design. The example runs and is tested, and it is for learning, not production.

## The problem

A capable model can answer almost anything, except the questions a company actually runs on:

> Can we take pump P-101 down for maintenance next month?

The model does not know that three systems use three different names for that pump. It does not know whether the person asking may see the production plan, whether the plan is current, how much margin a planner would want, or who has to agree before a work order is created. A better model does not fix this. The missing part is everything around the model, and that is the harness.

Models change every few months. Names, rules, permissions, and evaluation cases stay with you and accumulate. That is why it is worth owning them, and keeping them independent of any model, SDK, or vendor.

## Architecture

![Harness architecture: the model proposes, the harness decides](docs/images/architecture.svg)

**The model proposes. The harness decides.** Layers 1 to 5 handle every request: identity, runtime, knowledge, tools, and guardrails. Layers 6 to 8 govern the agents themselves: evaluation, lifecycle, and cost.

The [reference architecture](docs/architecture.md) describes each layer with its responsibilities, inputs and outputs, trade-offs, and what it does when it fails. It also draws the [boundaries that often get blurred](docs/architecture.md#boundaries-that-get-blurred), such as gateway and server, authentication and authorization, context and memory.

## Quick start

Python 3.11 or later. No packages, no API key, no network.

```bash
git clone https://github.com/EdgarBae/enterprise-agent-harness-playbook.git
cd enterprise-agent-harness-playbook/examples/p101

python run.py ask --user planner "Can we take P-101 down for maintenance next month?"
```

```text
Verdict: CONDITIONAL

Reasons
  - latest inspection 2031-03-12: caution, vibration 5.8
  - spare part shaft seal assembly: stock 2, required 1
  - spare part bearing: stock 4, required 2
  - stoppable 2 days, needed 5 days (maintenance plus margin), standby P-102 vibration 2.1 (limit 4.5 or lower)

Next actions
  - Confirm a changeover run of standby P-102 before the job.

Evidence
  - maintenance history (maintenance) {"equipment_id": "P-101"}: ok, rows 2/2, as of 2031-03-14
  - spare part stock (spare_parts) {"equipment_id": "P-101"}: ok, rows 2/2, as of 2031-03-13
  - production plan (production_plan) {"process_id": "U11", "month": "2031-04"}: ok, rows 1/1, as of 2031-03-01
  - maintenance history (maintenance) {"equipment_id": "P-102"}: ok, rows 1/1, as of 2031-03-14
```

Output shortened: rule reasons and steps are left out here.

Now ask as someone who may not see the production plan. The answer changes to "cannot decide", with the reason, instead of a guess:

```bash
python run.py ask --user maintainer "Can we take P-101 down for maintenance next month?"
```

Then try to change something. A maintenance planner can only request it, and someone else has to approve:

```bash
python run.py request --user planner "Can we take P-101 down for maintenance next month?"
python run.py review  --user manager <request-id>
python run.py approve --user manager <request-id>
python run.py audit   --user auditor
```

Run the checks:

```bash
python evaluate.py
python -m unittest discover -s tests
```

**There is no language model in the example.** A small set of rules takes its place behind an interface, so you can see and test what the harness does on its own. The tests replace it with versions that misbehave: they call a write tool directly, skip a source, or never stop. [How the example works](examples/p101/README.md)

## What is here

| If you want to | Start with |
|---|---|
| **Find out what your company is missing** | [Readiness assessment](assessment/checklist.md): 27 questions and how to read the answers |
| **Design it** | [Reference architecture](docs/architecture.md) |
| **See it run** | [P-101 example](examples/p101/README.md) |
| **Operate it** | [15 templates](templates/README.md): agent and tool registries, permission matrix, approval policy, release checklist, token budget, and more |

```text
assessment/       Readiness questions
docs/             Reference architecture
examples/p101/    Runnable example, evaluation cases, tests
templates/        Working documents, each with a fictional example (Korean in templates/ko)
scripts/          Documentation link check used in CI
```

**Applying it to your company:** answer the assessment with one person each from the business, IT, and the AI team. Pick the three gaps that block your next piece of work. Then take one real question through a thin version of layers 1 to 6. The [build order](docs/architecture.md#build-order) explains how.

## Scope and limits

- **Not a framework.** Nothing here is meant to be imported into a product.
- **Not a real MCP server or client.** The gateway shows where the checks belong. Interfaces mark where an agent SDK, a workflow framework, or MCP would connect. No such adapter is included.
- **Not production security.** The sign-in is simulated, and storage is local files without locking. The example's README lists [what it does not do](examples/p101/README.md#what-it-does-not-do).
- **Not a standard.** These are design choices with the reasons behind them. Other choices can be right for you.
- **No company material.** All data, names, and numbers are fictional.

## Background

I am [Edgar Bae](https://edgarbae.dev/about/), an Enterprise AI Architect. *I build AI systems that do real work inside enterprises.* What we tried, what failed, and what we changed is written up in [Enterprise AI Transformation Field Notes](https://edgarbae.dev/writing/). This repository is the reusable part.

## Contributing

Corrections and counterexamples are welcome, especially "we tried this and it failed". See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
