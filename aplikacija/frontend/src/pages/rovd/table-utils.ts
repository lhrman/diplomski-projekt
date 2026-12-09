// Pomocne funkcije za filtere tablica na stranicama analize.

/** "2026-07-01" (lokalni datum) -> ISO; "do" ukljucuje cijeli dan. */
export function dayToIso(day: string, endOfDay: boolean): string | undefined {
  if (!day) return undefined;
  const d = new Date(`${day}T00:00:00`);
  if (endOfDay) d.setDate(d.getDate() + 1);
  return d.toISOString();
}

/** "12,5" ili "12.5" -> 12.5; prazno, 0 ili neispravno -> undefined */
export function parseMin(value: string): number | undefined {
  const n = Number(value.replace(",", "."));
  return Number.isFinite(n) && n > 0 ? n : undefined;
}
