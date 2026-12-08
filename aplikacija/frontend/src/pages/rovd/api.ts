// Pozivi prema Flask serveru (server.py). Vite proxy salje /api na localhost:5000.

export interface ProgressRow {
  signal: string;
  done_until: string; // ISO, UTC
  percent: number;
}

export interface ClassCount {
  klasa: string | null; // null = jos nerazvrstano
  count: number;
  total_ms: number;
}

export interface Status {
  running: boolean;
  gap_signal: string;
  depth_signal: string;
  progress: ProgressRow[];
  counts: ClassCount[];
  dives: { total: number; deep: number };
}

export interface GapClass {
  id: string;
  naziv: string;
  opis: string;
}

async function getJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  // 409 = analiza vec radi; to nije greska za sucelje
  if (!res.ok && res.status !== 409) {
    throw new Error(`${res.status} ${res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export const getStatus = () => getJson<Status>("/api/status");
export const getClasses = () => getJson<GapClass[]>("/api/classes");
export const startAnalysis = () =>
  getJson<{ started: boolean }>("/api/run", { method: "POST" });

// ---------------- formatiranje ----------------
const TIMEZONE = "Europe/Zagreb";

export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString("en-GB", {
    timeZone: TIMEZONE,
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** 7331849592 ms -> "84 d 20 h", 125000 -> "2 min 5 s". */
export function formatDuration(ms: number): string {
  const s = Math.round(ms / 1000);
  const units: [number, string][] = [
    [86400, "d"],
    [3600, "h"],
    [60, "min"],
    [1, "s"],
  ];
  const parts: string[] = [];
  let rest = s;
  for (const [size, label] of units) {
    const n = Math.floor(rest / size);
    if (n > 0) parts.push(`${n} ${label}`);
    rest -= n * size;
    if (parts.length === 2) break;
  }
  return parts.length ? parts.join(" ") : "0 s";
}
