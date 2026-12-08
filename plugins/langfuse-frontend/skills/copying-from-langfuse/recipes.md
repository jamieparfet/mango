# Recipes

Each rewrite a Langfuse file needs in a project built on Vite, TanStack Router
and the `radix-ui` package, with a before (Langfuse) and an after (the project).
Use them when copying (`copying-a-component.md`, step 2) and
when a sync conflicts on one of these lines (the `syncing-with-langfuse`
skill, step 5). There are three kinds:

| Kind | Who makes it | Header bullet |
|---|---|---|
| Normalization | The script, and you by hand when copying | None |
| API recipes | You | One per recipe applied |
| Hand ports | You, at every sync | One per ported API difference |

## Normalization

Pure-text renames of Langfuse's `@radix-ui/react-<name>` imports to the
`radix-ui` package, for a project whose `package.json` depends on `radix-ui`.
`langfuse_sync.py`'s `normalize` makes exactly these, then runs the app's oxfmt
(Langfuse formats with oxfmt, its `web/.oxfmtrc.json`), before it compares or
merges; so they get no header bullet, and conflict only where the textual rewrite
missed one. Make the same renames
by hand when copying, then run the project's format command. Every other import is kept as Langfuse writes it
(`@/src/…`, `@langfuse/icons`): it resolves to the same file in the project
(`SKILL.md`, "Where a copy goes").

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

Nothing else is normalized or removed. What a copy keeps as Langfuse writes it
(`"use client"`, `forwardRef`, `eslint-disable` comments, the layer
containers) is listed in `copying-a-component.md`, step 2.3.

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

Only `useRouter` → `useNavigate` and `router.push(x)` → `void navigate({ to: x })`
are this recipe. This copy also leaves out `href` and disabled entries and
folds `onChange` into `handleSelectPage`: separate differences, each its own
bullet under `Changes:`.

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

## Hand ports

A hand port is a copy that uses a dependency at a newer major than Langfuse's,
so it cannot take Langfuse's lines as they are. To find the project's, compare
its `package.json` with Langfuse's `web/package.json` at the copy's recorded
commit.

Moving a dependency past Langfuse's major needs the operator's OK first: every
later sync then ports the copies that use it by hand.

- When copying: port Langfuse's lines to the project's major. Every ported API
  difference is a bullet under `Changes:`.
- When syncing: the `syncing-with-langfuse` skill, step 4 for a `whole` copy (the
  script still merges it, and the lines that came in are ported afterwards)
  and step 8 for a `manual` one.
