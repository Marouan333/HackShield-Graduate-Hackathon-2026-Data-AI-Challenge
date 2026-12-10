---
description: Fix build and type errors one at a time
---

Run `npm run typecheck` and `npm run build`, and fix the errors.

1. Take one error at a time, starting with imports and types.
2. Make the smallest change that fixes it, then run the command again.
3. Do not silence errors with `any`, `@ts-ignore` or by disabling a rule.
4. Stop and ask me if the same error survives 3 attempts, a fix creates more errors, or a package needs installing.
5. Finish with `node scripts/check.mjs`.
