"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { PageTitle } from "@/components/ui";
import { api, fmtDate } from "@/lib/api";

export default function Dockets() {
  const [q, setQ] = useState("");
  const [rows, setRows] = useState<any[]>([]);
  useEffect(() => { const id = setTimeout(() => api(`/research/dockets?q=${encodeURIComponent(q)}`).then(setRows).catch(() => {}), 250); return () => clearTimeout(id); }, [q]);
  return (
    <div className="space-y-4">
      <PageTitle>Dockets</PageTitle>
      <input className="input max-w-md" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Case name or docket number" aria-label="Docket search" />
      {rows.length === 0 && <p className="text-sm">Dockets are being added.</p>}
      <ul className="space-y-2">
        {rows.map((d) => (
          <li key={d.id}><Link href={`/dockets/${d.id}`} className="card block hover:border-gold"><strong className="text-navy">{d.title}</strong>
            <span className="block text-sm">{d.court} · {d.docket_number}{d.date_filed ? ` · filed ${fmtDate(d.date_filed)}` : ""}</span></Link></li>
        ))}
      </ul>
    </div>
  );
}
