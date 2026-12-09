import { useTheme } from "@/contexts";
import { useTranslations } from "@/i18n";
import type { ApexOptions } from "apexcharts";
import { useEffect, useState } from "react";
import ReactApexChart from "react-apexcharts";
import {
  formatDateTime,
  formatDepth,
  formatDuration,
  getDives,
  type DiveRow,
} from "../api";
import { axisLabelStyle, baseChartOptions } from "../chart-theme";
import Card from "../components/card";

/** Svi duboki zaroni: x = pocetak, y = trajanje. Zoom po x-osi, klik -> profil. */
export default function TimelineChart({
  onSelect,
}: {
  onSelect: (d: DiveRow) => void;
}) {
  const t = useTranslations("rovd.deepDives.timeline");
  const { theme } = useTheme();
  const [rows, setRows] = useState<DiveRow[]>([]);

  useEffect(() => {
    getDives({ sort: "start_utc", order: "asc", limit: 1000 })
      .then((r) => setRows(r.rows))
      .catch(() => setRows([]));
  }, []);

  const base = baseChartOptions(theme);
  const options: ApexOptions = {
    ...base,
    chart: {
      ...base.chart,
      type: "scatter",
      zoom: { enabled: true, type: "x" },
      toolbar: { show: true, tools: { download: false } },
      events: {
        dataPointSelection: (_e, _chart, opts) => {
          const row = opts ? rows[opts.dataPointIndex] : undefined;
          if (row) onSelect(row);
        },
      },
    },
    colors: ["#465FFF"],
    markers: { size: 7, strokeWidth: 0, hover: { sizeOffset: 2 } },
    xaxis: {
      ...base.xaxis,
      type: "datetime",
      labels: { ...base.xaxis?.labels, datetimeUTC: false },
    },
    yaxis: {
      min: 0,
      title: { text: t("duration") },
      labels: { style: axisLabelStyle(theme) },
    },
    tooltip: {
      ...base.tooltip,
      intersect: true,
      shared: false,
      custom: ({ dataPointIndex }) => {
        const r = rows[dataPointIndex];
        if (!r) return "";
        return `<div class="px-3 py-2 text-xs">${formatDateTime(r.start_utc)}<br/><b>${formatDuration(r.trajanje_min * 60_000)}</b> · ${formatDepth(r.vrh_m)}</div>`;
      },
    },
  };

  const series = [
    {
      name: t("duration"),
      data: rows.map((r) => ({
        x: new Date(r.start_utc).getTime(),
        y: r.trajanje_min,
      })),
    },
  ];

  return (
    <Card title={t("title")} subtitle={t("subtitle")}>
      <ReactApexChart
        options={options}
        series={series}
        type="scatter"
        height={300}
      />
    </Card>
  );
}
