import { useTranslations } from "@/i18n";
import { ArrowDownIcon, CalendarIcon, TargetIcon, TimeIcon } from "@/icons";
import {
  formatDateTime,
  formatDepth,
  formatDuration,
  type DiveRow,
  type DiveSummary,
} from "../api";
import MetricCard from "../components/metric-card";

/** Kartica na koju se moze kliknuti (otvara profil zarona). */
function Clickable({
  dive,
  onSelect,
  title,
  children,
}: {
  dive: DiveRow | null;
  onSelect: (d: DiveRow) => void;
  title: string;
  children: React.ReactNode;
}) {
  if (!dive) return <>{children}</>;
  return (
    <button
      type="button"
      title={title}
      onClick={() => onSelect(dive)}
      className="rounded-2xl text-start transition hover:ring-2 hover:ring-brand-500/30"
    >
      {children}
    </button>
  );
}

export default function SummaryCards({
  summary,
  totalDives,
  onSelect,
}: {
  summary: DiveSummary;
  totalDives: number;
  onSelect: (d: DiveRow) => void;
}) {
  const t = useTranslations("rovd.deepDives.cards");
  const { longest, deepest } = summary;

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 md:gap-6 xl:grid-cols-4">
      <MetricCard
        icon={<TargetIcon />}
        title={t("count")}
        value={summary.count}
        hint={t("countHint", { total: totalDives })}
      />
      <Clickable dive={longest} onSelect={onSelect} title={t("open")}>
        <MetricCard
          className="h-full"
          icon={<TimeIcon />}
          title={t("total")}
          value={formatDuration(summary.total_min * 60_000)}
          hint={
            longest
              ? t("longestHint", {
                  duration: formatDuration(longest.trajanje_min * 60_000),
                  date: formatDateTime(longest.start_utc),
                })
              : undefined
          }
        />
      </Clickable>
      <MetricCard
        icon={<CalendarIcon />}
        title={t("avg")}
        value={
          summary.avg_min !== null
            ? formatDuration(summary.avg_min * 60_000)
            : "–"
        }
        hint={t("avgHint")}
      />
      <Clickable dive={deepest} onSelect={onSelect} title={t("open")}>
        <MetricCard
          className="h-full"
          icon={<ArrowDownIcon />}
          title={t("deepest")}
          value={deepest ? formatDepth(deepest.vrh_m) : "–"}
          hint={
            deepest
              ? t("deepestHint", { date: formatDateTime(deepest.start_utc) })
              : undefined
          }
        />
      </Clickable>
    </div>
  );
}
