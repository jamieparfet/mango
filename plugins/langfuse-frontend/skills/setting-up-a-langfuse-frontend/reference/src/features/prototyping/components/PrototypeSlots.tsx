// The drawings an option gives the real page's PrototypeSlots, by slot name
// (PrototypeSlot.tsx says how a round uses them).
import { createContext, type ReactNode } from "react";

type Drawings = Readonly<
  Partial<Record<string, (value: unknown) => ReactNode>>
>;

export const PrototypeSlotsContext = createContext<Drawings>({});

export function PrototypeSlots({
  drawings,
  children,
}: {
  drawings: Drawings;
  children: ReactNode;
}) {
  return (
    <PrototypeSlotsContext.Provider value={drawings}>
      {children}
    </PrototypeSlotsContext.Provider>
  );
}
