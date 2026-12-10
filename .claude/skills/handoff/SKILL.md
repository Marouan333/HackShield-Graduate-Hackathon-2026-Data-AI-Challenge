---
name: handoff
description: Use before stopping, when a usage limit is close, or when switching between Claude Code and OpenCode.
---

# Handoff

The next reader may be a different tool and a different model, with no chat history.

Rewrite `PROGRESS.md` with these headings:

- **Done**: finished slices, with commit ids.
- **Next**: the one next action, specific enough to start without asking. Include file names.
- **How to check**: the commands, and anything that must be running (Docker, local Supabase, dev server).
- **Open questions**: decisions waiting for the user, and anything tried that did not work.

State only what you verified. Say plainly if something is half done or the check is failing.
