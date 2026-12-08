---
name: storybook
description: How to write Storybook stories. Use when creating or changing a `.stories.tsx` file, or when adding a component to the frontend's components folder.
---

# Writing Good Stories

Read the frontend folder's AGENTS.md (for example `ui/AGENTS.md`) for the commands that run Storybook and the story tests. If the project has no Storybook (no `.storybook/`), use the `setting-up-a-langfuse-frontend` skill first.

## Which Components Can Have Stories?

Only create stories for components that **do not** do any of the following:

- Depend on application state or data context; UI providers supplied by `.storybook/preview.tsx` are fine. A component that needs a provider the preview does not supply takes a decorator for it (a memory router, for a component that renders a router link).
- Fetch data via any private API, including the project's own generated API hooks.

Stories follow the `ComponentName.stories.tsx` filename pattern and sit beside the component. Where a project keeps copies of another project's files (see `copying-from-langfuse`), its own stories for a copy that has Langfuse's story go in a separate story file, named as the project's `AGENTS.md` says, never in the copy's story file; a copy Langfuse left without a story gets none. When the project derives a story's title from its file name (Langfuse's `.storybook/main.ts` and `.storybook/storybook-flat-story-titles.ts` do), never set `title` in the meta, which Storybook then refuses. Components covered by stories have exactly one exported or public component, except a compound primitive whose parts share one story file.

If this is not the case, suggest splitting up the file that includes the component to be covered first.

Be mindful of the breadth a story covers. A story should show a component in isolation. Page-level compositions should be rare and intentional.

## What to Do If a Component Violates the Criteria

Suggest abstracting a presentational component that does not violate the criteria and receives relevant data via props.

Make sure the props are well-defined using TypeScript.

Keep the existing component, but update it to use the newly created component for rendering. These presentational components are easier to test and easier to reuse.

## How Stories Should Be Written

- Use "CSF Next" format. A story file starts like this (the path to `.storybook/preview` is relative to the story file):

  ```tsx
  import { Trash2 } from "@langfuse/icons"

  import preview from "../../../../.storybook/preview" // relative to the story file
  import { IconButton } from "./IconButton"

  const meta = preview.meta({ component: IconButton })

  export const Disabled = meta.story({
    args: { icon: Trash2, label: "Delete", disabled: true },
  })
  ```

  Take the project's existing stories as examples.

- Cover only the relevant component by default.
- Do not use `args` on the meta story if most stories override these. Instead, define the args on each story.
- Avoid custom render functions by default.
- Do not define helper components inside story files unless the helper component is reused by multiple stories. For one-off setup, inline the stateful render logic directly in the story `render` function.
- Never use `decorators` to add styling or layout to a story. Stories should render the components as they are.
- Type args and fixtures the meta does not check with `satisfies` (`satisfies ComponentProps<typeof IconButton>`), so invalid args, decorators, and play functions are type-checked.
- Use play functions to test user-relevant interactions after render, not to compensate for complex setup or hidden dependencies.
- Prefix stories whose primary purpose is interaction test coverage with `(Test)` in the Storybook display name, for example `name: "(Test) Opens Menu"`.
- Keep `(Test)` stories sorted at the bottom of the file so showcase and product-facing stories stay grouped first.
- Name stories after the state they represent, not the implementation. Also do not include the component name in the story name.
  - Prefer: `Default`, `Empty`, `WithLongName`, `Error`, `Disabled`, `Loading`
  - Avoid: `Test1`, `CustomRenderExample`, `ButtonWithLongNameAndIcon`
- Do not create separate light-mode or dark-mode stories when the component state is otherwise identical. Use Storybook's global theme toggle to review existing stories in either theme.
- Set callbacks up as Storybook Actions by default:

  ```ts
  import { fn } from "storybook/test";
  ```

- Avoid large fixtures.
- Use the smallest meaningful data shape needed to render the state.
- If fixtures are required and may be shared, check whether a reusable helper function exists. Otherwise, create one for defining the fixture.

## Variant and Design Showcase Stories

If a component has many variants, and the point of the story is to showcase the design of a component rather than its functionality, stories may render the component multiple times.

For example, a `Button` with a `size: "sm" | "md" | "lg"` prop may have a story that shows three buttons side by side.

If the button also has a `variant: "primary" | "secondary"` prop, consider using a matrix-like UI that showcases all possible combinations.

Name a story that renders this kind of variant grid `VariantMatrix` so it appears as **Variant Matrix** in Storybook. Do not use generic names such as `AllVariants`.

These compositional stories **should not** contain Storybook play functions. They should also not allow the Storybook user to customize the predefined args, such as `size` and `variant`, via Storybook args. Having an arg for non-bound props, such as `text`, may be acceptable.

## Additional Information

- Do not add MSW.