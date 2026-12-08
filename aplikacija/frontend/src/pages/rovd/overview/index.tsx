import { PageMeta } from "@/components/shared/page-meta";
import { useTranslations } from "@/i18n";
import {
  AlertIcon,
  DatabaseIcon,
  OctagonAlertIcon,
  TimeIcon,
} from "@/icons";
import { type ReactNode, useEffect, useState } from "react";
import { formatDuration, getClasses, type GapClass } from "../api";
import MetricCard from "../components/metric-card";
import { useStatus } from "../use-status";
import AnalysisCard from "./analysis-card";

function SectionTitle({ children }: { children: ReactNode }) {
  return (
    <h3 className="mb-4 text-lg font-semibold text-gray-800 dark:text-white/90">
      {children}
    </h3>
  );
}

export default function OverviewPage() {
  const t = useTranslations("rovd.overview");
  const { status, error, starting, start } = useStatus();
  const [classes, setClasses] = useState<GapClass[]>([]);

  useEffect(() => {
    getClasses()
      .then(setClasses)
      .catch(() => setClasses([]));
  }, []);

  const counts = status?.counts ?? [];
  const byClass = (id: string | null) => counts.find((c) => c.klasa === id);
  const totalGaps = counts.reduce((s, c) => s + c.count, 0);
  const totalMs = counts.reduce((s, c) => s + (c.total_ms ?? 0), 0);
  const unclassified = byClass(null);

  return (
    <>
      <PageMeta title={t("metaTitle")} description={t("metaDescription")} />

      <div className="mb-6">
        <h2 className="text-title-sm font-semibold text-gray-800 dark:text-white/90">
          {t("title")}
        </h2>
        <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
          {t("subtitle")}
        </p>
      </div>

      {error && (
        <div className="mb-6 flex items-center gap-3 rounded-xl border border-error-500 bg-error-50 p-4 text-sm text-error-600 dark:border-error-500/30 dark:bg-error-500/15 dark:text-error-500">
          <AlertIcon className="size-5 shrink-0" />
          {t("serverError")}
        </div>
      )}

      <div className="flex flex-col gap-6">
        <AnalysisCard status={status} starting={starting} onStart={start} />

        <section>
          <SectionTitle>{t("gaps.title")}</SectionTitle>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 md:gap-6 xl:grid-cols-3">
            <MetricCard
              icon={<DatabaseIcon />}
              title={t("gaps.total")}
              value={totalGaps.toLocaleString("en-GB")}
              hint={t("gaps.duration", { duration: formatDuration(totalMs) })}
            />
            {classes.map((c) => {
              const row = byClass(c.id);
              return (
                <MetricCard
                  key={c.id}
                  icon={<OctagonAlertIcon />}
                  title={c.naziv}
                  tooltip={c.opis}
                  value={(row?.count ?? 0).toLocaleString("en-GB")}
                  hint={t("gaps.duration", {
                    duration: formatDuration(row?.total_ms ?? 0),
                  })}
                />
              );
            })}
            {unclassified && (
              <MetricCard
                icon={<TimeIcon />}
                title={t("gaps.unclassified")}
                value={unclassified.count.toLocaleString("en-GB")}
                hint={t("gaps.duration", {
                  duration: formatDuration(unclassified.total_ms ?? 0),
                })}
              />
            )}
          </div>
        </section>

        <section>
          <SectionTitle>{t("dives.title")}</SectionTitle>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 md:gap-6 xl:grid-cols-3">
            <MetricCard
              icon={<DatabaseIcon />}
              title={t("dives.total")}
              value={(status?.dives.total ?? 0).toLocaleString("en-GB")}
            />
            <MetricCard
              icon={<DatabaseIcon />}
              title={t("dives.deep")}
              value={(status?.dives.deep ?? 0).toLocaleString("en-GB")}
            />
          </div>
        </section>
      </div>
    </>
  );
}
