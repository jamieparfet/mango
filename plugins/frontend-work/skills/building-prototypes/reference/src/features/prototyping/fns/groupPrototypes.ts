import { parsePrototypePath } from "./parsePrototypePath";

export type PrototypeTopic = { topic: string; options: string[] };

// The topics that hold at least one option, topics and options sorted by name.
export function groupPrototypes(paths: string[]): PrototypeTopic[] {
  const byTopic = new Map<string, string[]>();
  for (const path of paths) {
    const address = parsePrototypePath(path);
    if (!address) continue;
    byTopic.set(address.topic, [
      ...(byTopic.get(address.topic) ?? []),
      address.option,
    ]);
  }
  return [...byTopic.entries()]
    .sort(([a], [b]) => byName(a, b))
    .map(([topic, options]) => ({ topic, options: options.toSorted(byName) }));
}

function byName(a: string, b: string) {
  return a.localeCompare(b);
}
