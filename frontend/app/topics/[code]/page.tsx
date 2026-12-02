"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { ErrorNote, PageTitle, StatusBadge } from "@/components/ui";
import { api } from "@/lib/api";

export default function TopicPage() {
  const { code } = useParams<{ code: string }>();
  const [t, setT] = useState<any>(null);
  const [err, setErr] = useState<any>(null);
  useEffect(() => { api(`/research/topics/${code}`).then(setT).catch(setErr); }, [code]);
  if (err) return <ErrorNote error={err} />;
  if (!t) return null;
  return (
    <div className="space-y-4">
      <PageTitle>{t.name}</PageTitle>
      {t.subtopics.length > 0 && <div className="flex flex-wrap gap-2">{t.subtopics.map((s: any) => <Link key={s.code} className="btn btn-ghost text-sm" href={`/topics/${s.code}`}>{s.name}</Link>)}</div>}
      {t.documents.length === 0 && <p className="text-sm">Documents are being filed under this topic.</p>}
      <ul className="space-y-2">
        {t.documents.map((d: any) => (
          <li key={d.id} className="card">
            <Link className="underline font-medium" href={`/cases/${d.id}`}>{d.title}</Link> {d.citation} <StatusBadge status={d.status} />
            {d.point && <p className="text-sm mt-1">{d.point}</p>}
          </li>
        ))}
      </ul>
    </div>
  );
}
