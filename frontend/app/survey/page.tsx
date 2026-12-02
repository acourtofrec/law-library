"use client";
import Link from "next/link";
import { useState } from "react";
import { ErrorNote, PageTitle, StatusBadge } from "@/components/ui";
import { api } from "@/lib/api";

export default function Survey() {
  const [q, setQ] = useState("");
  const [kind, setKind] = useState("statute");
  const [r, setR] = useState<any>(null);
  const [err, setErr] = useState<any>(null);
  const run = async (e: React.FormEvent) => {
    e.preventDefault(); setErr(null);
    try { setR(await api(`/research/survey?q=${encodeURIComponent(q)}${kind ? `&kind=${kind}` : ""}`)); } catch (x) { setErr(x); }
  };
  return (
    <div className="space-y-4">
      <PageTitle>50-state survey</PageTitle>
      <form onSubmit={run} className="card grid gap-3 sm:grid-cols-4">
        <input className="input sm:col-span-2" value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. fee waiver indigent, adverse possession" />
        <select className="input" value={kind} onChange={(e) => setKind(e.target.value)} aria-label="Kind">
          <option value="">All kinds</option>
          {["statute", "regulation", "rule", "opinion", "constitution", "form"].map((k) => <option key={k} value={k}>{k}</option>)}
        </select>
        <button className="btn btn-primary">Survey</button>
      </form>
      <ErrorNote error={err} />
      {r && (
        <div className="grid gap-3 md:grid-cols-2">
          {r.jurisdictions.map((j: any) => (
            <section key={j.code} className="card">
              <h2 className="font-semibold text-navy">{j.name}</h2>
              {j.results.length === 0 ? <p className="text-sm text-black/60">{j.loaded ? "No match." : "Not loaded yet."}</p> : (
                <ul className="text-sm space-y-1 mt-1">
                  {j.results.map((d: any) => (
                    <li key={d.id}><Link className="underline" href={`/cases/${d.id}`}>{d.title}</Link> {d.citation} <StatusBadge status={d.status} /></li>
                  ))}
                </ul>
              )}
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
