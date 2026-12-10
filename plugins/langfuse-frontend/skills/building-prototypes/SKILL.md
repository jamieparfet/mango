---
name: building-prototypes
description: >
  Use when a spec, plan or the operator asks for prototypes, design options,
  mock-ups or alternative layouts of a page or screen to choose from;
  or when the operator picks one of a project's prototypes.
---

# Building prototypes

A prototype is one option for an open design choice, built inside the real
frontend: the project's components, its API, its routes. The options sit at
`/prototypes/<topic>/<option>` behind a switcher, only in development. The
operator opens them in the browser and picks one, and the pick becomes the real
page.

`<app>` is the frontend folder (where its `package.json` is).

## A page or a piece

Decide this first: only a page needs what follows. The test is whether the
thing can be shown from props alone.

| The choice is about | Build |
|---|---|
| Something that needs the app around it: a page or screen, or a dialog, panel or flow that reads the app's data, routes or state | Options under `src/prototypes/<topic>/` (this skill) |
| Something shown from props alone: a toolbar, a form, a card, a dialog that takes its content as props | Storybook stories of it, one story per alternative, named after the alternative (the one case where a story is not named after a state; otherwise as `storybook` says); hand over the Storybook URL of each |

## Start here

1. Read `<app>/AGENTS.md` for the frontend's commands and rules.
2. Work in a worktree. If `<app>/src/features/prototyping/` does not exist,
   the project has no prototype switcher: install it there first with the
   `setting-up-a-langfuse-frontend` skill (`prototype-switcher.md`), as the
   branch's first commit.
3. Options are built only in `src/prototypes/`. A standalone HTML page, a hand-made copy of
   the app's look, a sketch outside the app or ordinary routes are not
   prototypes. If the switcher does not fit the project (that file's step 1),
   stop and ask the operator.

## Building the options

1. Copy the main checkout's data into the worktree with the project's
   command; never write seed scripts.
2. Write the decision the options answer in one line ("where an evaluator's
   detail opens"). If neither the spec nor the operator names it, ask the
   operator before building.
3. Make the topic folder, `src/prototypes/<topic>/`, named after the decision
   (`research-layout`). Name each option after what it is
   (`thread-column.tsx`, `collapsible-list.tsx`), not `option-a`.
4. One option is one file that default-exports a component with no props and
   renders its own `Page`. Parts the options share go in files or a folder
   starting with `_` (`_parts/ThreadList.tsx`).
5. When the choice is one part of a page that exists (a section, a panel),
   every option renders the real page component, as its route renders it, and
   swaps only that part through the switcher's `PrototypeSlot`
   (`src/features/prototyping/components/PrototypeSlot.tsx`, `PrototypeSlots.tsx`): wrap the real
   section in `<PrototypeSlot name="<topic>" value={<what it draws from>}>`,
   and render the page inside `<PrototypeSlots drawings={{ "<topic>": (value)
   => <the option's drawing> }}>`. Never copy the page, or the section's
   surroundings, into the topic folder, and never add a one-off context or
   prop for the round. A project whose switcher has no `PrototypeSlot` gets it
   from `setting-up-a-langfuse-frontend` (`prototype-switcher.md`) first.
6. Build from the project's components. Find every component an option
   needs as `copying-from-langfuse` says (`copying-a-component.md`, step 1):
   Langfuse first, and something new only with the operator's approval. When Langfuse has the page, one
   option is Langfuse's own layout. Copy what the options need following
   `copying-from-langfuse`:
   - a shared component (`components/ui/`, `components/design-system/` …)
     goes to its normal place;
   - a Langfuse feature's files go into the topic folder under
     `_<feature>/`, with Langfuse's file names and subfolders and their copy
     headers, and move to `src/features/<feature>/` after the pick.

   Add a package only with the operator's yes.
7. Show real data through the project's generated API hooks. A field with no backend yet
   gets sample data in `sample.ts` in the topic folder.
8. Build 3 to 5 options, or as many as the spec names. They differ in the
   decision, not in colours or spacing, and each works: real content and its
   main interactions.
9. Check each option yourself by the review loop of `frontend-browser-review`
   (both themes, a narrow width, the console; screenshots are for you, not for
   the operator). Skip that skill's report: the handover below replaces it.
10. Lint, typecheck and knip pass: options follow the project's normal rules.
11. Commit the options, with the copies and packages they brought in.

## Handing over

Report, in this order:

1. The decision, in one line.
2. The URL of each option, on the worktree's host and web port (the project's
   status command prints them): `http://<host>:<port>/prototypes/<topic>/<option>`.
3. For each option, one line: how it answers the decision and what it gives
   up. Name the one that is Langfuse's own, and Langfuse's path for it.
4. Every field shown from `sample.ts`, which has no backend yet.
5. What no option covers yet.
6. What you added besides the options: the prototype setup, Langfuse copies,
   packages.

Leave the dev server running, so the URLs work. Then stop: the operator picks. Build nothing under `src/features/` or
`src/routes/` for the page before the pick. If the operator asks for another
round, change or add options in the same topic folder.

## After the pick

Continue in the worktree and branch that hold the options.

1. In the topic folder, remove the chosen option's fields that come from
   `sample.ts`, and its imports of it: sample data never moves into
   `src/features/`, and `src/features/` may not import `src/prototypes/`.
2. Move the files you keep out of the topic folder with `git mv`, changing
   only their import paths, and commit the move by itself: git follows a
   file's history only while a commit leaves its content mostly unchanged.
   The chosen option goes under `src/features/<feature>/components/` with its
   `_` parts beside it, and Langfuse's files go to their Langfuse paths. In
   the next commit the option becomes the page component, a named export.
3. Build the page by the project's rules: its route under `src/routes/`, the
   state a reload should keep in search params, stories for the moved
   components the project wrote (a Langfuse copy keeps Langfuse's stories
   only), tests.
4. Delete the topic folder in the same commit as the build, remove the
   round's `PrototypeSlot` wrapper from the real section, and the Langfuse
   copies and packages that only the other options used (knip lists them).
5. Leave the setup (`src/features/prototyping/` and the `prototypes*`
   routes) for the next choice.
6. In the report, name the fields left off the page: they need a backend
   first.

## Common mistakes

| Mistake | Instead |
|---|---|
| No prototype setup, so a standalone page or an imitation of the look | Install the switcher (`setting-up-a-langfuse-frontend`) |
| A skill or setup the spec names cannot be found, and you go on without it | Tell the operator what you looked for and ask |
| An option that redraws a page around the part being chosen, or a one-off hook in the real page for the round | The real page, one spot swapped through `PrototypeSlot` |
| Options as ordinary routes or features | `src/prototypes/<topic>/`, deleted after the pick |
| Hand-written seed data or mock API | The project's copy-data command and the generated hooks; `sample.ts` only where no backend exists |
| Screenshots offered unasked | URLs; the operator looks in the browser. Screenshots only when the operator asks |
| Building the real page before the pick | Stop after handing over |
| The pick built, the topic folder kept | Delete it in the same commit as the build |
| `sample.ts` moved into `src/features/` | The field stays off the page until it has a backend |
| Files moved and reworked in one commit | Move, commit, then rework, so history follows |
