"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import CaseExtras from "@/components/CaseExtras";
import { ErrorNote, RequireSignIn, StatusBadge } from "@/components/ui";
import { api, fmtDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

function CaseView() {
  const { t } = useI18n();
  const { id } = useParams<{ id: string }>();
  const [c, setC] = useState<any>(null);
  const [err, setErr] = useState<any>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => { api(`/library/documents/${id}`).then(setC).catch(setErr); }, [id]);

  const save = async () => {
    await api(`/library/documents/${id}/save`, { method: "POST" });
    // keep a copy for offline reading (service worker cache)
    try { const cache = await caches.open("saved-cases"); await cache.put(`/offline-case/${id}`, new Response(JSON.stringify(c))); } catch {}
    setSaved(true);
  };

  const download = async () => {
    try {
      const r = await fetch(`/api/v1/library/documents/${id}/file`, { credentials: "include" });
      if (r.status === 402) { window.dispatchEvent(new CustomEvent("paywall", { detail: (await r.json()).detail })); return; }
      if (!r.ok) throw new Error("The library copy is not available yet.");
      const url = URL.createObjectURL(await r.blob());
      window.open(url, "_blank");
    } catch (x) { setErr(x); }
  };

  if (err) return <ErrorNote error={err} />;
  if (!c) return <p>{t("common.loading")}</p>;
  return (
    <article className="space-y-4">
      <header className="card space-y-2">
        <div className="flex flex-wrap items-center gap-2"><StatusBadge status={c.status} />{c.landmark && <span className="text-xs text-gold font-semibold">★ Landmark</span>}</div>
        <h1 className="font-serif text-2xl font-bold text-navy">{c.title}</h1>
        <p className="text-sm">{[c.citation, ...(c.parallel_citations || [])].filter(Boolean).join(" · ")}</p>
        <p className="text-sm text-black/70">{[c.court, c.jurisdiction, fmtDate(c.date), c.docket && `Docket ${c.docket}`].filter(Boolean).join(" · ")}</p>
        {c.status !== "unknown" && c.status_source && <p className="text-sm">Status source: {c.status_source}</p>}
        {c.free_cases_today && <p className="text-xs">{t("case.freecount")}: {c.free_cases_today.used} / {c.free_cases_today.limit}</p>}
        <div className="flex gap-2">
          <button className="btn btn-ghost text-sm" onClick={save} disabled={saved}>{saved ? "✓" : t("case.save")}</button>
          {c.source_url && <a className="btn btn-ghost text-sm" href={c.source_url} target="_blank" rel="noreferrer">Official source</a>}
          {c.has_file && <button className="btn btn-ghost text-sm" onClick={download}>⬇ {c.has_pdf ? "Library PDF" : "Library copy"}</button>}
          {c.audio_url && <a className="btn btn-ghost text-sm" href={c.audio_url} target="_blank" rel="noreferrer">🔊 {t("case.listen")}</a>}
        </div>
      </header>
      {c.summary && (
        <section className="card">
          <h2 className="font-serif font-bold text-navy">{t("case.summary")}</h2>
          <p className="prose-legal">{c.summary}</p>
          <p className="text-xs text-black/60 mt-1">{t("case.summarynote")}</p>
        </section>
      )}
      <section className="card">
        <h2 className="font-serif font-bold text-navy mb-2">{t("case.text")}</h2>
        <div className="prose-legal whitespace-pre-wrap">{c.full_text || "—"}</div>
      </section>
      <div className="grid gap-4 sm:grid-cols-2">
        <section className="card">
          <h2 className="font-serif font-bold text-navy mb-2">{t("case.cites")} ({c.cites.length})</h2>
          <ul className="text-sm space-y-1">
            {c.cites.map((x: any, i: number) => (
              <li key={i}>{x.document_id ? <Link className="underline" href={`/cases/${x.document_id}`}>{x.text}</Link> : x.text}</li>
            ))}
          </ul>
        </section>
        <section className="card">
          <h2 className="font-serif font-bold text-navy mb-2">{t("case.citedby")} ({c.cited_by.length})</h2>
          <ul className="text-sm space-y-1">
            {c.cited_by.map((x: any) => (
              <li key={x.id}><Link className="underline" href={`/cases/${x.id}`}>{x.title}</Link> {x.citation}</li>
            ))}
          </ul>
        </section>
      </div>
      <CaseExtras c={c} />
    </article>
  );
}

export default function CasePage() {
  return <RequireSignIn><CaseView /></RequireSignIn>;
}
