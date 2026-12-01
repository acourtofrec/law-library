"use client";
import { useState } from "react";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { Markdown } from "./ui";

/** Separate checkbox for the Community Board Rules (GRAM, 2026-11-28). */
export default function BoardAgree({ onDone, onCancel }: { onDone: () => void; onCancel: () => void }) {
  const { t } = useI18n();
  const [rules, setRules] = useState<any>(null);
  const [ok, setOk] = useState(false);
  if (!rules) api("/agreements/BRD").then(setRules).catch(() => {});
  const accept = async () => { await api(`/account/agreements/${rules.id}/accept`, { method: "POST" }); onDone(); };
  return (
    <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
      <div className="card max-w-2xl w-full max-h-[85vh] overflow-y-auto space-y-3">
        {rules && <Markdown text={rules.body} />}
        <label className="flex gap-2"><input type="checkbox" checked={ok} onChange={(e) => setOk(e.target.checked)} /> {t("board.agree")}</label>
        <div className="flex gap-2 justify-end">
          <button className="btn btn-ghost" onClick={onCancel}>{t("common.cancel")}</button>
          <button className="btn btn-primary" disabled={!ok || !rules} onClick={accept}>{t("common.continue")}</button>
        </div>
      </div>
    </div>
  );
}
