import { useEffect, useState } from "react";
import { getClasses, type GapClass } from "./api";

// Boje klasa redom kako su navedene u config.toml ([[klase]]).
const PALETTE = [
  "#465FFF",
  "#F79009",
  "#12B76A",
  "#F04438",
  "#EE46BC",
  "#0BA5EC",
];
const UNCLASSIFIED = "#98A2B3";

/** Klase iz config.toml (preko /api/classes) + pomocne funkcije za naziv i boju. */
export function useClasses() {
  const [classes, setClasses] = useState<GapClass[]>([]);

  useEffect(() => {
    getClasses()
      .then(setClasses)
      .catch(() => setClasses([]));
  }, []);

  const name = (id: string | null) =>
    id === null
      ? "Nerazvrstano"
      : (classes.find((c) => c.id === id)?.naziv ?? id);

  const color = (id: string | null) => {
    const i = classes.findIndex((c) => c.id === id);
    return i < 0 ? UNCLASSIFIED : PALETTE[i % PALETTE.length];
  };

  return { classes, name, color };
}

export type ClassHelpers = ReturnType<typeof useClasses>;
