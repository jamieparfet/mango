# Copying a component

How to find a component, copy a Langfuse file, record its differences and
check it. `SKILL.md` says where each copy goes;
`recipes.md` gives each rewrite with a before and after. `<clone>` is the
Langfuse clone (`SKILL.md`, "The Langfuse clone"), `<app>` the frontend folder
and `<skill>` this skill's folder.

## 1. Find it

The project copies Langfuse's UI: its components and their exact look. Look in
this order and stop at the first hit:

1. Langfuse at the commit you copy from (`git -C <clone> rev-parse --short=10 HEAD`
   when no sync has pinned one): `web/src/components/design-system/` first,
   then `web/src/components/ui/` and the rest of `web/src/components/`; for a
   whole feature (a screen, a panel, a chat), `web/src/features/` (the chat's:
   `web/src/features/in-app-agent/`). List with
   `git -C <clone> ls-tree -r --name-only <sha> -- web/src/components/`.
   When the project already has a copy of that file (`grep -rln "<langfuse path>" <app>/src`),
   use it after checking it (step 5) against Langfuse's file at `<sha>`.
2. `<app>/src/components/design-system/` (the reusable primitives, Langfuse's and
   the project's) and the feature's own `<app>/src/features/<domain>/components/`.
3. Nothing found: build it new. Feature code goes in
   `<app>/src/features/<domain>/components/`; only a reusable, presentational
   primitive goes in `<app>/src/components/design-system/<Name>/`, on Radix.
   Get the operator's approval first: name what you looked for in Langfuse
   and what you propose instead. A component built new follows Langfuse's look
   where Langfuse has a near equivalent (sizes, weights, states, cursor), so it
   sits well beside the copies.

Before designing a whole feature, look in `web/src/features/` for Langfuse's
own version of it. When there is one, tell the operator where it is when
showing the options.

## 2. Copy the file

1. Check the licence (`SKILL.md`, "Licence"): the file and everything it imports
   that you copy are outside `ee/`.
2. Write Langfuse's file at `<sha>` to its path in the project (`SKILL.md`, "Where a
   copy goes"), keeping Langfuse's file name:
   `git -C <clone> show <sha>:web/src/<path>`.
3. Apply the normalization (`recipes.md`, "Normalization"):
   `@radix-ui/react-<name>` → `radix-ui`. Every other import stays as Langfuse
   writes it (`@/src/…`, `@langfuse/icons`). Then run the project's format
   command. The script makes exactly these renames before it compares or
   merges, so a copy that differs from Langfuse only by them has an empty
   `--diff`.
4. Keep everything else as Langfuse writes it: the markup, class names, sizes,
   spacing, font weights, icons, states (hover, focus, active, disabled,
   cursor) and behaviour; `"use client"`, `forwardRef` and `eslint-disable`
   comments (a comment that comes with the copy is the copy's own, whatever the
   project's rule against such comments); and the layer containers (`useLayerContainer` from
   `@/src/context/LayerContext/LayerContext`), with no `z-50` added. Layer
   containers are part of how Langfuse's overlays paint; they are copied, never
   dropped as plumbing.
5. Rewrite what the project does through a different API with its recipe
   (`recipes.md`): `next/link`, `next/router` and `next/navigation` become the
   project's router; PostHog capture calls are deleted. Each is a bullet under
   `Changes:`.
6. Colour tokens: Langfuse's are in the project's `globals.css` under the same
   names. A token the copy uses that is missing there is added with Langfuse's
   light and dark values from `web/src/styles/globals.css` at `<sha>`, in the
   same change; tell the operator its name and values (the project's token
   notice).
7. An import of a Langfuse file the project does not have: copy that file too, the
   same way, at its Langfuse path, unless it is plumbing that draws nothing and
   does nothing the copy needs (PostHog, `ph-no-capture`, Next.js `x-chunk`
   attributes, tRPC calls, `next-auth` session reads), which is left out and
   listed under `Changes:`. Where the copy needs the data a tRPC call or a
   session read gave, read it the way the project already does and list that
   under `Changes:` too. A file in a
   folder the project's lint configuration does not know yet fails lint until
   the folder is added there. An icon is never added by hand: the project's
   `@langfuse/icons` already exports every icon its generator knows.
8. A package the copy imports that the project does not have is a new
   dependency: ask the operator first, with its licence and maintenance state.
9. Langfuse's `*.stories.tsx` beside the file is copied with it when the project
   has Storybook (as the `storybook` skill says); a copy in
   `<app>/src/components/` otherwise gets a story written as that skill says.
   Until the project has Storybook, no story is copied.

## 3. The header

The copy's first lines are one comment, followed by one blank line. For a
whole-file copy, the only form `langfuse_sync.py` merges
(`<app>/src/components/design-system/TextLink/TextLink.tsx`, shortened):

```tsx
// Copied from langfuse/langfuse:
// web/src/components/design-system/TextLink/TextLink.tsx (commit b7c53d5223).
// Changes:
// - `next/link` becomes TanStack Router's `Link`: Langfuse's `path` becomes
//   the Link's own `to`, `params` and `search`, so a route is type-checked.
// - `external` is left out: no caller links outside the app.

import { Link, type LinkComponentProps } from "@tanstack/react-router";
```

- The first line starts `// Copied from langfuse/langfuse:`; the path and the
  `(commit <sha>)` may wrap onto the next `//` line. The commit is the one you
  copied from, 10 hex characters (`git rev-parse --short=10`).
- `Changes:` lists every difference from Langfuse's file, one bullet each,
  including each recipe applied and each import cut. The normalization renames
  get no bullet: the script makes them on both sides, so they are no difference.
  A copy with no differences has no `Changes:` line.
  Add "invented" to a bullet whose difference is the project's own idea.
- A CSS file uses one `/* ... */` comment with the same text, an MDX file one
  `{/* ... */}` comment and a Markdown file (a `README.md`) one `<!-- ... -->`
  comment.

A copy that is not one whole Langfuse file (part of a file, several files, an
adapted file) starts `// Adapted from langfuse/langfuse:` and names each source
as `web/src/<path> (commit <sha>)`, with a line range (`:42-67`) for a part.
The script lists it as `manual` and never merges it; a sync compares it by hand
(`syncing-with-langfuse.md`, step 8).

## 4. Record the differences

- Any change that alters what is seen or done (a class, a size, a missing
  state, an extra prop) is a difference from Langfuse. Avoid it: no styling or
  spacing change unless the operator asks for it. When it is
  needed, it gets a header bullet labelled "invented" and a row in the
  project's list of differences from Langfuse, if it keeps one, in the same
  commit.
- A new look the project needs on a copy is a variant on that copy, recorded the
  same way, never a second file that re-exports or renames it.

## 5. Check it

1. For a copy with one source, run
   `uv run <skill>/scripts/langfuse_sync.py --app <app> --diff <file> --to <sha>`
   (`--against base`, the default, compares with the recorded commit). `--diff`
   works only for a copy with one source: for a copy whose header names several
   sources (such as a shadcn-style `sheet.tsx` built from several Langfuse files) it exits 2. For a
   multi-source copy, compare each source's excerpt (its line range, or the
   whole file) from `git -C <clone> show <sha>:<source>`
   with the copy's body by hand. Every difference is a bullet under
   `Changes:`; a difference without one is drift (`SKILL.md`).
2. Compare the copy's classes with Langfuse's source at `<sha>`: every class
   Langfuse has is there, apart from recorded differences.
3. Check it in the project's browser following the `frontend-browser-review`
   skill, on the story and on every page that renders it: the
   layout, and every state and interaction the Langfuse source defines (hover,
   focus, active, disabled, cursor, open and closed, loading, empty, error).
   There is no running Langfuse to compare against: the source is the
   reference.
4. Run the frontend's check and test commands (`ui/AGENTS.md`) on the changed
   paths.
