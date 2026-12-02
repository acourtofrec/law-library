"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { PageTitle } from "@/components/ui";
import { api } from "@/lib/api";

export default function Judges() {
  const [q, setQ] = useState("");
  const [rows, setRows] = useState<any[]>([]);
  useEffect(() => { const id = setTimeout(() => api(`/research/judges?q=${encodeURIComponent(q)}`).then(setRows).catch(() => {}), 250); return () => clearTimeout(id); }, [q]);
  return (
    <div className="space-y-4">
      <PageTitle>Judges</PageTitle>
      <input className="input max-w-md" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by name" aria-label="Judge name" />
      {rows.length === 0 && <p className="text-sm">The judges directory is being built.</p>}
      <ul className="grid gap-2 sm:grid-cols-2">
        {rows.map((j) => (
          <li key={j.id}><Link href={`/judges/${j.id}`} className="card block hover:border-gold"><strong className="text-navy">{j.name}</strong>
            <span className="block text-sm">{[j.position, j.court].filter(Boolean).join(", ")}</span></Link></li>
        ))}
      </ul>
    </div>
  );
}
