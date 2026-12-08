import { Button } from "@/src/components/design-system/Button/Button";
import { EmptyState } from "@/src/components/illustrations/EmptyState/EmptyState";

import type { PrototypeAddress } from "../types/registry";
import type { PrototypeTopic } from "../fns/groupPrototypes";

type PrototypeSwitcherProps = {
  topics: PrototypeTopic[];
  // The option on screen; left out on /prototypes.
  current?: PrototypeAddress;
};

// On an option's page, a bar that moves between the topic's options. On
// /prototypes, and at an address that names no option, the list of every
// topic and its options.
export function PrototypeSwitcher({ topics, current }: PrototypeSwitcherProps) {
  const topic =
    current && topics.find((entry) => entry.topic === current.topic);
  if (current && topic?.options.includes(current.option)) {
    return (
      <nav
        aria-label="Prototype options"
        className="flex shrink-0 flex-wrap items-center gap-2 border-b px-4 py-2 md:px-6"
      >
        <Button href="/prototypes" text="Prototypes" variant="text" size="sm" />
        <span className="text-muted-foreground text-sm">/</span>
        <span className="text-sm font-medium">{topic.topic}</span>
        <OptionLinks topic={topic} current={current.option} />
      </nav>
    );
  }

  return (
    <div className="flex flex-col gap-6">
      {current && (
        <EmptyState size="md">
          <EmptyState.Title level="h2">
            No prototype at this address
          </EmptyState.Title>
        </EmptyState>
      )}
      {topics.length === 0 ? (
        <EmptyState size="md">
          <EmptyState.Title level="h2">No prototypes</EmptyState.Title>
        </EmptyState>
      ) : (
        <ul className="flex flex-col gap-4">
          {topics.map((entry) => (
            <li key={entry.topic} className="flex flex-col gap-2">
              <h2 className="text-sm font-medium">{entry.topic}</h2>
              <OptionLinks topic={entry} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function OptionLinks({
  topic,
  current,
}: {
  topic: PrototypeTopic;
  current?: string;
}) {
  return (
    <ul className="flex flex-wrap gap-2">
      {topic.options.map((option) => (
        <li key={option}>
          <Button
            href={`/prototypes/${topic.topic}/${option}`}
            text={option}
            variant={option === current ? "primary" : "outline"}
            size="sm"
          />
        </li>
      ))}
    </ul>
  );
}
