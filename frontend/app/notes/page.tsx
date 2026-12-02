"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { PageTitle, RequireSignIn } from "@/components/ui";
import { api, fmtDate } from "@/lib/api";

function Notes() {
  const [rows, setRows] = useState<any[]>([]);
  const [folder, setFolder] = useState("");
  const load = useCallback(() => { api(`/research/notes${folder ? `?folder=${encodeURIComponent(folder)}` : ""}`).then(setRows).catch(() => {}); }, [folder]);
  useEffect(load, [load]);
  const folders = Array.from(new Set(rows.map((r) => r.folder).filter(Boolean)));
  return (
    <div className="space-y-4">
      <PageTitle>My notes</PageTitle>
      <div className="flex gap-2 flex-wrap">
        <button className={`btn text-sm ${!folder ? "btn-primary" : "btn-ghost"}`} onClick={() => setFolder("")}>All</button>
        {folders.map((f) => <button key={f} className={`btn text-sm ${folder === f ? "btn-primary" : "btn-ghost"}`} onClick={() => setFolder(f)}>{f}</button>)}
      </div>
      {rows.length === 0 && <p className="text-sm">Add highlights and notes from any case or law page.</p>}
      <ul className="space-y-2">
        {rows.map((n) => (
          <li key={n.id} className="card text-sm space-y-1">
            <Link className="underline font-medium" href={`/cases/${n.document_id}`}>{n.title}</Link>
            {n.quote && <blockquote className="border-l-4 border-gold pl-2 italic">{n.quote}</blockquote>}
            {n.note && <p>{n.note}</p>}
            <p className="text-xs text-black/60">{n.folder ? `${n.folder} · ` : ""}{fmtDate(n.created_at)}</p>
          </li>
        ))}
      </ul>
    </div>
  );
}
export default function Page() { return <RequireSignIn><Notes /></RequireSignIn>; }
