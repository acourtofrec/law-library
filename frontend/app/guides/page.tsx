"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { PageTitle } from "@/components/ui";
import { api } from "@/lib/api";

export default function Guides() {
  const [rows, setRows] = useState<any[]>([]);
  useEffect(() => { api("/research/guides").then(setRows).catch(() => {}); }, []);
  return (
    <div className="space-y-4">
      <PageTitle>Step-by-step guides</PageTitle>
      <p className="text-sm">Plain-language walk-throughs taken from each court's own rules and instructions, with the sources linked. Information, not advice about your case.</p>
      {rows.length === 0 && <p className="text-sm">The first guides are being written and reviewed.</p>}
      <ul className="grid gap-2 sm:grid-cols-2">
        {rows.map((g) => (
          <li key={g.slug}><Link href={`/guides/${g.slug}`} className="card block hover:border-gold"><strong className="text-navy">{g.title}</strong>
            <span className="block text-sm">{g.jurisdiction || "Federal / all states"} · {g.steps} steps</span>{g.summary && <span className="block text-sm mt-1">{g.summary}</span>}</Link></li>
        ))}
      </ul>
    </div>
  );
}
