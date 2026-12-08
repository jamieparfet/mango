# Copying a component

How to find a component, copy a Langfuse file, record its differences and
check it. `SKILL.md` says where each copy goes and how a difference is
recorded; `recipes.md` gives each rewrite with a before and after. `<clone>`,
`<app>` and `<sync>` are as `SKILL.md` defines them.

## 1. Find it

The project copies Langfuse's UI: its components and their exact look. Look in
this order and stop at the first hit:

1. Langfuse at `<sha>`, the commit you copy from: the clone's HEAD
   (`git -C <clone> rev-parse --short=10 HEAD`), or during a sync that sync's
   target commit: `web/src/components/design-system/` first,
   then `web/src/components/ui/` and the rest of `web/src/components/`; for a
   whole feature (a screen, a panel, a chat), `web/src/features/` (the chat's:
   `web/src/features/in-app-agent/`). List with
   `git -C <clone> ls-tree -r --name-only <sha> -- web/src/components/`.
   When the project already has a copy of that file (`grep -rln "<langfuse path>" <app>/src`),
   use it after checking it (step 5).
2. `<app>/src/components/design-system/` (the reusable primitives, Langfuse's and
   the project's) and the feature's own `<app>/src/features/<domain>/components/`.
3. Nothing fits: only now may something new be built, and only with the
   operator's approval. Ask before writing any of it: name the Langfuse
   components and pages you looked at, why none fits, and what you propose.
   With approval, feature code goes in
   `<app>/src/features/<domain>/components/`, and only a reusable,
   presentational primitive in `<app>/src/components/design-system/<Name>/`,
   built on Radix. The operator names the Langfuse component whose sizes,
   weights, states and cursor it takes.

Never build a component, a page or a layout without doing this search first.
A Langfuse component or page that fits is copied, never rebuilt.

Before designing a whole feature, look in `web/src/features/` for Langfuse's
own version of it. When there is one, give the operator its Langfuse path
with your design proposal; in `building-prototypes` it is one of the options.

## 2. Copy the file

1. Write Langfuse's file at `<sha>` to its path in the project (`SKILL.md`, "Where a
   copy goes"), keeping Langfuse's file name:
   `git -C <clone> show <sha>:web/src/<path>`.
2. Apply the normalization (`recipes.md`, "Normalization"):
   `@radix-ui/react-<name>` → `radix-ui` (the project depends on `radix-ui`). Every other import stays as Langfuse
   writes it (`@/src/…`, `@langfuse/icons`). Then run the project's format
   command. The script makes exactly these renames before it compares or
   merges, so a copy that differs from Langfuse only by them has an empty
   `--diff`.
3. Keep everything else as Langfuse writes it: the markup, class names, sizes,
   spacing, font weights, icons, states (hover, focus, active, disabled,
   cursor) and behaviour; `"use client"`, `forwardRef` and `eslint-disable`
   comments (a comment that comes with the copy is the copy's own, whatever the
   project's rule against such comments); and the layer containers (`useLayerContainer` from
   `@/src/context/LayerContext/LayerContext`), with no `z-50` added. Layer
   containers are part of how Langfuse's overlays paint; they are copied, never
   dropped as plumbing. The `react-component-guidelines` and `storybook` rules are for
   components and stories the project writes: they never change a copy's
   body or a story copied from Langfuse.
4. Rewrite what the project does through a different API with its recipe
   (`recipes.md`): `next/link`, `next/router` and `next/navigation` become the
   project's router; PostHog capture calls are deleted. Each is a bullet under
   `Changes:`.
5. Colour tokens: Langfuse's are in the project's `globals.css` under the same
   names. A token the copy uses that is missing there is added with Langfuse's
   light and dark values from `web/src/styles/globals.css` at `<sha>`, in the
   same change; tell the operator its name and values.
6. An import of a Langfuse file the project does not have: copy that file too, the
   same way, at its Langfuse path, unless it is plumbing that draws nothing and
   does nothing the copy needs (PostHog, `ph-no-capture`, Next.js `x-chunk`
   attributes, tRPC calls, `next-auth` session reads), which is left out and
   listed under `Changes:`. Where the copy needs the data a tRPC call or a
   session read gave, read it the way the project already does and list that
   under `Changes:` too. When the copy lands in a
   folder the project's lint configuration does not list, add the folder
   there. An icon is never added by hand: the project's
   `@langfuse/icons` already exports every icon its generator knows.
7. A package the copy imports that the project does not have is a new
   dependency: ask the operator first.
8. Stories follow Langfuse. When Langfuse has a `*.stories.tsx` beside the
   file, copy it with the file, the same way. When Langfuse has none, the copy
   gets none: do not write a story for a component Langfuse left without one.
   The project's own scenarios for a copy that has Langfuse's story go in a
   separate story file, named as the project's `AGENTS.md` says (the
   `storybook` skill).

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
  Label a bullet "invented" as `SKILL.md`, "Recording differences", defines it.
- A CSS file uses one `/* ... */` comment with the same text, an MDX file one
  `{/* ... */}` comment and a Markdown file (a `README.md`) one `<!-- ... -->`
  comment.

A copy that is not one whole Langfuse file (part of a file, several files, an
adapted file) starts `// Adapted from langfuse/langfuse:` and names each source
by its Langfuse path, `<path> (commit <sha>)`, with a line range (`:42-67`) for a part.
So does a copy of a file outside `web/` (a `packages/` file). The script
lists these as `manual` and never merges them (a whole-file copy is `whole`);
a sync compares them by hand (the `syncing-with-langfuse` skill, step 8).

## 4. Record the differences

Record every difference as `SKILL.md`, "Recording differences", says: a header
bullet, and for one anyone would see or use also a row in the project's list,
when it keeps one.

- Make no change that alters what is seen or done (a class, a size, a
  missing state, an extra prop) unless the operator asks for it.
- A part no caller in the project uses (a prop, a variant, an entry type) may
  be left out. Each part left out is a bullet.
- A new look the project needs on a copy is a variant on that copy, recorded the
  same way, never a second file that re-exports or renames it.

## 5. Check it

1. For a copy with one source, run
   `uv run <sync> --app <app> --diff <file> --to <sha>`
   (`--against base`, the default, compares with the recorded commit). `--diff`
   works only for a copy with one source: for a copy whose header names several
   sources (such as a shadcn-style `sheet.tsx` built from several Langfuse files) it exits 2. For a
   multi-source copy, compare each source's excerpt (its line range, or the
   whole file) from `git -C <clone> show <sha>:<source>`
   with the copy's body by hand. Every difference is a bullet under
   `Changes:`; a difference with no record is drift (`SKILL.md`, "Recording
   differences").
2. Compare the copy's classes with Langfuse's source at the copy's recorded
   commit: every class
   Langfuse has is there, apart from recorded differences.
3. Check it in the project's browser following the `frontend-browser-review`
   skill, on its story when it has one and on every page that renders it: the
   layout, and every state and interaction the Langfuse source defines (hover,
   focus, active, disabled, cursor, open and closed, loading, empty, error).
   There is no running Langfuse to compare against: the source is the
   reference.
4. Run the frontend's lint, typecheck and test commands (the project's `AGENTS.md`
   files) on the changed paths.
