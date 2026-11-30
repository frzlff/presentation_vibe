---
name: talks
description: Use when the user asks which talks, decks or presentations they have locally, wants to switch to one, open one, put one away, or continue working on a talk ("which talks do I have", "continue my talk", "switch to the lecture"). Lists the talks with their state, lets the user choose, switches there safely and says where they left off.
---

# /talks — see the talks, switch to one, continue there

A talk lives on its branch `deck/<name>` (docs/WORKFLOW.md). It is *open* in a checkout, *put away*
(only in git), a plain *folder* without a branch, or only on the private *server*.

Arguments: `[name]`. With a name that matches exactly one talk, skip the question.

## 1. List

```bash
conda run -n presentation_vibe presentation_vibe talks --json      # ./vibe talks --json in a worktree
```

Show a short table: name, title, where it is (open here / open in which folder / put away / folder /
server), last commit, and what needs attention (unsaved files, running build, commits not backed up).
If there is none, say so and offer `presentation_vibe work <name>` for a new one. The server part
is as of the last `git fetch`; fetch only if the user looks for a talk that is missing.

## 2. Choose

Ask with AskUserQuestion: at most 4 options, newest first, the one already open here marked; the user
can type another name. Do not switch without a choice (an argument is a choice).

## 3. Switch

| the talk is | do |
|---|---|
| open here | nothing to switch |
| open in another folder (worktree) | continue *in that folder*, never check the branch out twice: EnterWorktree with `path` if it is available, else absolute paths; in both cases `./vibe` instead of `presentation_vibe` |
| put away | in the main checkout: `presentation_vibe work <name>` (from any talk, no need to go to `main` first) |
| a folder | it can be used as it is; offer `presentation_vibe work <name>` (from `main`) to version it, do not do it unasked |
| on the server | `git branch <deck/name> <remote>/<deck/name>`, then as *put away* |

Before switching a checkout, stop and ask if the list shows there:

- **a running build**: switching changes files under it. Offer to wait. `work` refuses, too.
- **unsaved files**: show them (`git status -s`), offer to commit them on *their* branch, framework and
  deck files in separate commits. Never stash, discard or move them unasked.

Never force anything, never `--no-verify`, never push. If `work` refuses, report what it says.
To put a talk away: `git switch main`, with the same two checks.

## 4. Say where they left off

In a few lines: branch and folder now in use, last commits (`git log --oneline -5 -- decks/<name>`),
what `presentation_vibe check <name>` reports (problems, stale animations). Then ask what to continue
with; nothing else.

Do not propose merging `main`, rebuilding, pushing or backing up: a talk behind `main` is normal,
`build` knows what changed, and the backup is made when the work is finished (/publish). Mention one of
them only if it blocks the user's next step (e.g. the talk needs a widget that only `main` has).
