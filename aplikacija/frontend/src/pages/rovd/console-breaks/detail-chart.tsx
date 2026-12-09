import { useTheme } from "@/contexts";
import { useTranslations } from "@/i18n";
import { XIcon } from "@/icons";
import type { ApexOptions } from "apexcharts";
import { useEffect, useState } from "react";
import ReactApexChart from "react-apexcharts";
import {
  formatDateTime,
  formatDuration,
  getData,
  type DataResponse,
  type GapRow,
} from "../api";
import { axisLabelStyle, baseChartOptions } from "../chart-theme";
import Card from "../components/card";

/** Zapisi u sekundi za signal i referencu oko jedne rupe; rupa je osjencana. */
export default function DetailChart({
  gap,
  onClose,
}: {
  gap: GapRow;
  onClose: () => void;
}) {
  const t = useTranslations("rovd.consoleBreaks.detail");
  const { theme } = useTheme();
  const [data, setData] = useState<DataResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  // roditelj daje key po rupi, pa se stanje resetira samo
  useEffect(() => {
    getData(gap.start_utc, gap.end_utc)
      .then(setData)
      .catch((e: Error) => setError(e.message));
  }, [gap.start_utc, gap.end_utc]);

  const start = new Date(gap.start_utc).getTime();
  const end = new Date(gap.end_utc).getTime();
  const padding = data
    ? Math.round((start - new Date(data.from).getTime()) / 1000)
    : 0;

  const base = baseChartOptions(theme);
  const options: ApexOptions = {
    ...base,
    chart: {
      ...base.chart,
      type: "line",
      zoom: { enabled: true, type: "x" },
      toolbar: { show: true },
    },
    colors: ["#465FFF", "#12B76A"],
    stroke: { width: 2, curve: "stepline" },
    xaxis: {
      ...base.xaxis,
      type: "datetime",
      labels: { ...base.xaxis?.labels, datetimeUTC: false },
    },
    yaxis: {
      min: 0,
      forceNiceScale: true,
      labels: { style: axisLabelStyle(theme) },
    },
    legend: { ...base.legend, position: "top", horizontalAlign: "left" },
    tooltip: { ...base.tooltip, x: { format: "dd.MM.yyyy HH:mm:ss" } },
    annotations: {
      xaxis: [
        {
          x: start,
          x2: end,
          fillColor: "#F04438",
          opacity: 0.15,
          borderColor: "#F04438",
          label: {
            text: t("gap"),
            style: { background: "#F04438", color: "#fff" },
          },
        },
      ],
    },
  };

  const toSeries = (s: DataResponse["signal"]) => ({
    name: s.name,
    data: s.points.map((p) => ({ x: new Date(p.t).getTime(), y: p.n })),
  });

  return (
    <Card
      title={`${t("title")}: ${formatDateTime(gap.start_utc)} · ${formatDuration(gap.gap_ms)}`}
      subtitle={data ? t("subtitle", { padding }) : undefined}
      actions={
        <button
          type="button"
          onClick={onClose}
          title={t("close")}
          className="rounded-lg p-1.5 text-gray-500 hover:bg-gray-100 dark:text-gray-400 dark:hover:bg-gray-800"
        >
          <XIcon className="size-5" />
        </button>
      }
    >
      {error ? (
        <p className="text-error-600 dark:text-error-500 text-sm">{error}</p>
      ) : !data ? (
        <p className="text-sm text-gray-500 dark:text-gray-400">
          {t("loading")}
        </p>
      ) : (
        <ReactApexChart
          options={options}
          series={[toSeries(data.signal), toSeries(data.reference)]}
          type="line"
          height={300}
        />
      )}
    </Card>
  );
}
