import { Button } from "@/components/ui/button";
import {
  Progress,
  ProgressIndicator,
  ProgressTrack,
} from "@/components/ui/progress-bar";
import { Spinner } from "@/components/ui/spinner";
import { useTranslations } from "@/i18n";
import { RegenerateIcon } from "@/icons";
import { formatDateTime, type Status } from "../api";

interface StepProps {
  number: number;
  label: string;
  percent: number;
  detail: string;
}

function Step({ number, label, percent, detail }: StepProps) {
  return (
    <li className="flex gap-4">
      <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-gray-100 text-sm font-medium text-gray-700 dark:bg-gray-800 dark:text-gray-300">
        {number}
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex items-baseline justify-between gap-3">
          <span className="text-sm font-medium text-gray-800 dark:text-white/90">
            {label}
          </span>
          <span className="text-sm text-gray-500 tabular-nums dark:text-gray-400">
            {percent.toFixed(0)} %
          </span>
        </div>
        <Progress value={percent} className="mt-2">
          <ProgressTrack className="h-2 rounded-full">
            <ProgressIndicator className="rounded-full" />
          </ProgressTrack>
        </Progress>
        <p className="mt-1.5 text-xs text-gray-500 dark:text-gray-400">
          {detail}
        </p>
      </div>
    </li>
  );
}

interface AnalysisCardProps {
  status: Status | null;
  starting: boolean;
  onStart: () => void;
}

export default function AnalysisCard({
  status,
  starting,
  onStart,
}: AnalysisCardProps) {
  const t = useTranslations("rovd.overview.analysis");
  const running = status?.running ?? false;

  const row = (signal?: string) =>
    status?.progress.find((p) => p.signal === signal);
  const gaps = row(status?.gap_signal);
  const dives = row(status?.depth_signal);

  // razvrstavanje: udio rupa koje vec imaju klasu
  const total = status?.counts.reduce((s, c) => s + c.count, 0) ?? 0;
  const unclassified = status?.counts.find((c) => c.klasa === null)?.count ?? 0;
  const classifiedPct = total ? (100 * (total - unclassified)) / total : 0;

  const processed = (p?: { done_until: string }) =>
    p
      ? t("processedUntil", { date: formatDateTime(p.done_until) })
      : t("notStarted");

  return (
    <div className="rounded-2xl border border-gray-200 bg-white p-5 sm:p-6 dark:border-gray-800 dark:bg-white/3">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <h3 className="text-lg font-semibold text-gray-800 dark:text-white/90">
            {t("title")}
          </h3>
        </div>

        <Button onClick={onStart} disabled={running || starting || !status}>
          {running || starting ? (
            <Spinner className="size-5" />
          ) : (
            <RegenerateIcon />
          )}
          {t("update")}
        </Button>
      </div>

      <ol className="mt-6 flex flex-col gap-5">
        <Step
          number={1}
          label={t("steps.gaps")}
          percent={gaps?.percent ?? 0}
          detail={processed(gaps)}
        />
        <Step
          number={2}
          label={t("steps.classify")}
          percent={classifiedPct}
          detail={t("unclassified", { count: unclassified })}
        />
        <Step
          number={3}
          label={t("steps.dives")}
          percent={dives?.percent ?? 0}
          detail={processed(dives)}
        />
      </ol>
    </div>
  );
}
