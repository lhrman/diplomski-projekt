import { cn } from "@/utils";
import React from "react";

export interface MetricCardProps {
  icon: React.ReactNode;
  title: string;
  value: string | number;
  hint?: string;
  tooltip?: string;
  /** npr. strelica s postotkom promjene, desno od vrijednosti */
  badge?: React.ReactNode;
  className?: string;
}

export default function MetricCard({
  icon,
  title,
  value,
  hint,
  tooltip,
  badge,
  className,
}: MetricCardProps) {
  return (
    <div
      title={tooltip}
      className={cn(
        "rounded-2xl border border-gray-200 bg-white p-5 md:p-6 dark:border-gray-800 dark:bg-white/3",
        className,
      )}
    >
      <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-gray-100 text-gray-800 dark:bg-gray-800 dark:text-white/90 [&>svg]:size-6">
        {icon}
      </div>

      <div className="mt-5">
        <span className="text-sm text-gray-500 dark:text-gray-400">
          {title}
        </span>
        <div className="mt-2 flex items-center gap-2">
          <h4 className="text-title-sm font-bold text-gray-800 tabular-nums dark:text-white/90">
            {value}
          </h4>
          {badge}
        </div>
        {hint && (
          <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
            {hint}
          </p>
        )}
      </div>
    </div>
  );
}
