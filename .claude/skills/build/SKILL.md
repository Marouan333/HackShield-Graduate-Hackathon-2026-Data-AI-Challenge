---
name: build
description: Use to implement one slice of the approved plan, test first.
---

# Build

One slice only. Finish it before looking at the next.

1. Read `PROGRESS.md` and pick the next slice in `docs/plan.md`.
2. Write the test for it. Run it and see it fail. A test that passes before the code exists proves nothing.
3. Write the smallest code that makes it pass.
4. If the database changes:
   - add a migration with `supabase migration new <name>`
   - enable row level security on every new table, with policies using `(select auth.uid())`
   - index the columns the policies use
   - add a test in `supabase/tests/` showing that a second user cannot read or change the first user's rows
5. Run `node scripts/check.mjs`. Fix the cause of any failure.
6. Update `PROGRESS.md`.
7. Commit.

If the slice turns out much bigger than planned, stop and say so.
