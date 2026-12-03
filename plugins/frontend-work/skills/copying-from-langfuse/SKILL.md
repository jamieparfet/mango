---
name: copying-from-langfuse
description: >
  Use when copying anything from Langfuse into the project's frontend (a component,
  a hook, a context, a feature, a stylesheet fragment), when checking or editing
  an existing Langfuse copy, or when syncing the project's copies after its
  Langfuse clone has been pulled.
---

# Copying from Langfuse

A project can build its frontend on Langfuse's UI: its components and its
features, as Langfuse builds them. A copy keeps Langfuse's file, and every
intentional difference is written down, so each later Langfuse commit merges
into it with `scripts/langfuse_sync.py` instead of being re-applied by hand.

`<skill>` below is the folder this `SKILL.md` is in. `<app>` is the project's
frontend folder.

## Start here

Read `ui/AGENTS.md` for the frontend's commands and rules.

Every script command takes `--app <app>`, the frontend folder (where its
`package.json` is). An optional `<app>/.langfuse-copies.toml` holds the two
settings that differ from the defaults (the clone, and extra folders that hold
copies). Its keys are in the docstring of `scripts/langfuse_sync.py`.

## The Langfuse clone

The clone is `.code-references/frontend/langfuse/` in the main checkout (the
`clone` of `<app>/.langfuse-copies.toml`, when it names another). Read it only with
`git -C <clone> show|diff|log|ls-tree|cat-file`. Never check out, install or
run anything in it, and never delete it: it is the history a sync merges from.
The one command that writes to it is the `git pull` that
starts a sync (`syncing-with-langfuse.md`, step 2). A worktree has no clone:
the script reads the main checkout's.

## Procedures

| When | Read |
|---|---|
| Looking for a component, copying a Langfuse file, or checking or editing an existing copy | `copying-a-component.md` |
| The operator asks to bring the project's copies up to a newer Langfuse commit | `syncing-with-langfuse.md` |
| Starting a new app on Langfuse's UI from nothing (a basic shell) | `starting-a-new-app.md` |
| Rewriting a Langfuse import or API for the project (renames, `next/link`, `next/router`, PostHog), resolving a sync conflict in one, or porting a copy whose dependency the project has at a newer major | `recipes.md` |

## Licence

Each copy's header names Langfuse and the commit, which is the attribution MIT
asks for. Keep Langfuse's own copyright notice wherever the project ships
Langfuse's code to others.

## Where a copy goes

A Langfuse file goes to Langfuse's own path with `web/src/` replaced by
`<app>/src/` (`web/src/context/LayerContext/` → `<app>/src/context/LayerContext/`,
`web/src/hooks/` → `<app>/src/hooks/`), and keeps Langfuse's file name and case
(`Calendar.tsx`, `Toaster.tsx`). Langfuse's `packages/<p>` goes to
`<app>/packages/<p>`, except where the project's aliases and layout say
otherwise. Langfuse's `packages/icons` (`@langfuse/icons`) and
`packages/shared/src` (`@langfuse/shared`) go where the project's aliases
resolve them. A Langfuse import (`@/src/…`, `@langfuse/icons`) then resolves
unchanged to the same file in the project, with no path change (`recipes.md`,
"Folders mirror Langfuse's").

A folder that holds only what the project's tooling generates is never a copy.
Within Langfuse's own `web/src/components/`, the reusable, presentational
primitives (`design-system/`) are separate from feature code
(`web/src/features/<domain>/components/`): keep that split, as Langfuse's
`web/AGENTS.md` and `design-system/README.md` describe it.

## Where the why of a difference goes

- Every difference between a copy's body and its Langfuse source is a bullet
  under `Changes:` in the copy's header (`copying-a-component.md`, "The
  header").
- A difference anyone would see or use (a class, a size, a state, a behaviour,
  an extra prop) also has a row in the project's list of differences, if it keeps
  one, added in the same commit. A difference that is the project's own
  idea is labelled "invented" in both.
- A hunk of `uv run <skill>/scripts/langfuse_sync.py --app <app> --diff <file>`
  that has neither a header bullet nor a row is drift. Do not keep it and
  do not silently restore it: tell the operator which file and hunk, and offer
  to bring back Langfuse's version in the same change. A subagent lists it as a
  concern in its report instead of changing it.

## The script

`uv run <skill>/scripts/langfuse_sync.py --app <app> ...`, from any folder (the
worktree's own `<app>`, in a worktree). Its docstring is the reference for its
commands and for `.langfuse-copies.toml`; in short:

| Command | Does |
|---|---|
| `--status [FILE ...] --to <sha>` | Lists every copy under the app's `src`, `.storybook`, `public` and `packages` and the config's `extra_roots` (`.ts`, `.tsx`, `.mts`, `.js`, `.jsx`, `.cjs`, `.css`, `.mdx`, `.md`; or the named ones; a JSON manifest, which holds no comment, is a source in a companion copy's header), its kind, and each source's recorded commit and state at `<sha>` |
| `[FILE ...] --to <sha>` | Three-way merges Langfuse's changes from the recorded commit to `<sha>` into each `whole` copy (no FILE: every copy) |
| `--diff FILE [--against base\|target] --to <sha>` | The copy's body against its normalized Langfuse source at the recorded commit (`base`, the default) or at `<sha>` (`target`) |
| `--resolved FILE --to <sha>` | After conflict markers are removed by hand, advances the header's commit to `<sha>` |

Kinds: `whole` is a header starting `Copied from langfuse/langfuse:` that names
one `web/` path and its commit; only these are merged. `manual` is everything
else with a header (`Adapted from`, several sources, a line range, a path
outside `web/`); `unknown-base` names a source without a commit. Both are
listed and never merged. Exit status: 0 done, 1 a copy is left in conflict (or
`--resolved` refused), 2 an unknown commit, a file that is not a copy or a
failed tool.
