---
name: building-prototypes
description: >
  Use when a spec, plan or the operator asks for prototypes, design options,
  mock-ups or alternative layouts of a page or screen to choose from; when the
  operator picks one of a project's prototypes; or when a frontend has no
  `src/prototypes/` and options are needed.
---

# Building prototypes

A prototype is one option for an open design choice, built inside the real
frontend: the project's components, its API, its routes. The options sit at
`/prototypes/<topic>/<option>` behind a switcher, only in development. The
operator opens them in the browser and picks one, and the pick becomes the real
page.

`<app>` is the frontend folder (where its `package.json` is).

## Start here

1. Read `ui/AGENTS.md` for the frontend's commands and rules.
2. Work in a worktree. If `<app>/src/features/prototyping/` does not exist,
   the project has no prototype setup: install it there first, following
   `setting-up.md`, as the branch's first commit.
3. Options are built only in `src/prototypes/`. A standalone HTML page, a hand-made copy of
   the app's look, a sketch outside the app or ordinary routes are not
   prototypes. If the setup does not fit the project (`setting-up.md`, step 1),
   stop and ask the operator.

## A page or a piece

| The choice is about | Build |
|---|---|
| A page or a screen: layout, panes, navigation, a flow | Options under `src/prototypes/<topic>/` (this skill) |
| A small piece: a toolbar, a form, a card | Side-by-side Storybook stories of the piece (`storybook`) |

## Building the options

1. Copy the main checkout's data into the worktree with the project's
   command (`ui/AGENTS.md`); never write seed scripts.
2. Write the decision the options answer in one line ("where an evaluator's
   detail opens"). If neither the spec nor the operator names it, ask the
   operator before building.
3. Make the topic folder, `src/prototypes/<topic>/`, named after the decision
   (`research-layout`). Name each option after what it is
   (`thread-column.tsx`, `collapsible-list.tsx`), not `option-a`.
4. One option is one file that default-exports a component with no props and
   renders its own `Page`. Parts the options share go in files or a folder
   starting with `_` (`_parts/ThreadList.tsx`).
5. Build from the project's components. When Langfuse has the page, one
   option is Langfuse's own layout. Copy what the options need following
   `copying-from-langfuse`:
   - a shared component (`components/ui/`, `components/design-system/` …)
     goes to its normal place;
   - a Langfuse feature's files go into the topic folder as `_` parts, with
     their copy headers, and move to `src/features/` after the pick.

   Add a package only with the operator's yes.
6. Show real data through the generated hooks. A field with no backend yet
   gets sample data in `sample.ts` in the topic folder.
7. Build 3 to 5 options, or as many as the spec names. They differ in the
   decision, not in colours or spacing, and each works: real content and its
   main interactions.
8. Check each option yourself with the Playwright MCP tools, as
   `frontend-browser-review` does: both themes, a narrow width, the console.
   Take screenshots to see the page for yourself. Send the operator
   screenshots only when they ask for them. The handover below replaces that
   skill's report, and the dev server stays running.
9. Lint, typecheck and knip pass: options follow the project's normal rules.
10. Commit the options, with the copies and packages they brought in.

## Handing over

Report, in this order:

1. The decision, in one line.
2. The URL of each option, on the worktree's web port (the project's status
   command prints it): `http://localhost:<port>/prototypes/<topic>/<option>`.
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
   The chosen option becomes the page component, a named export under
   `src/features/<feature>/components/`; its `_` parts go beside it.
3. Build the page by the project's rules: its route under `src/routes/`, the
   state a reload should keep in search params, stories for the moved
   components, tests.
4. Delete the topic folder in the same commit as the build, and the Langfuse
   copies and packages that only the other options used (knip lists them).
5. Leave the setup (`src/features/prototyping/` and the `prototypes*`
   routes) for the next choice.
6. In the report, name the fields left off the page: they need a backend
   first.

## Common mistakes

| Mistake | Instead |
|---|---|
| No prototype setup, so a standalone page or an imitation of the look | Install the setup (`setting-up.md`) |
| A skill or setup the spec names cannot be found, and you go on without it | Tell the operator what you looked for and ask |
| Options as ordinary routes or features | `src/prototypes/<topic>/`, deleted after the pick |
| Hand-written seed data or mock API | The project's copy-data command and the generated hooks; `sample.ts` only where no backend exists |
| Screenshots offered unasked | URLs; the operator looks in the browser. Screenshots only when the operator asks |
| Building the real page before the pick | Stop after handing over |
| The pick built, the topic folder kept | Delete it in the same commit as the build |
| `sample.ts` moved into `src/features/` | The field stays off the page until it has a backend |
| Files moved and reworked in one commit | Move, commit, then rework, so history follows |
