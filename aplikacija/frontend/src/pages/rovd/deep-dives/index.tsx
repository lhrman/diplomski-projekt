import { PageMeta } from "@/components/shared/page-meta";
import { useTranslations } from "@/i18n";
import { TimeIcon } from "@/icons";
import { useEffect, useRef, useState } from "react";
import { getDiveSummary, type DiveRow, type DiveSummary } from "../api";
import { useStatus } from "../use-status";
import DivesTable from "./dives-table";
import MonthlyChart from "./monthly-chart";
import ProfileChart from "./profile-chart";
import SummaryCards from "./summary-cards";
import TimelineChart from "./timeline-chart";

export default function DeepDivesPage() {
  const t = useTranslations("rovd");
  const { status } = useStatus();
  const [summary, setSummary] = useState<DiveSummary | null>(null);
  const [failed, setFailed] = useState(false);
  const [selected, setSelected] = useState<DiveRow | null>(null);
  const profileRef = useRef<HTMLDivElement>(null);

  const running = status?.running ?? false;
  // zaroni su obradeni ako postoji redak napretka za signal dubine
  const processed =
    status?.progress.some((p) => p.signal === status.depth_signal) ?? false;

  // ucitaj kad analiza ne radi (i ponovno kad zavrsi)
  useEffect(() => {
    if (running) return;
    getDiveSummary()
      .then((s) => {
        setSummary(s);
        setFailed(false);
      })
      .catch(() => setFailed(true));
  }, [running]);

  const select = (dive: DiveRow) => {
    setSelected(dive);
    requestAnimationFrame(() =>
      profileRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "start",
      }),
    );
  };

  const unavailable = running || failed || (status !== null && !processed);
  const deep = summary?.thresholds.deep_m ?? status?.thresholds?.deep_m;

  return (
    <>
      <PageMeta
        title={t("deepDives.metaTitle")}
        description={t("deepDives.title")}
      />

      <div className="mb-6">
        <h2 className="text-title-sm font-semibold text-gray-800 dark:text-white/90">
          {t("deepDives.title")}
        </h2>
        {deep !== undefined && (
          <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
            {t("deepDives.subtitle", { deep })}
          </p>
        )}
      </div>

      {unavailable ? (
        <div className="flex items-center gap-3 rounded-2xl border border-gray-200 bg-white p-6 text-gray-600 dark:border-gray-800 dark:bg-white/3 dark:text-gray-300">
          <TimeIcon className="size-6 shrink-0" />
          {t("unavailable")}
        </div>
      ) : (
        summary && (
          <div className="flex flex-col gap-6">
            <SummaryCards
              summary={summary}
              totalDives={status?.dives.total ?? summary.count}
              onSelect={select}
            />
            <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
              <TimelineChart onSelect={select} />
              <MonthlyChart monthly={summary.monthly} />
            </div>
            <div ref={profileRef} className="scroll-mt-24">
              {selected && (
                <ProfileChart
                  key={selected.start_utc}
                  dive={selected}
                  thresholds={summary.thresholds}
                  onClose={() => setSelected(null)}
                />
              )}
            </div>
            <DivesTable onSelect={select} />
          </div>
        )
      )}
    </>
  );
}
