# Syncing with Langfuse

How to bring the project's copies up to a newer Langfuse commit. Start only when
the operator asks for a sync. Every step names `<sha>`, the one target commit
pinned in step 2, so a Langfuse pull in the middle of a sync never mixes
commits.

`sync` below is short for `uv run <skill>/scripts/langfuse_sync.py --app <app>`,
with the worktree's own `<app>`. `<clone>` is the Langfuse clone (`SKILL.md`,
"The Langfuse clone"), `<app>` the frontend folder and `<skill>` this skill's
folder.

## 1. A worktree

Create a worktree the way `ui/AGENTS.md` and the root `AGENTS.md` say, then work only in it.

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
   line the project changed for a recorded difference (a recipe in `recipes.md`,
   a normalization rename the script missed). Keep both changes.
2. Stop and bring it to the operator, without editing the block, when
   resolving it would change what either side's code does: Langfuse's new look
   or behaviour would be altered or lost, or one of the project's differences would be
   altered or lost. Also stop when an intentional difference (a `Changes:`
   bullet, or a row in the project's list of differences from Langfuse)
   would be dropped, whether or not it conflicts. Show the operator the three
   sides, the bullet or list row involved, and your recommendation with its
   consequence. A subagent reports it with status `NEEDS_CONTEXT` instead.
3. When every block is resolved, run the project's format command, then
   `sync --resolved <file> --to <sha>`. It refuses while a marker remains, and
   otherwise advances the header's commit to `<sha>`.

## 6. Reconcile each synced copy

A three-way merge keeps every change of the project's wherever Langfuse did not edit the
same lines, so drift survives it. For each copy synced in step 4 or 5, run
`sync --diff <file> --against target --to <sha>`. Every hunk is either a
documented difference (a `Changes:` bullet, plus a row in the project's list of differences when it is
visible) or is restored to Langfuse's. A hunk with neither is drift
(`SKILL.md`): bring it to the operator. Fix a header bullet that no longer
matches the body.

## 7. Deleted and renamed sources

No merge. Follow Langfuse's replacement: find it with
`git -C <clone> log --oneline <recorded>..<sha> -- <source>`
and the commit that removed or moved it. Re-copy the replacement from `<sha>`
as `copying-a-component.md` says, at its Langfuse path, and re-apply each
difference the old header lists. Then move every caller: `grep -rn` over
absolute (`@/src/components/ui/<name>`) and relative (`./<name>`, `../<name>`)
imports in `<app>/src`, stories and tests included. Keeping a copy at its recorded
commit instead needs the operator's approval; its header then says so.

## 8. `manual` and `unknown-base` copies

`sync --diff` works only for a copy with one source; for a copy whose header
names several sources (such as a shadcn-style `sheet.tsx` built from several Langfuse files) it exits 2.
For each source the header names, read what Langfuse changed:
`git -C <clone> diff <recorded>..<sha> -- <source>`,
and compare that source's excerpt (its line range, or the whole file) at
`<sha>` with the copy's body by hand
(for `unknown-base`, compare the copy with
`git -C <clone> show <sha>:<source>`). Apply what
applies to the part the project copied, by hand, keeping every recorded
difference, with step 5's rules for anything that changes what either side's
code does. Then rewrite that source's `(commit <recorded>)` in the header to
`(commit <sha>)`. A Langfuse line written against an older major of a
dependency than the project's is ported as `recipes.md` "Hand ports" says.

## 9. Tokens in `globals.css`

The project's `globals.css` is normally a `manual` copy of Langfuse's whole
`web/src/styles/globals.css` (with whatever the project adds); step 8 syncs it.
Tell the operator every token the sync adds, removes or changes, with its name
and old → new light and dark values. If the project has a hook that prints a
token notice when `globals.css` changes, report the tokens even when it did not
print.

## 10. Check and hand over

1. `sync --status --to <sha>`: every source `current`, no `conflict`, apart
   from copies the operator agreed to keep at an older commit.
2. Run the project's check and test commands on the changed paths. If a copy of
   Langfuse's lint plugin changed, build it first if the project's lint loads a
   built output that nothing else rebuilds.
3. Check each changed copy in the browser (`copying-a-component.md`, step 5).
4. Tell the operator which screens changed and give the URLs on the
   worktree's running app, as the `frontend-browser-review` skill says. The
   operator reviews them in the browser. A change the operator rejects becomes a
   recorded difference (header bullet and a row in the list of differences).
5. Finish as the root `AGENTS.md` says.
