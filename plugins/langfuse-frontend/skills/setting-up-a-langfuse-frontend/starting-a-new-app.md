# Starting a new app on Langfuse's UI

For a project that starts from nothing and wants Langfuse's UI. This needs a
reference app: an existing frontend that already runs on Langfuse's UI. Ask the
operator which one. Copy the reference's glue files, and copy Langfuse's files
from the clone at the target commit: the clone's HEAD when you start
(`git -C <clone> rev-parse --short=10 HEAD`), the same Langfuse commit for
every file.
Every Langfuse file, the shell's included, is copied as the
`copying-from-langfuse` skill says: at its Langfuse path, with a header and
its differences recorded. A file that cannot hold a header comment (a font,
`knip.jsonc`, `.oxfmtrc.json`) is copied without one, and its Langfuse path
and commit are written in `<app>/AGENTS.md`.

## 1. Tooling (copy from the reference app)

- `package.json` (keep React, TanStack Router/Query, Tailwind v4, `radix-ui`,
  zustand, `next-themes`, `clsx`, `tailwind-merge`, `lucide-react`, Vitest;
  drop the reference's domain packages), `vite.config.ts`, `tsconfig.json`,
  `tsconfig.app.json`, `tsconfig.node.json`, `index.html` (its theme prepaint
  script), `components.json`.
- The aliases that let Langfuse's imports resolve unchanged, in the tsconfigs
  and `vite.config.ts`: `@/src/*` → `./src/*`, `@langfuse/icons` →
  `./src/icons`, `@langfuse/shared` → `./packages/shared/src`.
- Icons: `packages/icons/scripts/generate.cjs` (Langfuse's generator),
  `src/icons/create-icon.tsx`, `src/icons/index.tsx`, and the `generate:icons`
  and `prepare` scripts. Every icon is imported from `@langfuse/icons`.
- `packages/shared/src/`: only the `@langfuse/shared` helpers a copy imports.
- Langfuse's own development tools, read from Langfuse's root `package.json`
  and `web/package.json` at the target commit: oxlint, oxfmt, knip,
  `eslint-plugin-boundaries` and Storybook, with Langfuse's configuration
  files (`knip.jsonc`, `web/oxlint.config.mts`, `web/.oxfmtrc.json`,
  `web/.storybook/`) copied into `<app>/` as the `copying-from-langfuse` skill says. Name
  the copies outside `src`, `.storybook`, `public` and `packages` in
  `extra_roots` of `<app>/.langfuse-copies.toml`.

## 2. Styles

- `src/styles/globals.css` (Langfuse's at the target commit), `src/styles/fonts.ts`,
  `public/fonts/*` (byte-exact from Langfuse's `web/public/fonts/`).
- `src/utils/tailwind.ts` (`cn`).

## 3. Providers (`src/main.tsx`)

Mount, outside in, as the reference's `src/main.tsx` does: `LayerProvider`
(`src/context/LayerContext/`, Langfuse's whole folder), `QueryClientProvider`,
`ThemeProvider` (`src/features/theming/`, `attribute="class"`), `RouterProvider`.
Mount the same `LayerProvider` and `ThemeProvider` in `.storybook/preview.tsx`.

## 4. The shell

- `src/features/app-shell/` (Langfuse's: components, contexts, stores,
  constants, CSS modules) and `src/components/nav/`.
- `src/components/layouts/app-layout/variants/AuthenticatedLayout.tsx`,
  `app-shell-chrome.ts`, `routes.tsx` (the sidebar's entries),
  `Page.tsx`, `page-header.tsx`, `breadcrumb.tsx`, `MobileTopBar.tsx`,
  `MobilePageTitle.tsx`, `MobilePageActionsContent.tsx`.
- `src/routes/__root.tsx` renders `AuthenticatedLayout`; one route renders an
  empty `Page`. Check it with the `frontend-browser-review` skill.

## 5. After the shell

Each further component: the `copying-from-langfuse` skill (search order, header, recorded
differences). Langfuse's `ui/` and `design-system/` primitives come in with the
first file that imports them. Record every intentional difference in the copy's
header; the `syncing-with-langfuse` skill merges later Langfuse commits into them (its script
looks in the app's `src`, `.storybook`, `public` and `packages`).

Once the shell works, install the prototype switcher (`prototype-switcher.md`)
so the first page's open design choices are built as options in the app.
