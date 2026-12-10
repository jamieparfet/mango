import { expect, within } from "storybook/test";

import preview from "../../../../.storybook/preview";
import { PrototypeSlot } from "./PrototypeSlot";
import { PrototypeSlots } from "./PrototypeSlots";

const meta = preview.meta({ component: PrototypeSlot });

// In the app: the real section.
export const Real = meta.story({
  args: { name: "gate", value: 3, children: <p>The real section</p> },
  play: async ({ canvasElement }) => {
    await expect(
      within(canvasElement).getByText("The real section"),
    ).toBeVisible();
  },
});

// In an option: its own drawing, given the slot's value.
export const Swapped = meta.story({
  args: { name: "gate", value: 3, children: <p>The real section</p> },
  render: (args) => (
    <PrototypeSlots
      drawings={{ gate: (value) => <p>{`Option ${String(value)}`}</p> }}
    >
      <PrototypeSlot {...args} />
    </PrototypeSlots>
  ),
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await expect(canvas.getByText("Option 3")).toBeVisible();
    await expect(
      canvas.queryByText("The real section"),
    ).not.toBeInTheDocument();
  },
});
