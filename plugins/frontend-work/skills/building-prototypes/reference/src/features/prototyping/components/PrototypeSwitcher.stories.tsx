import { expect } from "storybook/test";

import preview, { withMemoryRouter } from "../../../../.storybook/preview";
import { PrototypeSwitcher } from "./PrototypeSwitcher";

const topics = [
  { topic: "backtest-list", options: ["option-a", "option-b"] },
  {
    topic: "working-screen",
    options: ["option-a", "option-b", "option-c"],
  },
];

// The switcher renders router links, so its stories get the memory router.
const meta = preview.meta({
  component: PrototypeSwitcher,
  decorators: [withMemoryRouter],
});

export const Default = meta.story({
  args: { topics, current: { topic: "working-screen", option: "option-b" } },
  play: async ({ canvas }) => {
    await expect(
      canvas.getByRole("link", { name: "option-c" }),
    ).toHaveAttribute("href", "/prototypes/working-screen/option-c");
    await expect(
      canvas.getByRole("link", { name: "Prototypes" }),
    ).toHaveAttribute("href", "/prototypes");
    // Only the current topic's options are listed.
    await expect(canvas.queryByText("backtest-list")).toBeNull();
  },
});

export const Topics = meta.story({
  args: { topics },
  play: async ({ canvas }) => {
    await expect(canvas.getByText("backtest-list")).toBeVisible();
    await expect(canvas.getByText("working-screen")).toBeVisible();
    await expect(canvas.getAllByRole("link")).toHaveLength(5);
  },
});

export const NoPrototypes = meta.story({
  args: { topics: [] },
  play: async ({ canvas }) => {
    await expect(canvas.getByText("No prototypes")).toBeVisible();
  },
});

export const UnknownAddress = meta.story({
  args: { topics, current: { topic: "working-screen", option: "option-z" } },
  play: async ({ canvas }) => {
    const message = canvas.getByText("No prototype at this address");
    const firstTopic = canvas.getByText("backtest-list");
    await expect(message).toBeVisible();
    await expect(message.compareDocumentPosition(firstTopic)).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
    await expect(canvas.getAllByRole("link")).toHaveLength(5);
  },
});
