---
name: verify
description: Use when a feature is built and before calling it finished, to prove it works against the spec.
---

# Verify

Evidence, not opinion. Do not fix things during this step; report them.

1. Run `node scripts/check.mjs` and keep the output.
2. Start the app and use the feature in a browser with the playwright tools. Try empty and wrong input too.
3. Create two users. As the second one, try to read and change the first one's data, in the browser and by calling the API directly.
4. Search the client code for secrets, including anything sensitive in a `NEXT_PUBLIC_` variable.
5. Ask the `reviewer` agent to review the changes.
6. Report every line of "What it does" in `docs/spec.md` as:

| Spec line | PASS or FAIL | Evidence |
|---|---|---|

If you could not test something, mark it FAIL and say why.
