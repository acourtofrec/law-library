"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { ErrorNote, PageTitle, StatusBadge } from "@/components/ui";
import { api, fmtDate } from "@/lib/api";

export default function JudgePage() {
  const { id } = useParams<{ id: string }>();
  const [j, setJ] = useState<any>(null);
  const [err, setErr] = useState<any>(null);
  useEffect(() => { api(`/research/judges/${id}`).then(setJ).catch(setErr); }, [id]);
  if (err) return <ErrorNote error={err} />;
  if (!j) return null;
  const years = Object.entries(j.stats.by_year) as [string, number][];
  const max = Math.max(1, ...years.map(([, n]) => n));
  return (
    <div className="space-y-4">
      <PageTitle>{j.name}</PageTitle>
      <section className="card text-sm space-y-1">
        <p>{[j.position, j.court].filter(Boolean).join(", ")}</p>
        {j.appointed_by && <p>Appointed by {j.appointed_by}</p>}
        {(j.start_date || j.end_date) && <p>Service: {fmtDate(j.start_date) || "?"} to {j.end_date ? fmtDate(j.end_date) : "present"}</p>}
        {j.biography && <p className="whitespace-pre-wrap">{j.biography}</p>}
        <div className="flex gap-2 flex-wrap">
          {j.financial_disclosure_url && <a className="btn btn-ghost text-sm" href={j.financial_disclosure_url} target="_blank" rel="noreferrer">Financial disclosures</a>}
          {j.source_url && <a className="btn btn-ghost text-sm" href={j.source_url} target="_blank" rel="noreferrer">Official biography</a>}
        </div>
      </section>
      <section className="card">
        <h2 className="font-serif font-bold text-navy mb-2">Opinions in the library ({j.stats.opinions})</h2>
        <p className="text-sm">{Object.entries(j.stats.by_status).map(([s, n]) => `${n} ${s.replace("_", " ")}`).join(" · ")}</p>
        <div className="flex items-end gap-1 h-24 mt-2" aria-label="Opinions by year">
          {years.map(([y, n]) => <div key={y} title={`${y}: ${n}`} className="bg-navy/70 w-4" style={{ height: `${(n / max) * 100}%` }} />)}
        </div>
        <ul className="text-sm space-y-1 mt-3">
          {j.opinions.map((d: any) => <li key={d.id}><Link className="underline" href={`/cases/${d.id}`}>{d.title}</Link> {d.citation} <StatusBadge status={d.status} /></li>)}
        </ul>
      </section>
      {j.dockets.length > 0 && (
        <section className="card"><h2 className="font-serif font-bold text-navy mb-2">Dockets</h2>
          <ul className="text-sm">{j.dockets.map((d: any) => <li key={d.id}><Link className="underline" href={`/dockets/${d.id}`}>{d.title}</Link> ({d.docket_number})</li>)}</ul></section>
      )}
    </div>
  );
}
