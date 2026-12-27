# Agent Permission Matrix

**Purpose:** show who can do what through agents, in a form that a business owner can read and sign.
**Use when:** designing access for a new agent or tool, and at every access review.
**Owner:** the data or system owner approves. The platform team implements.

Three rules come before the table.

1. **Default deny.** A blank cell means no.
2. **The narrowest one wins.** Effective access is what the *user*, the *agent*, and the *tool* all allow. An agent never adds access its user does not have.
3. **Scope is part of the permission.** "Can read production plans" is incomplete until you say for which units.

## Example (fictional)

| Role | get_maintenance | get_spare_parts | get_production_plan | create_work_order | Audit log | Scope |
|---|---|---|---|---|---|---|
| Maintenance planner | Read | Read | Read | Request | | Assigned units |
| Maintainer | Read | Read | | | | Assigned units |
| Maintenance manager | Read | Read | Read | Approve | | Assigned units |
| Auditor | | | | | Read | All |

`Request` means the person can ask for the action. `Approve` means they can release someone else's request. Nobody approves their own.

## Agents without a user

Scheduled and event-driven agents have no signed-in person. Give each one a separate identity.

| Agent | Service identity | Allowed tools | Scope | Accountable person | Expires |
|---|---|---|---|---|---|
| *Example: stale-data checker* | *svc-stale-check* | *get_maintenance (read)* | *All units, metadata only* | *Data platform lead* | *2031-09-30* |
| | | | | | |

## Your matrix

| Role | Tool | Tool | Tool | Scope | Approved by | Date |
|---|---|---|---|---|---|---|
| | | | | | | |

## Test it, do not only write it

- [ ] For each role, one allowed call succeeds
- [ ] For each role, one forbidden tool is denied
- [ ] For each scoped role, one out-of-scope resource is denied
- [ ] After a role is removed, the next call is denied, even with a session that is still open
- [ ] An answer built from several sources contains nothing the user could not open directly
