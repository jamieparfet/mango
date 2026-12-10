# The prototype switcher

For a frontend on Vite and TanStack Router's file routes, built from Langfuse's
components (see `copying-from-langfuse`). `<app>` is the frontend folder (where
its `package.json` is), `<skill>` the folder of this skill's `SKILL.md`.

Do the setup in its own commit, before the first options.

## 1. Check what it needs

- `vite.config.ts` uses `tanstackRouter()` from `@tanstack/router-plugin/vite`,
  routes are files under `<app>/src/routes/`, Vite's root is `<app>` and
  `@/src` points at `<app>/src` (as Langfuse's copies need). If not, stop and tell the
  operator: this setup does not fit, and the switcher needs another way to find
  options and to leave them out of a build.
- The switcher uses four of Langfuse's components: `design-system/Button`,
  `design-system/Banner`, `illustrations/EmptyState` and `layouts/Page`. Copy
  any the project lacks, following `copying-from-langfuse`. The reference files
  use Langfuse's own props (`<Page headerProps={{ title }}>`, `Button`'s
  `href`/`text`); where the project's copy changed them, match the copy.

## 2. Copy the files

```bash
cp -rn <skill>/reference/src/. <app>/src/
```

`-n` skips a file that already exists: compare any such file with the
reference, and if they differ, stop and ask the operator. This adds:

| File | What it is |
|---|---|
| `src/features/prototyping/fns/parsePrototypePath.ts` | Reads `<topic>/<option>` from a file path; skips `_` files, stories and tests |
| `src/features/prototyping/fns/groupPrototypes.ts` | The topics and their options, sorted |
| `src/features/prototyping/fns/registry.clienttest.ts` | Tests for both |
| `src/features/prototyping/types/registry.ts` | `PrototypeAddress` |
| `src/features/prototyping/components/PrototypeSwitcher.tsx` | The bar above an option, and the list at `/prototypes` |
| `src/features/prototyping/components/PrototypeError.tsx` | Shown when an option throws, below the switcher |
| `src/features/prototyping/components/PrototypeSlot.tsx`, `PrototypeSlots.tsx` | `PrototypeSlot` (the spot in the real page) and `PrototypeSlots` (an option's drawings of it): an option renders the real page and swaps one spot of it (`building-prototypes`, "Building the options", step 5) |
| `src/features/prototyping/components/PrototypeSlot.stories.tsx` | Stories with play tests: the real section, and the swapped one |
| `src/features/prototyping/components/PrototypeSwitcher.stories.tsx` | Stories with play tests (uses `withMemoryRouter` from `.storybook/preview`: if the preview has no memory-router decorator, add one: `SKILL.md`, "Storybook", step 3) |
| `src/routes/prototypes.index.tsx` | `/prototypes` |
| `src/routes/prototypes.$topic.$option.tsx` | `/prototypes/<topic>/<option>`; loads each option file lazily through `import.meta.glob` |

Rename `registry.clienttest.ts` if the project's Vitest `include` uses another
suffix for unit tests.

## 3. Leave prototypes out of the build

In `vite.config.ts`, a build ignores route files whose name starts with
`prototypes` and writes its own route tree, so it never rewrites the tree a
running dev server uses:

```ts
import { dirname, isAbsolute, resolve } from "node:path";
import { defineConfig, type Plugin } from "vite";

export default defineConfig(({ command }) => {
  const src = resolve(import.meta.dirname, "./src");
  const isBuild = command === "build";
  // A build writes its own route tree, so it never rewrites the one a running
  // dev server uses (src/routeTree.gen.ts).
  const buildRouteTree = resolve(src, "routeTree.build.gen.ts");
  const devRouteTree = resolve(src, "routeTree.gen");

  // Every import that names the dev tree, in any spelling ("@/src/routeTree.gen",
  // "./routeTree.gen.ts", an absolute path after the "@/src" alias), gets the
  // build's tree. Compared by path, so it holds before either file exists.
  const buildRouteTreeRedirect: Plugin = {
    name: "prototypes:build-route-tree",
    enforce: "pre",
    resolveId(source, importer) {
      const named = isAbsolute(source)
        ? source
        : source.startsWith(".") && importer
          ? resolve(dirname(importer.split("?")[0]), source)
          : null;
      return named?.replace(/\.(ts|js)$/, "") === devRouteTree
        ? buildRouteTree
        : null;
    },
  };

  return {
    plugins: [
      ...(isBuild ? [buildRouteTreeRedirect] : []),
      // A build leaves out the route files whose name starts with
      // "prototypes", so the built app has neither the prototype routes nor
      // the options they load. `tsr generate` and the dev server keep them.
      tanstackRouter({
        target: "react",
        routeFileIgnorePattern: isBuild ? "^prototypes" : undefined,
        generatedRouteTree: isBuild ? buildRouteTree : undefined,
      }),
      react(),
      // … the project's other plugins
    ],
    // … the rest of the project's config
  };
});
```

Then list `src/routeTree.build.gen.ts` wherever `src/routeTree.gen.ts` is
listed: `.gitignore`, the formatter's and the linter's ignore lists, and the
tsconfig's `exclude`.

## 4. Tell the project's tools

knip and import boundaries are Langfuse's own tools, installed with the
frontend (`starting-a-new-app.md`, step 1).

- **knip**: option files are reached only through `import.meta.glob`, so add
  them to the entries beside the routes, for example
  `"src/{routes/**/*,prototypes/*/*}.tsx"`.
- **Import boundaries** (`eslint-plugin-boundaries`, in the project's lint
  config): a `prototype` element for `src/prototypes/*` (capture the topic),
  allowed to import the app's components, features, `api`, `utils`, `hooks`
  and `icons`; and no other layer allowed to import it.

## 5. Check it

1. Start the dev server, which generates the route tree with the two new
   routes, and open `/prototypes`: it shows "No prototypes".
2. Typecheck, lint, the unit tests and the story tests, with the project's
   commands from the project's `AGENTS.md` files.
3. Add a throwaway option, `src/prototypes/check/option-a.tsx`, that renders
   the text `prototype-check`, and open `/prototypes/check/option-a`: the
   switcher bar shows above it. Make it throw: the error shows below the
   switcher, inside the app shell.
4. Run the build, and check that `dist/` holds neither the option nor the
   switcher: `grep -rlE "prototype-check|Prototype options" <app>/dist`
   prints nothing.
5. Delete the throwaway option.
