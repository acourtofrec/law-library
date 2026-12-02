"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { PageTitle } from "@/components/ui";
import { api } from "@/lib/api";

export default function Topics() {
  const [rows, setRows] = useState<any[]>([]);
  useEffect(() => { api("/research/topics").then(setRows).catch(() => {}); }, []);
  const top = rows.filter((t) => !t.parent_id);
  return (
    <div className="space-y-4">
      <PageTitle>Topic index</PageTitle>
      <p className="text-sm">The law by subject. Each case is filed under its topics with its point of law in plain words, written by this site from the opinion itself.</p>
      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {top.map((t) => (
          <Link key={t.id} href={`/topics/${t.code}`} className="card block hover:border-gold">
            <strong className="text-navy">{t.name}</strong><span className="block text-xs text-black/60">{t.count} documents</span>
          </Link>
        ))}
      </div>
    </div>
  );
}
