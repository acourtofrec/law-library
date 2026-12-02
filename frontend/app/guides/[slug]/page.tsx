"use client";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { ErrorNote, Markdown, PageTitle } from "@/components/ui";
import { api, fmtDate } from "@/lib/api";

export default function GuidePage() {
  const { slug } = useParams<{ slug: string }>();
  const [g, setG] = useState<any>(null);
  const [err, setErr] = useState<any>(null);
  const [done, setDone] = useState<Record<number, boolean>>({});
  useEffect(() => { api(`/research/guides/${slug}`).then(setG).catch(setErr); }, [slug]);
  if (err) return <ErrorNote error={err} />;
  if (!g) return null;
  return (
    <article className="space-y-4">
      <PageTitle>{g.title}</PageTitle>
      {g.summary && <p>{g.summary}</p>}
      <Markdown text={g.body} />
      <ol className="space-y-2">
        {g.steps.map((s: any, i: number) => (
          <li key={i} className="card flex gap-3">
            <input type="checkbox" className="mt-1" checked={!!done[i]} onChange={() => setDone({ ...done, [i]: !done[i] })} aria-label={`Step ${i + 1} done`} />
            <div><strong className="text-navy">{i + 1}. {s.title}</strong><Markdown text={s.body || ""} /></div>
          </li>
        ))}
      </ol>
      {g.sources.length > 0 && (
        <section className="card text-sm"><h2 className="font-semibold">Sources</h2>
          <ul>{g.sources.map((s: any, i: number) => <li key={i}><a className="underline" href={s.url} target="_blank" rel="noreferrer">{s.label}</a></li>)}</ul></section>
      )}
      <p className="text-xs text-black/60">Updated {fmtDate(g.updated_at)}.</p>
    </article>
  );
}
