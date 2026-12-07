# Starting a new app on Langfuse's UI

For a project that starts from nothing and wants Langfuse's UI. This needs a
reference app: an existing frontend that already runs on Langfuse's UI. Ask the
operator which one, and for the stack to use where the lists below name a choice.
Copy the reference's glue files, copy Langfuse's files from the clone at the
target commit, then follow `copying-a-component.md` for every file after the
shell. Langfuse paths are `web/src/<p>`; the new app keeps them as
`<app>/src/<p>`.

## 1. Tooling (copy from the reference app)

- `package.json` (keep React, TanStack Router/Query, Tailwind v4, `radix-ui`,
  zustand, `next-themes`, `clsx`, `tailwind-merge`, `lucide-react`, oxfmt,
  Vitest, Storybook; drop the reference's domain packages), `vite.config.ts`,
  `tsconfig.json`, `tsconfig.app.json`, `tsconfig.node.json`, `index.html`
  (its theme prepaint script), `.oxfmtrc.json`, `components.json`.
- The aliases that let Langfuse's imports resolve unchanged, in both tsconfigs
  and `vite.config.ts`: `@/src/*` → `./src/*`, `@langfuse/icons` →
  `./src/icons`, `@langfuse/shared` → `./packages/shared/src`.
- Icons: `packages/icons/scripts/generate.cjs` (Langfuse's generator),
  `src/icons/create-icon.tsx`, `src/icons/index.tsx`, and the `generate:icons`
  and `prepare` scripts. Every icon is imported from `@langfuse/icons`.
- `packages/shared/src/`: only the `@langfuse/shared` helpers a copy imports.
- Lint, when the reference has it: `oxlint.config.mts`, `packages/config-oxlint/`,
  the copy of Langfuse's lint plugin.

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
  empty `Page`. Check it in the browser in light and dark, phone and desktop.

## 5. After the shell

Each further component: `copying-a-component.md` (search order, header, recorded
differences). Langfuse's `ui/` and `design-system/` primitives come in with the
first file that imports them. Record every intentional difference in the copy's
header; `scripts/langfuse_sync.py` merges later Langfuse commits into them (it
looks in the app's `src`, `.storybook`, `public` and `packages`).

Once the shell works, set up prototypes (`building-prototypes`, `setting-up.md`)
so the first page's open design choices are built as options in the app.
