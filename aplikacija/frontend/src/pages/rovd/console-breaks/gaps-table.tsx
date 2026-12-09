import { useTranslations } from "@/i18n";
import { ChevronDownIcon, ChevronUpIcon } from "@/icons";
import { cn } from "@/utils";
import { useEffect, useState } from "react";
import {
  formatDateTime,
  formatDuration,
  getGaps,
  type GapQuery,
  type GapRow,
  type GapsResponse,
} from "../api";
import Card from "../components/card";
import type { ClassHelpers } from "../use-classes";

const PAGE_SIZE = 20;
type SortKey = NonNullable<GapQuery["sort"]>;

/** "2026-07-01" (lokalni datum) -> ISO; "do" ukljucuje cijeli dan. */
function dayToIso(day: string, endOfDay: boolean): string | undefined {
  if (!day) return undefined;
  const d = new Date(`${day}T00:00:00`);
  if (endOfDay) d.setDate(d.getDate() + 1);
  return d.toISOString();
}

const inputClass =
  "h-10 rounded-lg border border-gray-300 bg-transparent px-3 text-sm text-gray-800 focus:border-brand-300 focus:ring-3 focus:ring-brand-500/10 focus:outline-hidden dark:border-gray-700 dark:bg-gray-900 dark:text-white/90";

function Field({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <label className="flex flex-col gap-1.5 text-sm text-gray-600 dark:text-gray-400">
      {label}
      {children}
    </label>
  );
}

function SortHeader({
  label,
  active,
  order,
  onClick,
}: {
  label: string;
  active: boolean;
  order: "asc" | "desc";
  onClick: () => void;
}) {
  return (
    <th className="px-4 py-3 text-left font-medium">
      <button
        type="button"
        onClick={onClick}
        className="inline-flex items-center gap-1 hover:text-gray-800 dark:hover:text-white/90"
      >
        {label}
        {active &&
          (order === "asc" ? (
            <ChevronUpIcon className="size-4" />
          ) : (
            <ChevronDownIcon className="size-4" />
          ))}
      </button>
    </th>
  );
}

export default function GapsTable({
  defaultKlasa,
  classes,
  onSelect,
}: {
  defaultKlasa: string;
  classes: ClassHelpers;
  onSelect: (row: GapRow) => void;
}) {
  const t = useTranslations("rovd.consoleBreaks.table");
  const [od, setOd] = useState("");
  const [doDay, setDoDay] = useState("");
  const [minS, setMinS] = useState("0");
  const [klasa, setKlasa] = useState(defaultKlasa);
  const [sort, setSort] = useState<SortKey>("start_utc");
  const [order, setOrder] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(0);
  const [data, setData] = useState<GapsResponse | null>(null);

  useEffect(() => {
    const min = Number(minS.replace(",", "."));
    getGaps({
      klasa,
      od: dayToIso(od, false),
      do: dayToIso(doDay, true),
      min_s: Number.isFinite(min) && min > 0 ? min : undefined,
      sort,
      order,
      limit: PAGE_SIZE,
      offset: page * PAGE_SIZE,
    })
      .then(setData)
      .catch(() => setData(null));
  }, [klasa, od, doDay, minS, sort, order, page]);

  // promjena filtera vraca na prvu stranicu
  const filter =
    <T,>(set: (v: T) => void) =>
    (v: T) => {
      set(v);
      setPage(0);
    };

  const toggleSort = (key: SortKey) => {
    if (sort === key) setOrder(order === "asc" ? "desc" : "asc");
    else {
      setSort(key);
      setOrder(key === "start_utc" || key === "gap_ms" ? "desc" : "asc");
    }
    setPage(0);
  };

  const total = data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <Card title={t("title")}>
      <div className="mb-5 flex flex-wrap items-end gap-4">
        <Field label={t("from")}>
          <input
            type="date"
            className={inputClass}
            value={od}
            onChange={(e) => filter(setOd)(e.target.value)}
          />
        </Field>
        <Field label={t("to")}>
          <input
            type="date"
            className={inputClass}
            value={doDay}
            onChange={(e) => filter(setDoDay)(e.target.value)}
          />
        </Field>
        <Field label={t("minS")}>
          <input
            type="number"
            min={0}
            step="any"
            className={cn(inputClass, "w-36")}
            value={minS}
            onChange={(e) => filter(setMinS)(e.target.value)}
          />
        </Field>
        <Field label={t("klasa")}>
          <select
            className={inputClass}
            value={klasa}
            onChange={(e) => filter(setKlasa)(e.target.value)}
          >
            <option value="">{t("all")}</option>
            {classes.classes.map((c) => (
              <option key={c.id} value={c.id}>
                {c.naziv}
              </option>
            ))}
          </select>
        </Field>
      </div>

      <div className="overflow-x-auto rounded-xl border border-gray-200 dark:border-gray-800">
        <table className="w-full text-sm">
          <thead className="border-b border-gray-200 bg-gray-50 text-gray-500 dark:border-gray-800 dark:bg-white/2 dark:text-gray-400">
            <tr>
              <SortHeader
                label={t("start")}
                active={sort === "start_utc"}
                order={order}
                onClick={() => toggleSort("start_utc")}
              />
              <SortHeader
                label={t("end")}
                active={sort === "end_utc"}
                order={order}
                onClick={() => toggleSort("end_utc")}
              />
              <SortHeader
                label={t("duration")}
                active={sort === "gap_ms"}
                order={order}
                onClick={() => toggleSort("gap_ms")}
              />
              <SortHeader
                label={t("klasa")}
                active={sort === "klasa"}
                order={order}
                onClick={() => toggleSort("klasa")}
              />
              <th className="px-4 py-3 text-right font-medium">{t("ref")}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100 text-gray-700 dark:divide-gray-800 dark:text-gray-300">
            {data?.rows.map((r) => (
              <tr
                key={r.start_utc}
                onClick={() => onSelect(r)}
                className="cursor-pointer hover:bg-gray-50 dark:hover:bg-white/3"
              >
                <td className="px-4 py-3 whitespace-nowrap tabular-nums">
                  {formatDateTime(r.start_utc)}
                </td>
                <td className="px-4 py-3 whitespace-nowrap tabular-nums">
                  {formatDateTime(r.end_utc)}
                </td>
                <td className="px-4 py-3 whitespace-nowrap tabular-nums">
                  {formatDuration(r.gap_ms)}
                </td>
                <td className="px-4 py-3 whitespace-nowrap">
                  <span className="inline-flex items-center gap-2">
                    <span
                      className="size-2.5 rounded-full"
                      style={{ background: classes.color(r.klasa) }}
                    />
                    {classes.name(r.klasa)}
                  </span>
                </td>
                <td className="px-4 py-3 text-right tabular-nums">
                  {r.ref_zapisa ?? "–"} / {r.ref_ocekivano ?? "–"}
                </td>
              </tr>
            ))}
            {data && data.rows.length === 0 && (
              <tr>
                <td
                  colSpan={5}
                  className="px-4 py-8 text-center text-gray-500 dark:text-gray-400"
                >
                  {t("empty")}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="mt-4 flex items-center justify-between text-sm text-gray-500 dark:text-gray-400">
        <span>
          {total > 0 &&
            t("range", {
              from: page * PAGE_SIZE + 1,
              to: Math.min(total, (page + 1) * PAGE_SIZE),
              total,
            })}
        </span>
        <div className="flex gap-2">
          {[
            { label: t("prev"), to: page - 1, disabled: page === 0 },
            { label: t("next"), to: page + 1, disabled: page + 1 >= pages },
          ].map((b) => (
            <button
              key={b.label}
              type="button"
              disabled={b.disabled}
              onClick={() => setPage(b.to)}
              className="rounded-lg border border-gray-300 px-3 py-1.5 text-gray-700 hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-40 dark:border-gray-700 dark:text-gray-300 dark:hover:bg-white/3"
            >
              {b.label}
            </button>
          ))}
        </div>
      </div>
    </Card>
  );
}
