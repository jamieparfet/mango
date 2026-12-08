import type { PrototypeAddress } from "../types/registry";

// An option file is src/prototypes/<topic>/<option>.tsx. Stories, tests and
// files whose name starts with "_" sit beside options as their parts.
const optionPath = /^\/src\/prototypes\/([^/]+)\/([^/]+)\.tsx$/;

export function parsePrototypePath(path: string): PrototypeAddress | null {
  const match = optionPath.exec(path);
  if (!match) return null;
  const [, topic, option] = match;
  if (
    option.startsWith("_") ||
    option.endsWith(".stories") ||
    option.endsWith(".clienttest")
  ) {
    return null;
  }
  return { topic, option };
}
