import { useTheme } from "@/contexts";
import { useTranslations } from "@/i18n";
import { XIcon } from "@/icons";
import type { ApexOptions } from "apexcharts";
import { useEffect, useState } from "react";
import ReactApexChart from "react-apexcharts";
import {
  formatDateTime,
  formatDepth,
  formatDuration,
  getDiveProfile,
  type DiveProfile,
  type DiveRow,
  type Thresholds,
} from "../api";
import { axisLabelStyle, baseChartOptions } from "../chart-theme";
import Card from "../components/card";

type Point = { t: number; d: number };

/** Prosjecna brzina spustanja i izranjanja (m/min): od prolaska kroz pocetnu
 *  dubinu zarona do prvog (odnosno od zadnjeg) dolaska na 95 % najvece dubine. */
function verticalSpeeds(points: Point[], startM: number) {
  if (points.length < 2) return null;
  const peak = Math.max(...points.map((p) => p.d));
  const near = 0.95 * peak;
  const first = points.find((p) => p.d > startM);
  const last = points.findLast((p) => p.d > startM);
  const bottomIn = points.find((p) => p.d >= near);
  const bottomOut = points.findLast((p) => p.d >= near);
  if (!first || !last || !bottomIn || !bottomOut) return null;
  const rate = (dm: number, ms: number) =>
    ms > 0 ? Math.round(dm / (ms / 60_000)) : null;
  return {
    peak,
    down: rate(bottomIn.d - first.d, bottomIn.t - first.t),
    up: rate(bottomOut.d - last.d, last.t - bottomOut.t),
  };
}

/** Dubina kroz vrijeme za jedan zaron; 0 m je gore kao kod pravog zarona. */
export default function ProfileChart({
  dive,
  thresholds,
  onClose,
}: {
  dive: DiveRow;
  thresholds: Thresholds;
  onClose: () => void;
}) {
  const t = useTranslations("rovd.deepDives.profile");
  const { theme } = useTheme();
  const [data, setData] = useState<DiveProfile | null>(null);
  const [error, setError] = useState<string | null>(null);

  // roditelj daje key po zaronu, pa se stanje resetira samo
  useEffect(() => {
    getDiveProfile(dive.start_utc, dive.end_utc)
      .then(setData)
      .catch((e: Error) => setError(e.message));
  }, [dive.start_utc, dive.end_utc]);

  const points: Point[] = (data?.points ?? []).map((p) => ({
    t: new Date(p.t).getTime(),
    d: p.d,
  }));
  const speeds = verticalSpeeds(points, thresholds.dive_start_m);
  const fmt = (n: number | null) =>
    n === null ? "–" : n.toLocaleString("hr-HR");

  // oznake su na suprotnim stranama jer su 10 m i 100 m blizu na skali od ~3000 m
  const thresholdLine = (
    y: number,
    text: string,
    color: string,
    side: "left" | "right",
  ) => ({
    y,
    borderColor: color,
    strokeDashArray: 6,
    label: {
      text,
      position: side,
      textAnchor: side === "left" ? "start" : "end",
      offsetY: 16,
      borderWidth: 0,
      style: { background: "transparent", color },
    },
  });

  const base = baseChartOptions(theme);
  const options: ApexOptions = {
    ...base,
    chart: {
      ...base.chart,
      type: "area",
      zoom: { enabled: true, type: "x" },
      toolbar: { show: true, tools: { download: false } },
    },
    colors: ["#465FFF"],
    stroke: { width: 2, curve: "straight" },
    fill: {
      type: "gradient",
      gradient: { opacityFrom: 0.05, opacityTo: 0.35, shadeIntensity: 0 },
    },
    xaxis: {
      ...base.xaxis,
      type: "datetime",
      labels: { ...base.xaxis?.labels, datetimeUTC: false },
    },
    yaxis: {
      reversed: true,
      min: 0,
      forceNiceScale: true,
      title: { text: t("depth") },
      labels: {
        style: axisLabelStyle(theme),
        formatter: (v) => Math.round(v).toLocaleString("hr-HR"),
      },
    },
    tooltip: {
      ...base.tooltip,
      x: { format: "dd.MM.yyyy HH:mm:ss" },
      y: { formatter: (v) => (v == null ? "" : formatDepth(v)) },
    },
    annotations: {
      yaxis: [
        thresholdLine(
          thresholds.deep_m,
          t("deep", { m: thresholds.deep_m }),
          "#F04438",
          "left",
        ),
        thresholdLine(
          thresholds.dive_start_m,
          t("start", { m: thresholds.dive_start_m }),
          "#98A2B3",
          "right",
        ),
      ],
      xaxis: (data?.breaks ?? []).map((b) => ({
        x: new Date(b.start_utc).getTime(),
        x2: new Date(b.end_utc).getTime(),
        fillColor: "#F04438",
        opacity: 0.25,
        borderColor: "#F04438",
        label: {
          text: t("break"),
          style: { background: "#F04438", color: "#fff" },
        },
      })),
    },
  };

  return (
    <Card
      title={`${t("title")}: ${formatDateTime(dive.start_utc)} · ${formatDuration(dive.trajanje_min * 60_000)}`}
      subtitle={
        data && speeds
          ? `${t("stats", {
              peak: fmt(Math.round(speeds.peak)),
              down: fmt(speeds.down),
              up: fmt(speeds.up),
            })} · ${t("breaks", { count: data.breaks.length })}`
          : undefined
      }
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
          series={[
            { name: t("depth"), data: points.map((p) => ({ x: p.t, y: p.d })) },
          ]}
          type="area"
          height={380}
        />
      )}
    </Card>
  );
}
