"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { ErrorNote, PageTitle } from "@/components/ui";
import { api, fmtDate } from "@/lib/api";
import { useSession } from "@/lib/session";

export default function DocketPage() {
  const { id } = useParams<{ id: string }>();
  const { me } = useSession();
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState<any>(null);
  const [msg, setMsg] = useState("");
  useEffect(() => { api(`/research/dockets/${id}`).then(setD).catch(setErr); }, [id]);
  const follow = async () => {
    try { await api("/research/alerts", { method: "POST", json: { kind: "docket", docket_id: id } }); setMsg("You will be told when something new is filed."); } catch (x) { setErr(x); }
  };
  if (err) return <ErrorNote error={err} />;
  if (!d) return null;
  return (
    <div className="space-y-4">
      <PageTitle>{d.title}</PageTitle>
      <section className="card text-sm space-y-1">
        <p>{d.court} · {d.docket_number}{d.date_filed ? ` · filed ${fmtDate(d.date_filed)}` : ""}</p>
        {d.judge && <p>Judge: <Link className="underline" href={`/judges/${d.judge.id}`}>{d.judge.name}</Link></p>}
        <div className="flex gap-2 flex-wrap">
          {me && <button className="btn btn-primary text-sm" onClick={follow}>🔔 Follow this docket</button>}
          {d.source_url && <a className="btn btn-ghost text-sm" href={d.source_url} target="_blank" rel="noreferrer">Official docket</a>}
        </div>
        {msg && <p className="text-green-800">{msg}</p>}
      </section>
      <section className="card overflow-x-auto">
        <table className="w-full text-sm">
          <thead><tr className="text-left"><th>#</th><th>Filed</th><th>Entry</th></tr></thead>
          <tbody>
            {d.entries.map((e: any) => (
              <tr key={e.number} className="border-t border-navy/10 align-top">
                <td className="pr-2 py-1">{e.number}</td><td className="pr-2 whitespace-nowrap">{fmtDate(e.date)}</td>
                <td>{e.description} {e.document_id ? <Link className="underline" href={`/cases/${e.document_id}`}>Read</Link>
                  : e.document_url ? <a className="underline" href={e.document_url} target="_blank" rel="noreferrer">Document</a> : null}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
