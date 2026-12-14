# Worker brief template

Write the brief to a private file. Keep it short and put shared context here once. No credentials.

```
Objective: <one sentence>
Context: <only what the worker cannot infer; absolute paths>
Deliverables: <files or findings expected>
Acceptance: <tests or checks that must pass>
cwd: <path>        Owns files: <paths>        Do not touch: <paths>
Allowed: <edit | read-only>; no commits, pushes or deployments unless stated
Limit: <time budget>

Report to <report path>, at most 300 words:
status: done | partial | blocked
conclusions, evidence as path:line, changes made, tests run and result, blockers.
No code dumps or file contents. Stop after writing the report.
```

Ask for a larger report only when the task needs it.
