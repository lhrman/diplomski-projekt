// Zajednicki dijelovi tablica na stranicama analize (Prekidi konzole, Duboki zaroni...).
import { ChevronDownIcon, ChevronUpIcon } from "@/icons";
import type { ReactNode } from "react";

export type Order = "asc" | "desc";

export const inputClass =
  "h-10 rounded-lg border border-gray-300 bg-transparent px-3 text-sm text-gray-800 focus:border-brand-300 focus:ring-3 focus:ring-brand-500/10 focus:outline-hidden dark:border-gray-700 dark:bg-gray-900 dark:text-white/90";

export function Field({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <label className="flex flex-col gap-1.5 text-sm text-gray-600 dark:text-gray-400">
      {label}
      {children}
    </label>
  );
}

export function SortHeader({
  label,
  active,
  order,
  onClick,
  align = "start",
}: {
  label: string;
  active: boolean;
  order: Order;
  onClick: () => void;
  align?: "start" | "end";
}) {
  return (
    <th
      className={
        align === "end"
          ? "px-4 py-3 text-end font-medium"
          : "px-4 py-3 text-start font-medium"
      }
    >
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

/** "1–20 od 65" + Prethodna/Sljedeca */
export function Pager({
  page,
  pageSize,
  total,
  onPage,
  rangeLabel,
  prevLabel,
  nextLabel,
}: {
  page: number;
  pageSize: number;
  total: number;
  onPage: (page: number) => void;
  rangeLabel: string;
  prevLabel: string;
  nextLabel: string;
}) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <div className="mt-4 flex items-center justify-between text-sm text-gray-500 dark:text-gray-400">
      <span>{total > 0 && rangeLabel}</span>
      <div className="flex gap-2">
        {[
          { label: prevLabel, to: page - 1, disabled: page === 0 },
          { label: nextLabel, to: page + 1, disabled: page + 1 >= pages },
        ].map((b) => (
          <button
            key={b.label}
            type="button"
            disabled={b.disabled}
            onClick={() => onPage(b.to)}
            className="rounded-lg border border-gray-300 px-3 py-1.5 text-gray-700 hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-40 dark:border-gray-700 dark:text-gray-300 dark:hover:bg-white/3"
          >
            {b.label}
          </button>
        ))}
      </div>
    </div>
  );
}
