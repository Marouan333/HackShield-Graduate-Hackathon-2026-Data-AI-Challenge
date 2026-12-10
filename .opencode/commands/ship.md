---
description: Check, review, then propose a commit
---

Ship the current changes.

1. Run `node scripts/check.mjs`. If it fails, show why and stop.
2. Ask the `reviewer` agent to review the changes. If it finds problems, show them, ask which to fix, and stop.
3. Propose a commit message: `type(scope): summary`, then why in one or two lines.
4. Commit only after I agree. Do not push.
