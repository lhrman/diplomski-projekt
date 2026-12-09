import { useTranslations } from "@/i18n";
import { cn } from "@/utils";
import { useEffect, useState } from "react";
import {
  formatDateTime,
  formatDepth,
  formatDuration,
  getDives,
  type DiveQuery,
  type DiveRow,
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

const PAGE_SIZE = 20;
type SortKey = NonNullable<DiveQuery["sort"]>;

export default function DivesTable({
  onSelect,
}: {
  onSelect: (d: DiveRow) => void;
}) {
  const t = useTranslations("rovd.deepDives.table");
  const [od, setOd] = useState("");
  const [doDay, setDoDay] = useState("");
  const [minS, setMinS] = useState("0");
  const [sort, setSort] = useState<SortKey>("start_utc");
  const [order, setOrder] = useState<Order>("desc");
  const [page, setPage] = useState(0);
  const [data, setData] = useState<{ total: number; rows: DiveRow[] } | null>(
    null,
  );

  useEffect(() => {
    getDives({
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
  }, [od, doDay, minS, sort, order, page]);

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
      setOrder(key === "end_utc" ? "asc" : "desc");
    }
    setPage(0);
  };

  const header = (key: SortKey, label: string, align?: "end") => (
    <SortHeader
      label={label}
      active={sort === key}
      order={order}
      onClick={() => toggleSort(key)}
      align={align}
    />
  );

  const total = data?.total ?? 0;
  // end_utc je pocetak zadnje minute; kraj zarona je minutu kasnije
  const endOf = (r: DiveRow) =>
    new Date(new Date(r.end_utc).getTime() + 60_000).toISOString();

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
      </div>

      <div className="overflow-x-auto rounded-xl border border-gray-200 dark:border-gray-800">
        <table className="w-full text-sm">
          <thead className="border-b border-gray-200 bg-gray-50 text-gray-500 dark:border-gray-800 dark:bg-white/2 dark:text-gray-400">
            <tr>
              {header("start_utc", t("start"))}
              {header("end_utc", t("end"))}
              {header("trajanje_min", t("duration"))}
              {header("vrh_m", t("depth"), "end")}
              <th className="px-4 py-3 text-end font-medium">{t("breaks")}</th>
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
                  {formatDateTime(endOf(r))}
                </td>
                <td className="px-4 py-3 whitespace-nowrap tabular-nums">
                  {formatDuration(r.trajanje_min * 60_000)}
                </td>
                <td className="px-4 py-3 text-end whitespace-nowrap tabular-nums">
                  {formatDepth(r.vrh_m)}
                </td>
                <td
                  className={cn(
                    "px-4 py-3 text-end tabular-nums",
                    r.prekidi &&
                      "text-error-600 dark:text-error-500 font-medium",
                  )}
                >
                  {r.prekidi ?? 0}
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
