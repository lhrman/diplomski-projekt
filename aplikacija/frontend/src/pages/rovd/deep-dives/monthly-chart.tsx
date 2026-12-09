import { useTheme } from "@/contexts";
import { useTranslations } from "@/i18n";
import type { ApexOptions } from "apexcharts";
import ReactApexChart from "react-apexcharts";
import type { DiveSummary } from "../api";
import { baseChartOptions, monthLabel } from "../chart-theme";
import Card from "../components/card";

/** Broj dubokih zarona po mjesecima. */
export default function MonthlyChart({
  monthly,
}: {
  monthly: DiveSummary["monthly"];
}) {
  const t = useTranslations("rovd.deepDives.monthly");
  const { theme } = useTheme();

  const base = baseChartOptions(theme);
  const options: ApexOptions = {
    ...base,
    chart: { ...base.chart, type: "bar", toolbar: { show: false } },
    colors: ["#465FFF"],
    plotOptions: { bar: { columnWidth: "45%", borderRadius: 3 } },
    xaxis: {
      ...base.xaxis,
      categories: monthly.map((m) => monthLabel(m.month)),
    },
  };

  return (
    <Card title={t("title")} subtitle={t("subtitle")}>
      <ReactApexChart
        options={options}
        series={[{ name: t("count"), data: monthly.map((m) => m.count) }]}
        type="bar"
        height={260}
      />
    </Card>
  );
}
