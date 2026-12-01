"use client";
import { useEffect, useState } from "react";
import { CaseCard, PageTitle } from "@/components/ui";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

// Educational area (GRAM, 2026-11-28): landmark cases, plus videos, podcasts and courses,
// each with an approach label so visitors can see the leaning of what they are watching.
export default function Education() {
  const { t } = useI18n();
  const [items, setItems] = useState<any[]>([]);
  const [kind, setKind] = useState("");
  const [landmarks, setLandmarks] = useState<any[]>([]);
  useEffect(() => { api(`/library/education${kind ? `?kind=${kind}` : ""}`).then(setItems).catch(() => {}); }, [kind]);
  useEffect(() => { api("/library/search?landmark=true&page_size=50").then((r) => setLandmarks(r.results)).catch(() => {}); }, []);
  return (
    <div className="space-y-4">
      <PageTitle>{t("edu.title")}</PageTitle>
      <div className="flex gap-2 flex-wrap">
        {["", "video", "podcast", "course", "article"].map((k) => (
          <button key={k} className={`btn text-sm ${kind === k ? "btn-primary" : "btn-ghost"}`} onClick={() => setKind(k)}>{k || "All"}</button>
        ))}
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        {items.map((e) => (
          <a key={e.id} href={e.url} target="_blank" rel="noreferrer" className="card hover:border-gold">
            <p className="text-xs uppercase text-black/60">{e.kind}{e.approach ? ` · ${e.approach}` : ""}</p>
            <strong className="text-navy">{e.title}</strong>
            {e.provider && <span className="block text-sm">{e.provider}</span>}
          </a>
        ))}
      </div>
      {landmarks.length > 0 && (
        <>
          <h2 className="font-serif text-xl font-bold text-navy">{t("home.landmarks")}</h2>
          <div className="grid gap-3 sm:grid-cols-2">{landmarks.map((c) => <CaseCard key={c.id} c={c} />)}</div>
        </>
      )}
    </div>
  );
}
