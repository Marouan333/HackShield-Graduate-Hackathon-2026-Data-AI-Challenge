---
name: plan
description: Use after the spec is approved, to cut the work into small slices before writing code.
---

# Plan

Goal: an ordered list of slices the user agrees with. No code in this step.

1. Read `docs/spec.md`.
2. Search before inventing: first the repo, then the framework, then npm.
3. Find how the repo already names files, handles errors and writes tests. Follow it.
4. Cut the work into thin slices that each work end to end. The first slice goes through the screen, the server and the database, even if it does very little.
5. Write `docs/plan.md`. For each slice:
   - what the user can do when it is finished
   - files to create or change
   - the test that proves it
   - risks, especially data access
6. Check that every line of "What it does" in the spec belongs to a slice.
7. Show the plan and ask the user to approve it.

Stop here until the user approves.
