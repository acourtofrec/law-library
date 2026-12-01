"use client";
import { useI18n } from "@/lib/i18n";

export default function Offline() {
  const { t } = useI18n();
  return (
    <div className="card text-center space-y-2">
      <h1 className="font-serif text-2xl font-bold text-navy">{t("offline.title")}</h1>
      <p>{t("offline.body")}</p>
    </div>
  );
}
