import { useTranslations } from "@/i18n";
import {
  ArrowDownIcon,
  ArrowUpIcon,
  CalendarIcon,
  OctagonAlertIcon,
  TimeIcon,
} from "@/icons";
import { cn } from "@/utils";
import { formatDuration, type Summary } from "../api";
import { monthLabel } from "../chart-theme";
import Card from "../components/card";
import MetricCard from "../components/metric-card";
import type { ClassHelpers } from "../use-classes";

function ChangeBadge({ percent }: { percent: number | null }) {
  if (percent === null) return null;
  // vise prekida je losije -> crveno
  const up = percent > 0;
  const Icon = up ? ArrowUpIcon : ArrowDownIcon;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-sm font-medium",
        up
          ? "bg-error-50 text-error-600 dark:bg-error-500/15 dark:text-error-500"
          : "bg-success-50 text-success-600 dark:bg-success-500/15 dark:text-success-500",
      )}
    >
      <Icon className="size-3" />
      {Math.abs(percent).toLocaleString("hr-HR", {
        maximumFractionDigits: 1,
      })}{" "}
      %
    </span>
  );
}

/** Raspon kosarice: [min,max) u ms -> "< 1 s", "1–2 s", "> 10 s" */
function binLabel(min: number, max: number | null) {
  const s = (ms: number) => (ms / 1000).toLocaleString("hr-HR");
  if (min === 0 && max !== null) return `< ${s(max)} s`;
  if (max === null) return `> ${s(min)} s`;
  return `${s(min)}–${s(max)} s`;
}

function BarList({
  items,
}: {
  items: { label: string; count: number; color?: string }[];
}) {
  const max = Math.max(1, ...items.map((i) => i.count));
  return (
    <ul className="flex flex-col gap-3">
      {items.map((i) => (
        <li key={i.label} className="flex items-center gap-3 text-sm">
          <span className="flex w-40 shrink-0 items-center gap-2 text-gray-600 dark:text-gray-300">
            {i.color && (
              <span
                className="size-2.5 shrink-0 rounded-full"
                style={{ background: i.color }}
              />
            )}
            {i.label}
          </span>
          <span className="h-2 flex-1 overflow-hidden rounded-full bg-gray-100 dark:bg-gray-800">
            <span
              className="block h-full rounded-full"
              style={{
                width: `${(i.count / max) * 100}%`,
                background: i.color ?? "#465FFF",
              }}
            />
          </span>
          <span className="w-12 text-right font-medium text-gray-800 tabular-nums dark:text-white/90">
            {i.count}
          </span>
        </li>
      ))}
    </ul>
  );
}

export default function SummaryCards({
  summary,
  classes,
}: {
  summary: Summary;
  classes: ClassHelpers;
}) {
  const t = useTranslations("rovd.consoleBreaks.cards");
  const cmp = summary.compare;

  return (
    <div className="flex flex-col gap-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3 md:gap-6">
        <MetricCard
          icon={<OctagonAlertIcon />}
          title={t("total")}
          value={summary.count}
          hint={t("totalHint", { count: summary.total_gaps })}
        />
        <MetricCard
          icon={<TimeIcon />}
          title={t("duration")}
          value={formatDuration(summary.total_ms)}
          hint={
            summary.max_ms !== null && summary.avg_ms !== null
              ? t("durationHint", {
                  max: formatDuration(summary.max_ms),
                  avg: formatDuration(summary.avg_ms),
                })
              : undefined
          }
        />
        <MetricCard
          icon={<CalendarIcon />}
          title={
            cmp
              ? t("month", { month: monthLabel(cmp.current.month) })
              : t("month", { month: "–" })
          }
          value={cmp ? cmp.current.count : t("noMonth")}
          badge={cmp && <ChangeBadge percent={cmp.change_percent} />}
          hint={
            cmp
              ? t("monthHint", {
                  month: monthLabel(cmp.previous.month),
                  count: cmp.previous.count,
                })
              : undefined
          }
        />
      </div>

      <div className="grid grid-cols-1 gap-4 md:gap-6 lg:grid-cols-2">
        <Card title={t("bins")}>
          <BarList
            items={summary.duration_bins.map((b) => ({
              label: binLabel(b.min_ms, b.max_ms),
              count: b.count,
            }))}
          />
        </Card>
        <Card title={t("byClass")}>
          <BarList
            items={summary.by_class.map((c) => ({
              label: classes.name(c.klasa),
              count: c.count,
              color: classes.color(c.klasa),
            }))}
          />
        </Card>
      </div>
    </div>
  );
}
