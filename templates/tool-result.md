# Tool Result Contract

**Purpose:** give every tool the same result shape, so an agent can tell "there is none" from "I could not check".
**Use when:** building or wrapping any tool.
**Owner:** platform team.

```json
{
  "status": "ok",
  "source": "maintenance",
  "as_of": "2031-03-14",
  "total": 1240,
  "returned": 200,
  "truncated": true,
  "next_cursor": "p2",
  "data": [],
  "message": "Showing 200 of 1240 rows. Continue with next_cursor or narrow the period."
}
```

`data` is left empty here to keep the example short.

| status | Meaning | What the agent should do |
|---|---|---|
| `ok` | Found | Answer, and give the as-of time |
| `empty` | The query worked and matched nothing | Say what was searched and that nothing matched |
| `denied` | The user may not see this | Say access is missing and how to request it. Never say there is no data |
| `error` | The query did not complete | Say it could not be checked. Do not repeat the same call in a loop |
| `approval_required` | The action needs a person | Say it has not been done yet, and who can approve it |

**Rules**

- Never drop rows silently. Set `truncated` and explain in `message`.
- `as_of` is when the data was true, not when the tool was called.
- `message` contains no hosts, queries, credentials, or stack traces.
- A `denied` result may itself reveal that something exists. Where that matters, use the same wording for "not found" and "not allowed", and record the difference only in the audit log.

[examples/p101](../examples/p101) uses this shape.
