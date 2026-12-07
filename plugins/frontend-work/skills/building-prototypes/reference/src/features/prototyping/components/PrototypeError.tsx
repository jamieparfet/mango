import { Banner } from "@/src/components/design-system/Banner/Banner";
import Page from "@/src/components/layouts/Page";

// Shown below the switcher when an option fails to load or to render, so the
// shell and the switcher stay on screen.
export function PrototypeError({ error }: { error: unknown }) {
  return (
    <Page headerProps={{ title: "Prototypes" }}>
      <Banner variant="error" title="Option failed">
        {error instanceof Error ? error.message : String(error)}
      </Banner>
    </Page>
  );
}
