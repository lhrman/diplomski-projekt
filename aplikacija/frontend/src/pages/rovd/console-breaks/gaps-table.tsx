import { useTranslations } from "@/i18n";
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
import {
  Field,
  inputClass,
  Pager,
  SortHeader,
  type Order,
} from "../components/table-parts";
import { dayToIso, parseMin } from "../table-utils";
import type { ClassHelpers } from "../use-classes";

const PAGE_SIZE = 20;
type SortKey = NonNullable<GapQuery["sort"]>;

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
  const [order, setOrder] = useState<Order>("desc");
  const [page, setPage] = useState(0);
  const [data, setData] = useState<GapsResponse | null>(null);

  useEffect(() => {
    getGaps({
      klasa,
      od: dayToIso(od, false),
      do: dayToIso(doDay, true),
      min_s: parseMin(minS),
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

      <Pager
        page={page}
        pageSize={PAGE_SIZE}
        total={total}
        onPage={setPage}
        rangeLabel={t("range", {
          from: page * PAGE_SIZE + 1,
          to: Math.min(total, (page + 1) * PAGE_SIZE),
          total,
        })}
        prevLabel={t("prev")}
        nextLabel={t("next")}
      />
    </Card>
  );
}
