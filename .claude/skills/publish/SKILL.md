---
name: publish
description: Use when the user asks to push, publish, back up, sync or "reflect" work to GitHub, GitLab or any server ("push it", "backup to gitlab", "reflect to github and gitlab"). Does everything in one pass - commit what is finished, check, push main to the public server if the user asked for that, back up talks and themes - and ends there, without proposing follow-up steps.
---

# /publish — get the work out, in one pass

One request, one pass, one short report. The user should never have to ask for the second half.

1. **Commit what is finished** in this session, if it is not: framework and deck files in separate
   commits (docs/WORKFLOW.md). Framework commits that were made on a talk and belong to `main`:
   `presentation_vibe eligible`, cherry-pick. Files you did not change are the user's: name them, leave
   them.
2. **Tests** for framework changes: `ruff check src test`, `pytest`. Red: stop, report, push nothing.
   Bring `main` to the tested commit.
3. **Push**, whichever the request covers:
   - public server, or both: `presentation_vibe publish` (main if eligible, then the backup)
   - only the private server: `presentation_vibe backup`
   Both work from any branch, check themselves, and can be repeated. A refusal is reported, never
   worked around (no `--no-verify`, no force).
4. **Report** in two or three lines what is where now. Stop.

Not part of it, and not to be proposed afterwards:

- merging `main` into talks or themes: a talk behind `main` is normal. It is merged when the talk
  needs something from it, or the user asks.
- rebuilding talks: `build` finds out by itself what changed, when somebody builds.
- a bug noticed on the way: fix it *before* step 3 if it is small and in what is being published, so that
  it is part of this pass; otherwise one line in the report.
