import type { ApexOptions } from "apexcharts";

/** Zajednicke postavke grafova (font, boje osi, mreza) za svijetli i tamni nacin. */
export function axisLabelStyle(theme: string) {
  return { colors: theme === "dark" ? "#94A3B8" : "#6B7280", fontSize: "12px" };
}

export function baseChartOptions(theme: string): ApexOptions {
  const dark = theme === "dark";
  const label = axisLabelStyle(theme);
  return {
    chart: {
      fontFamily: "Outfit, sans-serif",
      foreColor: dark ? "#94A3B8" : "#6B7280",
      animations: { enabled: false },
    },
    grid: { borderColor: dark ? "#1E2640" : "#F3F4F6" },
    dataLabels: { enabled: false },
    legend: { labels: { colors: label.colors } },
    tooltip: { theme: dark ? "dark" : "light" },
    xaxis: { labels: { style: label } },
    yaxis: { labels: { style: label } },
  };
}

/** "2026-07" -> "srp 2026." */
export function monthLabel(month: string): string {
  const [y, m] = month.split("-").map(Number);
  return new Date(y, m - 1, 1).toLocaleDateString("hr-HR", {
    month: "short",
    year: "numeric",
  });
}
