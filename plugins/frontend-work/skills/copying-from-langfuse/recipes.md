# Recipes

Each rewrite a Langfuse file needs in a project built on Vite, TanStack Router
and the `radix-ui` package, with a before (Langfuse) and an after (the project).
Use them when copying (`copying-a-component.md`, step 2) and
when a sync conflicts on one of these lines (`syncing-with-langfuse.md`,
step 5).

## Normalization

Pure-text renames of Langfuse's `@radix-ui/react-<name>` imports to the
`radix-ui` package, for a project whose `package.json` depends on `radix-ui`.
`langfuse_sync.py`'s `normalize` makes exactly these, then runs the app's oxfmt
(Langfuse formats with oxfmt, its `web/.oxfmtrc.json`), before it compares or
merges; so they never conflict and get no header bullet. Make the same renames
by hand when copying, then run the project's format command. Every other import is kept as Langfuse writes it
(`@/src/…`, `@langfuse/icons`): it resolves to the same file in the project
("Folders mirror Langfuse's").

| Langfuse | Project |
|---|---|
| `import * as TooltipPrimitive from "@radix-ui/react-tooltip";` | `import { Tooltip as TooltipPrimitive } from "radix-ui";` |
| `import { Slot } from "@radix-ui/react-slot";` … `<Slot>` | `import { Slot } from "radix-ui";` … `<Slot.Root>` |
| `import { Root, Trigger } from "@radix-ui/react-collapsible";` … `<Root><Trigger /></Root>` | `import { Collapsible as CollapsiblePrimitive } from "radix-ui";` … `<CollapsiblePrimitive.Root><CollapsiblePrimitive.Trigger /></CollapsiblePrimitive.Root>` |

- A named import that includes the package's own name (`Slot` from
  `react-slot`) binds that name, and each use of it becomes `<Name>.Root`. Any
  other named import binds `<Name>Primitive` (or the alias of the file's
  `import * as` of the same package), and each use of a member `M` becomes
  `<alias>.M`.
- `@radix-ui/react-<name>` for `primitive`, `arrow`, `collection`, `context`,
  `dismissable-layer`, `focus-guards`, `focus-scope`, `menu`, `popper`,
  `presence` and `roving-focus` comes from `radix-ui/internal` instead of
  `radix-ui`.
- The rewrite of uses is textual: a bare imported name inside a string or a
  comment is rewritten too. Check such a line by hand.

Kept as Langfuse writes them, never normalized or removed: `"use client"`,
`forwardRef`, `eslint-disable` comments, and the layer containers
(`useLayerContainer`, with no `z-50`).

## API recipes

The same idea through the project's API. These are edits, not normalization: each
is a bullet under `Changes:`, and the script merges around them like any other
change of the project's.

### `next/link` → TanStack Router `Link`

`href` becomes `to` (with `params` and `search` for a route with parameters, so
the route is type-checked); `prefetch` is dropped (TanStack prefetches only when
asked). From Langfuse's `web/src/components/design-system/TextLink/TextLink.tsx`:

```tsx
// Langfuse
import Link from "next/link";

<Link href={path} prefetch={false} className="text-link …">
```

```tsx
// Project
import { Link } from "@tanstack/react-router";

<Link to="/skills/$skillId" params={{ skillId }} className="text-link …">
```

### `next/router` and `next/navigation` `push` → `useNavigate`

`useNavigate()` is called at component or custom-hook scope, where
`useRouter()` was; `navigate({ to })` is called inside the callback, where
`router.push(x)` was, with `void` (it returns a promise). `router.replace(x)`
is `navigate({ to: x, replace: true })`. From Langfuse's
`web/src/components/PagedSettingsContainer.tsx:54,68-77`:

```tsx
// Langfuse
import { useRouter } from "next/router";

const router = useRouter();
const onChange = (newSlug: string) => {
  router.push(settingsPath(router.asPath, newSlug));
};
const handleSelectPage = (key: string) => {
  const page = availablePages.find((p) => pageKey(p) === key);
  if (!page || page.disabledReason) return;
  if ("href" in page) router.push(page.href);
  else onChange(page.slug);
};
```

```tsx
// Project
import { useNavigate } from "@tanstack/react-router";

const navigate = useNavigate();
const handleSelectPage = (key: string) => {
  const page = pages.find((p) => pageKey(p) === key);
  if (!page) return;
  void navigate({ to: settingsPath(page.slug) });
};
```

### `router.query` → route params and search

A dynamic segment (`[projectId]` in Next's path) is a route param; a query
string key is a search param. The route file in `<app>/src/routes/` reads them
(`Route.useParams()`, `Route.useSearch()` with the route's `validateSearch`)
and passes them to the feature component as props, since a route file holds
only path, params and wiring. From
`web/src/features/ai-gateway/components/GatewayPage/GatewayPage.tsx:23-24`:

```tsx
// Langfuse
const router = useRouter();
const page =
  typeof router.query.page === "string" ? router.query.page : undefined;
```

```tsx
// Project, the route file
export const Route = createFileRoute("/<route>")({
  validateSearch: (search: Record<string, unknown>) => ({
    page: typeof search.page === "string" ? search.page : undefined,
  }),
  component: function RouteComponent() {
    const { page } = Route.useSearch();
    return <GatewayPage page={page} />;
  },
});
```

### PostHog capture calls → deleted

Delete the hook, its import and every call; keep the rest of the handler.
Also left out: `ph-no-capture` classes and `noCapture` props (session replay
only). From `web/src/components/table/DataTablePagination.tsx:18,56,251-253`:

```tsx
// Langfuse
import { usePostHogClientCapture } from "@/src/features/posthog-analytics/usePostHogClientCapture";

const capture = usePostHogClientCapture();
onClick={() => {
  table.setPageIndex(0);
  capture("table:pagination_button_click", { type: "firstPage" });
}}
```

```tsx
// Project
onClick={() => {
  table.setPageIndex(0);
}}
```

## Folders mirror Langfuse's

A copied file lives at Langfuse's path with `web/src/` replaced by `<app>/src/`,
and keeps Langfuse's file name and case. The app's `tsconfig.json` and
`vite.config.ts` resolve `@/src/*` to `<app>/src/*`, `@langfuse/icons` to
`<app>/src/icons` and `@langfuse/shared` to `<app>/packages/shared/src`, so
every import is kept as Langfuse writes it and resolves to the same file (a
project may place the icons and shared packages elsewhere: its aliases say
where):

| Langfuse | Project |
|---|---|
| `web/src/components/ui/Calendar.tsx` | `<app>/src/components/ui/Calendar.tsx` |
| `web/src/components/design-system/<Name>/<Name>.tsx` | `<app>/src/components/design-system/<Name>/<Name>.tsx` |
| `web/src/context/LayerContext/` | `<app>/src/context/LayerContext/` |
| `web/src/hooks/<hook>.ts` | `<app>/src/hooks/<hook>.ts` |
| `web/src/utils/<util>.ts` (`tailwind.ts`) | `<app>/src/utils/<util>.ts` (`tailwind.ts`) |
| `packages/icons` (`@langfuse/icons`): `src/create-icon.tsx`, the generated index | `<app>/src/icons/` (`@langfuse/icons`): `create-icon.tsx`, `index.tsx` re-exporting `generated/` |
| `packages/icons/scripts/generate.cjs` | `<app>/packages/icons/scripts/generate.cjs` (`npm run generate:icons`) |
| `packages/shared/src/<p>` (`@langfuse/shared`): `utils/stringChecks.ts`, `index.ts` | `<app>/packages/shared/src/<p>` (`@langfuse/shared`), only the exports a copy imports |
| `web/src/features/<feature>/` (`app-shell/`) | `<app>/src/features/<feature>/` (`app-shell/`) |

A CSS module (`*.module.css`) stays beside the component that imports it, as
in Langfuse.

## Hand ports

A project may keep a dependency at a newer major than Langfuse's, with the
operator's OK first: it means a hand port on every sync. Where it does, a copy cannot take Langfuse's lines as they are: a sync reads
`git diff <recorded>..<sha> -- <source>` and ports each change to the
project's major by hand (`syncing-with-langfuse.md`, step 8), and every ported
API difference is a `Changes:` bullet.

Compare the project's `package.json` with Langfuse's `web/package.json` at the
recorded commit to find them. A copy that has to be ported by hand and whose
header is `whole` is still merged by the script, and the lines that came in are
ported afterwards.
