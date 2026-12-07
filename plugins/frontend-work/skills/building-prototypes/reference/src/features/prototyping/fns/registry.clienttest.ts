import { expect, test } from "vitest";

import { groupPrototypes } from "./groupPrototypes";
import { parsePrototypePath } from "./parsePrototypePath";

test("parses an option path", () => {
  expect(
    parsePrototypePath("/src/prototypes/working-screen/option-a.tsx"),
  ).toEqual({ topic: "working-screen", option: "option-a" });
});

test.each([
  "/src/prototypes/registry.ts",
  "/src/prototypes/option-a.tsx",
  "/src/prototypes/working-screen/sample.ts",
  "/src/prototypes/working-screen/_parts.tsx",
  "/src/prototypes/working-screen/option-a.stories.tsx",
  "/src/prototypes/working-screen/option-a.clienttest.tsx",
  "/src/prototypes/working-screen/parts/option-a.tsx",
])("ignores %s", (path) => expect(parsePrototypePath(path)).toBeNull());

test("groups and sorts", () => {
  expect(
    groupPrototypes([
      "/src/prototypes/b/option-b.tsx",
      "/src/prototypes/b/option-a.tsx",
      "/src/prototypes/a/option-a.tsx",
      "/src/prototypes/b/sample.ts",
    ]),
  ).toEqual([
    { topic: "a", options: ["option-a"] },
    { topic: "b", options: ["option-a", "option-b"] },
  ]);
});

test("a topic with no option files is not listed", () => {
  expect(groupPrototypes(["/src/prototypes/c/sample.ts"])).toEqual([]);
});
