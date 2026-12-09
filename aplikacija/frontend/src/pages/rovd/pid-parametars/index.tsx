import { PageMeta } from "@/components/shared/page-meta";
import { useTranslations } from "@/i18n";

export default function PIDParametars() {
  const t = useTranslations("rovd.pidParametars");

  return (
    <>
      <PageMeta title={t("metaTitle")} description={t("subtitle")} />

      <div className="mb-6">
        <h2 className="text-title-sm font-semibold text-gray-800 dark:text-white/90">
          {t("title")}
        </h2>
        <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
          {t("subtitle")}
        </p>
      </div>

      <div className="rounded-2xl border border-dashed border-gray-300 bg-white p-10 text-center text-gray-500 dark:border-gray-700 dark:bg-white/3 dark:text-gray-400">
        {t("empty")}
      </div>
    </>
  );
}
