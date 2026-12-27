# Templates

[한국어](README.ko.md)

Each file states its purpose, when to use it, and who owns it, with a fictional example filled in. Copy it, delete the example, and keep only the fields that someone will maintain. Korean versions are in [ko/](ko). They are adaptations for Korean readers, so some examples differ.

You do not need all of them on day one.

| When | Template |
|---|---|
| **Choosing the work** | [Use case selection](use-case-selection.md), [Roles](roles.md) |
| **Designing** | [Context and knowledge specification](context-spec.md), [Data source catalog](data-source-catalog.yaml), [Tool registry](tool-registry.yaml), [Tool result contract](tool-result.md), [Permission matrix](permission-matrix.md), [Approval policy](approval-policy.md) |
| **Releasing** | [Evaluation dataset](evaluation-dataset.yaml), [Release checklist](release-checklist.md) |
| **Operating** | [Agent registry](agent-registry.yaml), [Lifecycle](agent-lifecycle.md), [Incident log](incident-log.md), [Token and cost budget](token-budget.md), [App tiers](app-tiers.md) |

**For a first agent, start with four:** context specification, permission matrix, evaluation dataset, and incident log.

The files refer to each other by id. An agent in the registry lists tools from the tool registry, sources from the data source catalog, a policy from the approval policy, and a line in the budget. The examples follow one fictional agent, `maintenance-planner`, through most of the files.
