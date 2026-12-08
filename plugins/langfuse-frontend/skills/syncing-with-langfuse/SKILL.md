---
name: syncing-with-langfuse
description: >
  Use when the operator asks to sync, update or bring the project's Langfuse
  copies up to a newer Langfuse commit, when running `langfuse_sync.py`
  (`--status`, `--diff`, `--resolved`), or when a copy holds the conflict
  markers a sync left.
---

# Syncing with Langfuse

How to bring the project's copies up to a newer Langfuse commit. Start only when
the operator asks for a sync. Every step names `<sha>`, the one target commit
pinned in step 2, so a Langfuse pull in the middle of a sync never mixes
commits.

**REQUIRED BACKGROUND:** the `copying-from-langfuse` skill. Its `SKILL.md`
holds the rules a sync keeps (the Langfuse clone, where a copy goes, recording
differences), its `copying-a-component.md` the header and the checks, and its
`recipes.md` the rewrites. A reference below to one of those files means that
skill's file.

`<skill>` is the folder this `SKILL.md` is in, `<app>` the project's frontend
folder (where its `package.json` is) and `<clone>` the Langfuse clone. `sync`
is short for `uv run <skill>/scripts/langfuse_sync.py --app <app>`, with the
worktree's own `<app>`. If the clone, oxfmt or a command the steps name is
missing, use the `setting-up-a-langfuse-frontend` skill first.

## The script

`uv run <skill>/scripts/langfuse_sync.py --app <app> ...`, from any folder. Its
docstring is the reference for its commands and for
`<app>/.langfuse-copies.toml`. In short:

| Command | Does |
|---|---|
| `--status [FILE ...] --to <sha>` | Lists every copy (or the named ones), its kind, and each source's recorded commit and state at `<sha>` |
| `[FILE ...] --to <sha>` | Three-way merges Langfuse's changes from the recorded commit to `<sha>` into each `whole` copy (no FILE: every copy) |
| `--diff FILE [--against base\|target] --to <sha>` | The copy's body against its normalized Langfuse source at the recorded commit (`base`, the default) or at `<sha>` (`target`) |
| `--resolved FILE --to <sha>` | After conflict markers are removed by hand, advances the header's commit to `<sha>` |

Where it looks for copies: the app's `src`, `.storybook`, `public` and
`packages`, and the config's `extra_roots`, in files ending `.ts`, `.tsx`,
`.mts`, `.js`, `.jsx`, `.cjs`, `.css`, `.mdx` or `.md`. A JSON manifest holds
no comment, so it is named as a source in a companion copy's header.

Kinds: `whole` is a header starting `Copied from langfuse/langfuse:` that names
one `web/` path and its commit; only these are merged. `manual` is everything
else with a header (`Adapted from`, several sources, a line range, a path
outside `web/`); `unknown-base` names a source without a commit. Both are
listed and never merged. Exit status: 0 done, 1 a copy is left in conflict (or
`--resolved` refused), 2 an unknown commit, a file that is not a copy, `--diff`
on a copy that does not name one source and its commit, or a failed tool.
`--to` defaults to the clone's HEAD; a sync always passes it (step 2).

## 1. A worktree

Create a worktree the way the root `AGENTS.md` and `<app>/AGENTS.md` say,
then work only in it. The clone, which stays in the main checkout, is the one
exception.

## 2. Pull the clone and pin the target

1. `git -C <clone> pull`. This is the only command
   in any procedure that writes to the clone. Never check out, install or run
   anything in it.
2. `git -C <clone> rev-parse --short=10 HEAD`: this
   is `<sha>`. Write it down and pass `--to <sha>` to every `sync` command that
   follows.

## 3. Status

`sync --status --to <sha>` lists each copy, its kind and each source's state:

| State | Means | Step |
|---|---|---|
| `current` | Langfuse did not change the source | nothing |
| `changed`, kind `whole` | Langfuse changed it | 4 |
| `changed`, kind `manual` or `unknown-base` | Langfuse changed it; the script does not merge this kind | 8 |
| `deleted` or `renamed` (with its new path) | Langfuse removed or moved the source | 7 |
| `conflict` column set | the body holds conflict markers from an earlier sync | 5 |

Before step 4, write down the recorded commit of every hand port
(`recipes.md`, "Hand ports"): the merge replaces it in the header, and step 4
needs it afterwards as `<recorded>`.

## 4. Merge the `whole` copies

`sync --to <sha>` merges every `whole` copy (or `sync <file> ... --to <sha>` the
named ones). For each, the body is three-way merged with `git merge-file --diff3`:
base is Langfuse's file at the recorded commit, theirs at `<sha>`, both
normalized (`recipes.md`, "Normalization"). Lines only Langfuse changed come
in; lines only the project changed stay. Each copy prints one line:

- `changed, merged to <sha>` (or `current, merged to <sha>`): clean; the
  header's commit is now `<sha>`.
- `already at <sha>`: nothing to do.
- `conflict, header kept at <recorded>`: step 5.
- `<source> deleted, not merged` or `<source> renamed to <path>, not merged`:
  step 7.
- `manual, not merged (...)` or `unknown-base, not merged (...)`: step 8.

Exit status 1 means at least one copy is left in conflict; 2 means an unknown
commit, a file that is not a copy or a failed tool (the message names it).

The merge is textual. A hand port (`recipes.md`, "Hand ports") that is `whole`
is merged too, and Langfuse's lines that came in are written against the older
major Langfuse uses: after step 4, read `git -C <clone> diff <recorded>..<sha> -- <source>`
for each one and port every line that came in to the project's major, as step 8
does for `manual` copies.

## 5. Resolve conflicts

A conflict block has three parts: `<<<<<<< project` (ours), `||||||| langfuse recorded`
(base), `>>>>>>> langfuse target` after `=======` (theirs). Compare each side
with the base and with the copy's `Changes:` bullets.

1. Resolve it yourself only when both sides can be kept as they are and the
   result does what each side did: Langfuse changed a class or a line beside a
   line the project changed for a recorded difference (a recipe in `recipes.md`)
   or for a normalization rename the script missed. Keep both changes.
2. Stop and bring it to the operator, without editing the block, when
   resolving it would change what either side's code does: Langfuse's new look
   or behaviour would be altered or lost, or one of the project's differences would be
   altered or lost. Also stop when an intentional difference (a `Changes:`
   bullet, or a row in the project's list of differences from Langfuse)
   would be dropped, whether or not it conflicts. Show the operator the three
   sides, the bullet or list row involved, and your recommendation with its
   consequence. A subagent stops and reports it to the agent that dispatched it
   instead.
3. When every block is resolved, run the project's format command, then
   `sync --resolved <file> --to <sha>`. It refuses while a marker remains, and
   otherwise advances the header's commit to `<sha>`.

## 6. Reconcile each synced copy

A three-way merge keeps every change of the project's wherever Langfuse did not edit the
same lines, so drift survives it. For each copy synced in step 4 or 5, run
`sync --diff <file> --against target --to <sha>`. Every hunk is a
recorded difference (`copying-from-langfuse`, "Recording differences"). A hunk with no
record is drift: bring it to the operator, as that section says. Fix a header
bullet that no longer matches the body.

## 7. Deleted and renamed sources

No merge. Follow Langfuse's replacement: find it with
`git -C <clone> log --oneline <recorded>..<sha> -- <source>`
and the commit that removed or moved it. Re-copy the replacement from `<sha>`
as `copying-a-component.md` says, at its Langfuse path, and re-apply each
difference the old header lists. Then move every caller: `grep -rn` over
absolute (`@/src/components/ui/<name>`) and relative (`./<name>`, `../<name>`)
imports in `<app>/src`, stories and tests included. Keeping a copy at its recorded
commit instead needs the operator's approval; its header then gains a
`Changes:` bullet that names the commit it is kept at and why. When Langfuse
deleted the source and has no replacement, ask the operator.

## 8. `manual` and `unknown-base` copies

The script does not merge these: apply Langfuse's changes by hand (`sync --diff`
shows a one-source copy's differences, and refuses a copy with several
sources: `copying-a-component.md`, step 5.1). For each source the header
names, read what Langfuse changed:
`git -C <clone> diff <recorded>..<sha> -- <source>`,
and compare that source's excerpt (its line range, or the whole file) at
`<sha>` with the copy's body by hand
(an `unknown-base` copy has no recorded commit: compare it with
`git -C <clone> show <sha>:<source>` and write `(commit <sha>)` into its
header). Apply what
applies to the part the project copied, by hand, keeping every recorded
difference, with step 5's rules for anything that changes what either side's
code does. Then rewrite that source's `(commit <recorded>)` in the header to
`(commit <sha>)`. A Langfuse line written against an older major of a
dependency than the project's is ported as `recipes.md` "Hand ports" says.

## 9. Tokens in `globals.css`

The project's `globals.css` is a `manual` copy when it holds Langfuse's
`web/src/styles/globals.css` together with styles from another source: step 8
syncs it. When it is a `whole` copy, step 4 already merged it.
Tell the operator every token the sync adds, removes or changes, with its name
and old → new light and dark values. Report them whether or not a hook of the
project's prints a notice about `globals.css`.

## 10. Check and hand over

1. `sync --status --to <sha>`: every source `current`, no `conflict`, apart
   from copies the operator agreed to keep at an older commit.
2. Run the project's lint, typecheck and test commands on the changed paths. If a copy of
   Langfuse's lint plugin changed, build it first if the project's lint loads a
   built output that nothing else rebuilds.
3. Check each changed copy in the browser (`copying-a-component.md`, step 5.3).
4. Tell the operator which screens changed and give the URLs on the
   worktree's running app, as the `frontend-browser-review` skill says. The
   operator reviews them in the browser. A change the operator rejects becomes a
   recorded difference (`copying-from-langfuse`, "Recording differences").
5. Finish the branch as the project's `AGENTS.md` says.
