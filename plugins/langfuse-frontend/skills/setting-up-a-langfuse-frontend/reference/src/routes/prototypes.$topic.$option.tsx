import {
  createFileRoute,
  type ErrorComponentProps,
} from "@tanstack/react-router";
import { Suspense, lazy, type ComponentType } from "react";

import Page from "@/src/components/layouts/Page";
import { PrototypeError } from "@/src/features/prototyping/components/PrototypeError";
import { PrototypeSwitcher } from "@/src/features/prototyping/components/PrototypeSwitcher";
import { groupPrototypes } from "@/src/features/prototyping/fns/groupPrototypes";
import { parsePrototypePath } from "@/src/features/prototyping/fns/parsePrototypePath";

// Development only: vite.config.ts leaves route files whose name starts with
// "prototypes" out of a production build.
const modules = import.meta.glob<{ default: ComponentType }>(
  "/src/prototypes/*/*.tsx",
);
const topics = groupPrototypes(Object.keys(modules));

// One lazy component per option file, keyed "<topic>/<option>"; a file is
// loaded the first time its option is shown. Every key holds a "/", so no
// address reaches a property of Object.prototype.
const options: Partial<Record<string, ComponentType>> = Object.fromEntries(
  Object.entries(modules).flatMap(([path, load]) => {
    const address = parsePrototypePath(path);
    return address ? [[`${address.topic}/${address.option}`, lazy(load)]] : [];
  }),
);

export const Route = createFileRoute("/prototypes/$topic/$option")({
  component: PrototypeOption,
  // Without it an option that throws reaches the router's outermost boundary,
  // which replaces the whole shell.
  errorComponent: PrototypeOptionError,
});

function PrototypeOption() {
  const current = Route.useParams();
  const Option = options[`${current.topic}/${current.option}`];

  if (!Option) {
    return (
      <Page headerProps={{ title: "Prototypes" }}>
        <PrototypeSwitcher topics={topics} current={current} />
      </Page>
    );
  }

  return (
    <>
      <PrototypeSwitcher topics={topics} current={current} />
      <Suspense fallback={null}>
        <Option />
      </Suspense>
    </>
  );
}

function PrototypeOptionError({ error }: ErrorComponentProps) {
  const current = Route.useParams();
  return (
    <>
      <PrototypeSwitcher topics={topics} current={current} />
      <PrototypeError error={error} />
    </>
  );
}
