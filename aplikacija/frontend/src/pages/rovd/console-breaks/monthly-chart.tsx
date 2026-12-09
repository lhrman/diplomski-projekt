import { useTheme } from "@/contexts";
import { useTranslations } from "@/i18n";
import type { ApexOptions } from "apexcharts";
import ReactApexChart from "react-apexcharts";
import type { Summary } from "../api";
import { baseChartOptions, monthLabel } from "../chart-theme";
import Card from "../components/card";
import type { ClassHelpers } from "../use-classes";

/** Stupcasti graf po mjesecima, slozen po klasama (redoslijed iz config.toml). */
export default function MonthlyChart({
  monthly,
  classes,
}: {
  monthly: Summary["monthly"];
  classes: ClassHelpers;
}) {
  const t = useTranslations("rovd.consoleBreaks.monthly");
  const { theme } = useTheme();

  const months = [...new Set(monthly.map((m) => m.month))].sort();
  const present = new Set(monthly.map((m) => m.klasa));
  const ids: (string | null)[] = [
    ...classes.classes.map((c) => c.id).filter((id) => present.has(id)),
    ...[...present].filter((id) => !classes.classes.some((c) => c.id === id)),
  ];

  const series = ids.map((id) => ({
    name: classes.name(id),
    data: months.map(
      (m) => monthly.find((r) => r.month === m && r.klasa === id)?.count ?? 0,
    ),
  }));

  const base = baseChartOptions(theme);
  const options: ApexOptions = {
    ...base,
    chart: {
      ...base.chart,
      type: "bar",
      stacked: true,
      toolbar: { show: false },
    },
    colors: ids.map((id) => classes.color(id)),
    plotOptions: { bar: { columnWidth: "60%", borderRadius: 3 } },
    xaxis: { ...base.xaxis, categories: months.map(monthLabel) },
    legend: { ...base.legend, position: "top", horizontalAlign: "left" },
  };

  return (
    <Card title={t("title")} subtitle={t("subtitle")}>
      <ReactApexChart
        options={options}
        series={series}
        type="bar"
        height={320}
      />
    </Card>
  );
}
