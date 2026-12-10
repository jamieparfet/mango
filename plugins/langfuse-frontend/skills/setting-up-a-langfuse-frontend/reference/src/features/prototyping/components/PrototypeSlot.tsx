// A spot in a real page that a prototype round draws in its own way. In the
// app, PrototypeSlot renders its children: the real section. An option under
// src/prototypes/ renders the real page inside PrototypeSlots, which maps a
// slot's name to the option's own drawing of that spot, given the slot's
// `value`. So an option is always the real page with one spot swapped, never
// a copy of the page. A round wraps the one spot it prototypes; the pick
// replaces the real section and removes the wrapper (src/prototypes/AGENTS.md).
import { createContext, useContext, type ReactNode } from "react";

type Drawings = Readonly<Partial<Record<string, (value: unknown) => ReactNode>>>;

const Slots = createContext<Drawings>({});

export function PrototypeSlots({
  drawings,
  children,
}: {
  drawings: Drawings;
  children: ReactNode;
}) {
  return <Slots.Provider value={drawings}>{children}</Slots.Provider>;
}

export function PrototypeSlot({
  name,
  value,
  children,
}: {
  name: string;
  // What the option's drawing is given: the data the real section draws from.
  value?: unknown;
  children: ReactNode;
}) {
  const draw = useContext(Slots)[name];
  return draw ? draw(value) : children;
}
