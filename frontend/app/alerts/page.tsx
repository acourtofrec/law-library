"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { ErrorNote, PageTitle, RequireSignIn } from "@/components/ui";
import { api } from "@/lib/api";

function Alerts() {
  const [rows, setRows] = useState<any[]>([]);
  const [q, setQ] = useState("");
  const [err, setErr] = useState<any>(null);
  const load = useCallback(() => { api("/research/alerts").then(setRows).catch(setErr); }, []);
  useEffect(load, [load]);
  const add = async (e: React.FormEvent) => {
    e.preventDefault(); setErr(null);
    try { await api("/research/alerts", { method: "POST", json: { kind: "search", query: q } }); setQ(""); load(); } catch (x) { setErr(x); }
  };
  const remove = async (id: string) => { await api(`/research/alerts/${id}`, { method: "DELETE" }); load(); };
  return (
    <div className="space-y-4">
      <PageTitle>My alerts</PageTitle>
      <p className="text-sm">New results arrive in your Messages tab (and by email if you allow it). Follow a case from its page, or a docket from the docket page.</p>
      <form onSubmit={add} className="card flex gap-2">
        <input className="input flex-1" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Words to watch for in new cases and laws" />
        <button className="btn btn-primary">Save search alert</button>
      </form>
      <ErrorNote error={err} />
      <ul className="space-y-2">
        {rows.map((a) => (
          <li key={a.id} className="card flex items-center justify-between gap-2 text-sm">
            <span>{a.document_id ? <Link className="underline" href={`/cases/${a.document_id}`}>{a.label}</Link>
                  : a.docket_id ? <Link className="underline" href={`/dockets/${a.docket_id}`}>{a.label}</Link> : a.label}</span>
            <button className="btn btn-ghost text-sm" onClick={() => remove(a.id)}>Stop</button>
          </li>
        ))}
      </ul>
    </div>
  );
}
export default function Page() { return <RequireSignIn><Alerts /></RequireSignIn>; }
