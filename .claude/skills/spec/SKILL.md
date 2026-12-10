---
name: spec
description: Use at the start of a new project or feature, before planning or writing code, to agree on what to build and why.
---

# Spec

Goal: one page the user agrees with. No code in this step.

1. Read `PROGRESS.md` and the existing code, so you never ask what the repo already answers.
2. Ask one question at a time until you can fill every heading below.
3. Never invent a requirement. If there is no evidence for something, write `Assumption:` and how to test it.
4. Write `docs/spec.md`:

```markdown
# <name>
## Problem
## User
## Evidence
## Success measure
## What it does
(each line must be testable)
## Out of scope
## Data
(tables and fields)
## Access
(who can read and change what)
## Deployment
```

5. Show it and ask the user to approve it.

Stop here until the user approves.
