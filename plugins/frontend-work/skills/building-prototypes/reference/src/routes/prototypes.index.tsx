import { createFileRoute } from "@tanstack/react-router";

import Page from "@/src/components/layouts/Page";
import { PrototypeSwitcher } from "@/src/features/prototyping/components/PrototypeSwitcher";
import { groupPrototypes } from "@/src/features/prototyping/fns/groupPrototypes";

// Development only: vite.config.ts leaves route files whose name starts with
// "prototypes" out of a production build.
const topics = groupPrototypes(
  Object.keys(import.meta.glob("/src/prototypes/*/*.tsx")),
);

export const Route = createFileRoute("/prototypes/")({
  component: Prototypes,
});

function Prototypes() {
  return (
    <Page headerProps={{ title: "Prototypes" }}>
      <PrototypeSwitcher topics={topics} />
    </Page>
  );
}
