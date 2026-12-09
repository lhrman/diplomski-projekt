import { PageMeta } from "@/components/shared/page-meta";
import { useTranslations } from "@/i18n";
import { TimeIcon } from "@/icons";
import { useEffect, useRef, useState } from "react";
import { getSummary, type GapRow, type Summary } from "../api";
import { useClasses } from "../use-classes";
import { useStatus } from "../use-status";
import DetailChart from "./detail-chart";
import GapsTable from "./gaps-table";
import MonthlyChart from "./monthly-chart";
import SummaryCards from "./summary-cards";
import TimelineChart from "./timeline-chart";

const FOCUS = "console_break"; // klasa kojoj je stranica posvecena

export default function ConsoleBreaksPage() {
  const t = useTranslations("rovd");
  const { status } = useStatus();
  const classes = useClasses();
  const [summary, setSummary] = useState<Summary | null>(null);
  const [failed, setFailed] = useState(false);
  const [selected, setSelected] = useState<GapRow | null>(null);
  const detailRef = useRef<HTMLDivElement>(null);

  const running = status?.running ?? false;

  // ucitaj kad analiza ne radi (i ponovno kad zavrsi)
  useEffect(() => {
    if (running) return;
    getSummary(FOCUS)
      .then((s) => {
        setSummary(s);
        setFailed(false);
      })
      .catch(() => setFailed(true));
  }, [running]);

  const select = (row: GapRow) => {
    setSelected(row);
    requestAnimationFrame(() =>
      detailRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }),
    );
  };

  const unavailable =
    running || failed || (summary !== null && summary.total_gaps === 0);

  return (
    <>
      <PageMeta
        title={t("consoleBreaks.metaTitle")}
        description={t("consoleBreaks.metaDescription")}
      />

      <div className="mb-6">
        <h2 className="text-title-sm font-semibold text-gray-800 dark:text-white/90">
          {t("consoleBreaks.title")}
        </h2>
        <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
          {t("consoleBreaks.subtitle", {
            signal: summary?.signal ?? status?.gap_signal ?? "",
          })}
        </p>
      </div>

      {unavailable ? (
        <div className="flex flex-col gap-6">
          <div className="flex items-center gap-3 rounded-2xl border border-gray-200 bg-white p-6 text-gray-600 dark:border-gray-800 dark:bg-white/3 dark:text-gray-300">
            <TimeIcon className="size-6 shrink-0" />
            {t("unavailable")}
          </div>
        </div>
      ) : (
        summary && (
          <div className="flex flex-col gap-6">
            <SummaryCards summary={summary} classes={classes} />
            <MonthlyChart monthly={summary.monthly} classes={classes} />
            <TimelineChart
              klasa={FOCUS}
              color={classes.color(FOCUS)}
              onSelect={select}
            />
            <div ref={detailRef} className="scroll-mt-24">
              {selected && (
                <DetailChart
                  key={selected.start_utc}
                  gap={selected}
                  onClose={() => setSelected(null)}
                />
              )}
            </div>
            <GapsTable
              defaultKlasa={FOCUS}
              classes={classes}
              onSelect={select}
            />
          </div>
        )
      )}
    </>
  );
}
