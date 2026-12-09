import { useTheme } from "@/contexts";
import { useTranslations } from "@/i18n";
import type { ApexOptions } from "apexcharts";
import { useEffect, useState } from "react";
import ReactApexChart from "react-apexcharts";
import { formatDateTime, formatDuration, getGaps, type GapRow } from "../api";
import { axisLabelStyle, baseChartOptions } from "../chart-theme";
import Card from "../components/card";

const MAX_POINTS = 1000; // server dopusta limit do 1000

/** Tockasti graf: x = vrijeme, y = trajanje (log). Zoom po x-osi, klik -> detalji. */
export default function TimelineChart({
  klasa,
  color,
  onSelect,
}: {
  klasa: string;
  color: string;
  onSelect: (row: GapRow) => void;
}) {
  const t = useTranslations("rovd.consoleBreaks.timeline");
  const { theme } = useTheme();
  const [rows, setRows] = useState<GapRow[]>([]);
  const [total, setTotal] = useState(0);

  useEffect(() => {
    getGaps({ klasa, sort: "start_utc", order: "asc", limit: MAX_POINTS })
      .then((r) => {
        setRows(r.rows);
        setTotal(r.total);
      })
      .catch(() => setRows([]));
  }, [klasa]);

  const series = [
    {
      name: t("duration"),
      data: rows.map((r) => ({
        x: new Date(r.start_utc).getTime(),
        y: Math.max(r.gap_ms, 1) / 1000,
      })),
    },
  ];

  const base = baseChartOptions(theme);
  const options: ApexOptions = {
    ...base,
    chart: {
      ...base.chart,
      type: "scatter",
      zoom: { enabled: true, type: "x" },
      toolbar: {
        show: true,
        tools: {
          download: false,
          pan: true,
          zoom: true,
          zoomin: true,
          zoomout: true,
          reset: true,
        },
      },
      events: {
        dataPointSelection: (_e, _chart, opts) => {
          const row = opts ? rows[opts.dataPointIndex] : undefined;
          if (row) onSelect(row);
        },
      },
    },
    colors: [color],
    markers: { size: 5, strokeWidth: 0, hover: { sizeOffset: 2 } },
    xaxis: {
      ...base.xaxis,
      type: "datetime",
      labels: { ...base.xaxis?.labels, datetimeUTC: false },
    },
    yaxis: {
      logarithmic: true,
      // os od 0,1 s do prve potencije od 10 iznad najdulje rupe
      min: 0.1,
      max:
        10 **
        Math.ceil(Math.log10(Math.max(1, ...series[0].data.map((p) => p.y)))),
      title: { text: t("duration") },
      labels: {
        style: axisLabelStyle(theme),
        formatter: (v) =>
          v.toLocaleString("hr-HR", { maximumFractionDigits: 2 }),
      },
    },
    tooltip: {
      ...base.tooltip,
      intersect: true,
      shared: false,
      custom: ({ dataPointIndex }) => {
        const r = rows[dataPointIndex];
        if (!r) return "";
        return `<div class="px-3 py-2 text-xs">${formatDateTime(r.start_utc)}<br/><b>${formatDuration(r.gap_ms)}</b></div>`;
      },
    },
  };

  return (
    <Card
      title={t("title")}
      subtitle={
        <>
          {t("subtitle")}
          {total > rows.length &&
            ` ${t("truncated", { shown: rows.length, total })}`}
        </>
      }
    >
      <ReactApexChart
        options={options}
        series={series}
        type="scatter"
        height={340}
      />
    </Card>
  );
}
