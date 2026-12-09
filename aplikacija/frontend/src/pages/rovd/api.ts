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
  thresholds?: Thresholds;
}

export interface Thresholds {
  dive_start_m: number; // zaron pocinje ispod ove dubine
  deep_m: number; // duboki zaron: vrh dublji od ovoga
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

// ---------------- stranice analize (Prekidi konzole, kasnije Zaroni...) ----------------
export interface MonthStats {
  month: string; // "2026-07"
  count: number;
  total_ms: number;
}

export interface Summary {
  signal: string;
  focus: string; // klasa za koju su kartice, npr. console_break
  total_gaps: number;
  count: number;
  total_ms: number;
  max_ms: number | null;
  avg_ms: number | null;
  compare: {
    current: MonthStats;
    previous: MonthStats;
    change_percent: number | null;
  } | null;
  duration_bins: { min_ms: number; max_ms: number | null; count: number }[];
  by_class: ClassCount[];
  monthly: { month: string; klasa: string | null; count: number }[];
}

export interface GapRow {
  start_utc: string;
  end_utc: string;
  gap_ms: number;
  klasa: string | null;
  ref_zapisa: number | null;
  ref_ocekivano: number | null;
}

export interface GapsResponse {
  total: number;
  total_ms: number;
  limit: number;
  offset: number;
  rows: GapRow[];
}

export interface GapQuery {
  klasa?: string; // "" = sve klase
  od?: string; // ISO
  do?: string; // ISO
  min_s?: number;
  sort?: "start_utc" | "end_utc" | "gap_ms" | "klasa";
  order?: "asc" | "desc";
  limit?: number;
  offset?: number;
}

export interface DataPoint {
  t: string;
  n: number;
}

export interface DataResponse {
  from: string;
  to: string;
  signal: { name: string; points: DataPoint[] };
  reference: { name: string; points: DataPoint[] };
}

function query(params: Record<string, string | number | undefined>): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== "") q.set(k, String(v));
  }
  return q.toString();
}

export const getSummary = (klasa: string) =>
  getJson<Summary>(`/api/summary?${query({ klasa })}`);

export const getGaps = (q: GapQuery) =>
  getJson<GapsResponse>(`/api/gaps?${query({ ...q })}`);

/** Detaljni graf; server vraca 400 s porukom ako je prozor predug. */
export async function getData(
  start: string,
  end: string,
): Promise<DataResponse> {
  const res = await fetch(`/api/data?${query({ start, end })}`);
  const body = await res.json();
  if (!res.ok) throw new Error(body.error ?? `${res.status} ${res.statusText}`);
  return body as DataResponse;
}

// ---------------- duboki zaroni ----------------
export interface DiveRow {
  start_utc: string;
  end_utc: string; // pocetak zadnje minute zarona
  trajanje_min: number;
  vrh_m: number;
  prekidi?: number; // broj prekida konzole tijekom zarona
}

export interface DiveSummary {
  count: number;
  total_min: number;
  avg_min: number | null;
  longest: DiveRow | null;
  deepest: DiveRow | null;
  monthly: { month: string; count: number; total_min: number }[];
  thresholds: Thresholds;
}

export interface DiveQuery {
  od?: string;
  do?: string;
  min_s?: number;
  sort?: "start_utc" | "end_utc" | "trajanje_min" | "vrh_m";
  order?: "asc" | "desc";
  limit?: number;
  offset?: number;
}

export interface DiveProfile {
  from: string;
  to: string;
  every_s: number;
  points: { t: string; d: number }[];
  breaks: { start_utc: string; end_utc: string; gap_ms: number }[];
}

export const getDiveSummary = () => getJson<DiveSummary>("/api/dives/summary");

export const getDives = (q: DiveQuery) =>
  getJson<{ total: number; rows: DiveRow[] }>(`/api/dives?${query({ ...q })}`);

export async function getDiveProfile(
  start: string,
  end: string,
): Promise<DiveProfile> {
  const res = await fetch(`/api/dives/profile?${query({ start, end })}`);
  const body = await res.json();
  if (!res.ok) throw new Error(body.error ?? `${res.status} ${res.statusText}`);
  return body as DiveProfile;
}

/** Stvarno trajanje zarona u ms (end_utc je pocetak zadnje minute). */
export const diveMs = (d: DiveRow) => d.trajanje_min * 60_000;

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

/** 7331849592 ms -> "84 d 20 h", 125000 -> "2 min 5 s", 420 -> "0,42 s". */
export function formatDuration(ms: number): string {
  if (ms < 60_000) {
    const sec = ms / 1000;
    return `${sec.toLocaleString("hr-HR", { maximumFractionDigits: sec < 10 ? 2 : 1 })} s`;
  }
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

/** 2516.32 -> "2516 m" */
export const formatDepth = (m: number) =>
  `${m.toLocaleString("hr-HR", { maximumFractionDigits: 0 })} m`;
