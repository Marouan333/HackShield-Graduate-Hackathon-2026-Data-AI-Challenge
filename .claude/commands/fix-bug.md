---
description: Reproduce a bug with a failing test, then fix it
---

Fix this bug: $ARGUMENTS

If nothing is written above, ask me what is broken.

1. Find the cause before changing anything.
2. Write a test that fails because of the bug. Run it and show the failure.
3. Fix the cause with the smallest change. Check other callers of the code you touch.
4. Run `node scripts/check.mjs`.
5. Ask the `reviewer` agent to review the fix.
6. Tell me the cause in two sentences.
