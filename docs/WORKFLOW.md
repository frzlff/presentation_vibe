# Presentations and the framework side by side

You use this repository to make presentations, which are yours, and you may improve the framework
on the way, which is for everybody. Branches keep the two apart.

```
main          F1 ──── F2 ────────────────── F3'          framework: public and private server
                       \                     ▲ \
                        \        cherry-pick │  \ git merge main
                         \                   │   \
deck/mytalk               T1 ─── T2 ─────── F3 ── T3     your talk: private server only

F = framework commit     T = commit of the talk     F3' = the copy of F3 on main
```

| branch | content | public (GitHub) | private server |
|---|---|---|---|
| `main` | framework, sample deck, default theme | yes | yes |
| `deck/<name>` | `main` + one talk + its theme | never | backup |
| `theme/<name>` | `main` + one theme | never | backup |

Three rules:

1. **`main` is what GitHub has.** Framework only.
2. **A presentation lives on its own branch `deck/<name>`, a private theme on `theme/<name>`.** They
   are on your machine and, if you have one, on a private server.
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

git merge main                             # only if the talk needs something new from the framework
presentation_vibe backup                   # copy all talks and themes to the private server
presentation_vibe talks                    # which talks there are, where they are open
git switch main                            # put the talk away; it is safe in its branch
presentation_vibe work mytalk              # and back
```

In Claude Code, `/talks` lists the talks, asks which one to continue and switches there. `work` does
not switch while a build is running in the folder or deck files are not committed.

## A private theme

```bash
presentation_vibe work --theme mytheme     # branch theme/mytheme; a copy of default, or the folder you have
# ... edit, commit ...
git switch main
presentation_vibe work mytalk              # brings the theme in if the deck says `theme: mytheme`
```

Changed the theme later? `git merge theme/mytheme` on the talk.

## Folders without a branch

A deck or theme that you do not want to version (for example an unzipped one) stays a plain folder
in `decks/` or `themes/`: git ignores it. `work` is the step from one to the other; from then on it
exists only on its branch.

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

Run the tests on `main`, then `presentation_vibe publish` (public push, if every commit is eligible, and
backup in one go; `/publish` in Claude Code). A talk does not have to follow `main`: merge it when the
talk needs something new. Only code that draws makes `build` render slides again.
Larger work on the framework starts on `main` in a branch of its own (any name but `deck/...`).

## What is checked

| when | check |
|---|---|
| commit | framework and private files are not mixed; private files only on `deck/...` and `theme/...`; a framework commit and its message contain no term of `forbidden_terms.txt` |
| push | every commit that would become public, also older ones: only framework files, no forbidden terms in lines, file names, messages, branch names; never a `deck/...` or `theme/...` branch |
| `pytest` | the same for the files as they are now |

- **Framework** is the list `PUBLIC` in `src/presentation_vibe/eligibility.py`. Everything else,
  also a file nobody thought of, is private.
- **`forbidden_terms.txt`** (gitignored, in the main checkout) is yours: one regular expression
  per line, for example names, your institution, house colours. Without it only paths are checked.
- **Every remote counts as public** until you mark its URL as private, see below.
- Deleting a private file later does not help: the push looks at every commit.
- Not checked: what pictures, sounds and fonts show, and author names and addresses. Hooks can be
  skipped (`--no-verify`) and are not part of a clone. Look at what you push.

## A private server as backup

Any git server that only you, or people who may see everything, can read:

```bash
git remote add myserver git@example.org:me/presentations.git
git config --add presentation-vibe.privateRemote git@example.org:me/presentations.git
presentation_vibe backup                   # main, deck/*, theme/*
```

On a deck or theme branch a plain `git push` then goes there, too. Without a private server such a
branch has a push target that does not exist, so a plain `git push` fails. `backup` never overwrites
newer work on the server. Not in it: `data/`, `target/`, folders without a branch.

If that server's `main` already has a history of its own, keep it in a local branch
`main-<remote name>`, once: `git fetch myserver && git branch main-myserver myserver/main`, then
join it with `main` by a merge. From then on `backup` merges `main` (and what others pushed there) into
it and pushes it as the server's `main`. The files stay the same as on GitHub, only the history differs.

A colleague with access gets a talk with everything it needs:

```bash
git clone git@example.org:me/presentations.git && cd presentations
git switch deck/mytalk && presentation_vibe build mytalk
```

## Several talks at once

A worktree is a second folder with another branch:

```bash
git worktree add ../mytalk main --detach && cd ../mytalk
./vibe work mytalk
./vibe build mytalk
```

Use `./vibe` there: it runs the framework of *this* folder, while a plain `presentation_vibe` runs
the one that was installed. A theme without a branch is linked from the main checkout. Raw inputs in `data/` are per folder.
