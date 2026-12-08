---
name: copying-from-langfuse
description: >
  Use when copying anything from Langfuse into the project's frontend (a component,
  a hook, a context, a feature, a stylesheet fragment), when looking for a
  component to build a screen from, or when checking or editing an existing
  Langfuse copy.
---

# Copying from Langfuse

A project can build its frontend on Langfuse's UI: its components and its
features, as Langfuse builds them. A copy keeps Langfuse's file, and every
intentional difference is written down, so each later Langfuse commit merges
into it (the `syncing-with-langfuse` skill) instead of being re-applied by
hand.

In every file of this skill, `<app>` is the project's frontend folder (where
its `package.json` is), `<clone>` the Langfuse clone and `<sync>` the sync
script, `scripts/langfuse_sync.py` in the folder of the
`syncing-with-langfuse` skill, which sits beside this skill's folder.

## Start here

Read `<app>/AGENTS.md` for the frontend's commands and rules. If the clone,
the `@/src` alias or a command a step names is missing, use the
`setting-up-a-langfuse-frontend` skill first.

| When | Read |
|---|---|
| Looking for a component, copying a Langfuse file, or checking or editing an existing copy | `copying-a-component.md` |
| Rewriting a Langfuse import or API for the project (renames, `next/link`, `next/router`, PostHog), or porting a copy whose dependency the project has at a newer major | `recipes.md` |
| Bringing the copies up to a newer Langfuse commit | The `syncing-with-langfuse` skill |
| Starting a new app on Langfuse's UI | The `setting-up-a-langfuse-frontend` skill |

The sections below hold in every procedure, a sync included.

## The Langfuse clone

The clone is `.code-references/frontend/langfuse/` in the main checkout (the
`clone` of `<app>/.langfuse-copies.toml`, when it names another). A worktree
has no clone: the script reads the main checkout's.

Read it only with `git -C <clone> show|diff|log|ls-tree|cat-file|rev-parse`. Never check
out, install or run anything in it, and never delete it: a sync merges from its
history. The one command that writes to it is the `git pull` that starts a
sync.

## Where a copy goes

A Langfuse file goes to Langfuse's own path with `web/` replaced by
`<app>/`, and keeps Langfuse's file name and case (`Calendar.tsx`,
`Toaster.tsx`). The project's `tsconfig.json` and `vite.config.ts` resolve
`@/src/*` to `<app>/src/*`, so a Langfuse import (`@/src/…`,
`@langfuse/icons`) is kept as Langfuse writes it and resolves to the same file
in the project.

| Langfuse | Project |
|---|---|
| `web/src/<p>` (`components/ui/Calendar.tsx`, `context/LayerContext/`, `hooks/<hook>.ts`, `features/<feature>/`) | `<app>/src/<p>` |
| `web/.storybook/<p>`, `web/public/<p>` | `<app>/.storybook/<p>`, `<app>/public/<p>` |
| `packages/icons` (`@langfuse/icons`): `src/create-icon.tsx`, the generated index | `<app>/src/icons/`: `create-icon.tsx`, `index.tsx` re-exporting `generated/` |
| `packages/icons/scripts/generate.cjs` | `<app>/packages/icons/scripts/generate.cjs` |
| `packages/shared/src/<p>` (`@langfuse/shared`) | `<app>/packages/shared/src/<p>`, only the exports a copy imports |
| Any other `packages/<p>` | `<app>/packages/<p>` |

The icons and shared rows are the defaults that `setting-up-a-langfuse-frontend` sets
up. A project whose aliases resolve `@langfuse/icons` or `@langfuse/shared` to
another folder keeps those copies there.

- One exception: while `building-prototypes` has options awaiting a pick, a
  Langfuse feature's files sit in the prototype's topic folder, and move to
  their Langfuse path after the pick.
- A CSS module (`*.module.css`) stays beside the component that imports it, as
  in Langfuse.
- A folder that holds only what the project's tooling generates
  (`src/icons/generated/`) is never a copy.
- Langfuse keeps its reusable, presentational primitives
  (`web/src/components/design-system/`) apart from feature code
  (`web/src/features/<domain>/components/`), as its `web/AGENTS.md` and
  `design-system/README.md` describe. Keep that split.

## Recording differences

A difference is anything in a copy's body that is not in its Langfuse source,
or the reverse, apart from the normalization renames (`recipes.md`,
"Normalization").

- Every difference is a bullet under `Changes:` in the copy's header
  (`copying-a-component.md`, "The header").
- A difference anyone would see or use (a class, a size, a state, a behaviour,
  an extra prop) also has a row in the project's list of differences from
  Langfuse, added in the same commit. The project's `AGENTS.md` names that
  list; in a project that names none, the bullet is the whole record.
- A difference is "invented" when it is the project's own idea: a look, a
  behaviour, a prop or a name that Langfuse does not have, whether the
  operator asked for it or you proposed it. Label it "invented" in the bullet
  and in the row. Langfuse's own thing done through the
  project's stack (a recipe), plumbing left out, and a part left out because
  no caller uses it are not invented.
- Drift is a difference that no `Changes:` bullet records. The script's
  `--diff` shows it as a hunk (for a copy `--diff` refuses, the comparison by
  hand shows it): against the recorded commit when checking a copy
  (`copying-a-component.md`, step 5), against the target commit during a sync.
  Do not keep it and do not silently restore it:
  tell the operator which file and hunk, and ask whether to bring back
  Langfuse's version or to record the hunk as a difference. Change nothing
  until they answer. A subagent lists it as a concern in its report
  instead of changing it.
