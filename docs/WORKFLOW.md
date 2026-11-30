# Presentations and the framework side by side

You use this repository to make presentations, which are yours, and you may improve the framework
on the way, which is for everybody. Branches keep the two apart.

```
main          F1 ──── F2 ────────────────── F3'          = GitHub: framework only
                       \                     ▲ \
                        \        cherry-pick │  \ git merge main
                         \                   │   \
deck/mytalk               T1 ─── T2 ─────── F3 ── T3     only on your machine

F = framework commit     T = commit of the talk     F3' = the copy of F3 on main
```

Three rules:

1. **`main` is what GitHub has.** Framework only.
2. **A presentation lives on its own local branch `deck/<name>`**, where its deck is committed.
3. **A commit is either framework or private, never both.** So a framework commit made while
   working on a talk can be copied to `main` as it is.

You do not have to remember them: after `presentation_vibe hooks` (once per clone), git refuses
a commit or a push that breaks them, and says what to do instead.

## A talk, from start to end

```bash
presentation_vibe hooks                    # once per clone

presentation_vibe work mytalk              # branch deck/mytalk; new deck, or the one in decks/mytalk
# ... write slides ...
git add decks/mytalk && git commit -m "Outline"

git merge main                             # get framework updates, whenever you like
git switch main                            # put the talk away; it is safe in its branch
presentation_vibe work mytalk              # and back
```

A deck that you do not want to version stays a plain folder in `decks/`: git ignores it, on every
branch. `work` is the step from one to the other; from then on the deck only exists on its branch.

## A framework improvement made during a talk

```bash
git add src test && git commit -m "plot: logarithmic axis"     # its own commit
presentation_vibe eligible
```

```
private 1c0ffee1 Outline
ok      5ca1ab1e plot: logarithmic axis

copy the framework commits to main:
  git switch main && git cherry-pick 5ca1ab1e
```

Run the tests on `main`, then `git push github main`. Back on the talk, `git merge main`.
Larger work on the framework starts on `main` in a branch of its own (any name but `deck/...`).

## What is checked

| when | check |
|---|---|
| commit | framework and private files are not mixed; private files only on `deck/...`; a framework commit and its message contain no term of `forbidden_terms.txt` |
| push | every commit that would become public, also older ones: only framework files, no forbidden terms in lines, file names, messages, branch names; never a `deck/...` branch |
| `pytest` | the same for the files as they are now |

- **Framework** is the list `PUBLIC` in `src/presentation_vibe/eligibility.py`. Everything else,
  also a file nobody thought of, is private.
- **`forbidden_terms.txt`** (gitignored, in the main checkout) is yours: one regular expression
  per line, for example names, your institution, house colours. Without it only paths are checked.
- **Every remote counts as public** until you say otherwise. A private server for your talks:
  `git config --add presentation-vibe.privateRemote <remote name>`.
- A `deck/...` branch has the push target `local-only`, which does not exist: a plain `git push`
  fails there even without the hooks.
- Deleting a private file later does not help: the push looks at every commit.
- Not checked: what pictures, sounds and fonts show, and author names and addresses. Hooks can be
  skipped (`--no-verify`) and are not part of a clone. Look at what you push.

## Several talks at once

A worktree is a second folder with another branch:

```bash
git worktree add ../mytalk main --detach && cd ../mytalk
./vibe work mytalk
./vibe build mytalk
```

Use `./vibe` there: it runs the framework of *this* folder, while a plain `presentation_vibe` runs
the one that was installed. `work` links your private themes, which are not in git, from the main
checkout. Raw inputs in `data/` are per folder.
