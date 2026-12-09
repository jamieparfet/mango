---
name: setting-up-a-langfuse-frontend
description: >
  Use when starting a new frontend on Langfuse's UI, or when a project lacks
  something another langfuse-frontend skill needs: the Langfuse clone, the
  `@/src` and `@langfuse/*` aliases, oxfmt, `.langfuse-copies.toml`, the
  prototype switcher (`src/features/prototyping/`), the Playwright MCP browser
  tools, a command the frontend's `AGENTS.md` should give, or a dev server
  that is slow or heavy to load over a network.
---

# Setting up a Langfuse frontend

What a project needs, once, before the other `langfuse-frontend` skills work
(`copying-from-langfuse`, `syncing-with-langfuse`, `building-prototypes`,
`frontend-browser-review`, `storybook`). Those skills hold no setup steps: they
send you here.

`<skill>` is the folder this `SKILL.md` is in and `<app>` the project's
frontend folder (where its `package.json` is).

## What a set-up project has

Go down the list and set up only what is missing, each in its own commit.

| Needs | Check | When missing |
|---|---|---|
| The Langfuse clone | `git -C .code-references/frontend/langfuse rev-parse HEAD` works in the main checkout | "The Langfuse clone" below |
| An app on Langfuse's UI | `<app>/tsconfig.json` and `vite.config.ts` resolve `@/src/*`, `@langfuse/icons` and `@langfuse/shared`; `<app>/package.json` depends on `radix-ui` and has Langfuse's development tools (oxlint, oxfmt, knip, `eslint-plugin-boundaries`); `<app>/node_modules/.bin/oxfmt` and `<app>/.oxfmtrc.json` exist | With the operator's yes: all of `starting-a-new-app.md` for a new app, or its step 1 for the one part an existing app lacks |
| The commands and files the skills ask for | "What `AGENTS.md` gives" below | Ask the operator, then write them into `<app>/AGENTS.md` |
| Storybook | `<app>/.storybook/main.ts` and `preview.tsx` exist | "Storybook" below |
| The prototype switcher | `<app>/src/features/prototyping/` exists | `prototype-switcher.md` |
| A dev server light enough over a network | Only when the browser reaches the dev server from another machine: `<app>/vite.config.ts` has `autoCodeSplitting: true`, a dev-only gzip middleware and no source maps on pre-bundled libraries | `dev-server-over-a-network.md` |
| The Playwright MCP browser tools | The `browser_*` tools are available or can be loaded | "The Playwright MCP server" below |
| `<app>/.langfuse-copies.toml` | Needed only when a copy sits outside `src`, `.storybook`, `public` and `packages`, or the clone is elsewhere | "`.langfuse-copies.toml`" below |

## The Langfuse clone

The clone is `.code-references/frontend/langfuse/` in the main checkout. A
worktree has none: the skills and the sync script read the main checkout's.

Fetch it with the `managing-code-references` skill of the `reference-coding`
plugin, with the operator's yes, from an entry like this in
`.code-references/manifest.toml`:

```toml
[frontend.langfuse]
url = "https://github.com/langfuse/langfuse.git"
mode = "full"   # a sync merges from its history
```

How the clone is read: `copying-from-langfuse`, "The Langfuse clone".

## What `AGENTS.md` gives

The skills name these and never spell them out. The project's root `AGENTS.md`
and `<app>/AGENTS.md` give them between them:

- The commands that start the app, and list the running processes with each
  checkout's host and ports (the "status command").
- The command that copies the main checkout's data into a worktree.
- The format, lint, typecheck and knip commands, and the ones that run the
  unit tests, the story tests and Storybook.
- How to make a worktree and how to finish a branch.
- The file that lists the project's differences from Langfuse. A project that
  names none keeps none.
- The name of the project's own story file for a Langfuse copy, and where a
  new folder is added to the lint configuration.

When a skill names one that neither file gives, ask the operator. Never guess a
command and never write a substitute (a seed script, a hand-made worktree).

## Storybook

For any app without `<app>/.storybook/`, with the operator's yes for the new
packages:

1. Install the Storybook packages Langfuse's `web/package.json` lists, with
   `@storybook/react-vite` as the framework in place of Langfuse's Next.js
   one, and add a `storybook` script (`storybook dev`) and a `build-storybook`
   script (`storybook build`). The story tests run with the unit tests,
   through the Vitest addon.
2. Copy Langfuse's `web/.storybook/` files following `copying-from-langfuse`:
   `main.ts` and `storybook-flat-story-titles.ts` set where stories are found
   and title each story from its file name.
3. `.storybook/preview.tsx` is an adapted copy of Langfuse's: it mounts the
   app's `LayerProvider` and `ThemeProvider`, as `src/main.tsx` does, and
   exports a `withMemoryRouter` decorator for components that render a router
   link.
4. Write the commands into `<app>/AGENTS.md`, then check that one story
   renders and the story tests pass.

## The Playwright MCP server

`frontend-browser-review` drives a browser only through a Playwright MCP
server's `browser_*` tools. The plugin does not ship the server: it is
registered in the harness (in Claude Code, the project's `.mcp.json`). When
the tools are missing, ask the operator to register it; until then a browser
check is reported as unconfirmed, as `frontend-browser-review` says.

## `.langfuse-copies.toml`

Optional, in `<app>`. It has two keys, `clone` and `extra_roots`; the docstring
of the sync script (`scripts/langfuse_sync.py` in the `syncing-with-langfuse`
skill) is their reference. Write it only to change a default:

```toml
extra_roots = ["oxlint.config.mts", "eslint-plugin-langfuse/src"]
```
