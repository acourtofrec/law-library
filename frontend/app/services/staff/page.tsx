"use client";
import { useCallback, useEffect, useState } from "react";
import { ErrorNote, PageTitle, RequireSignIn } from "@/components/ui";
import { api, fmtDate, money } from "@/lib/api";

// Staff queue: the notary's requests and today's print-and-mail orders.
function Staff() {
  const [q, setQ] = useState<any>(null);
  const [err, setErr] = useState<any>(null);
  const [when, setWhen] = useState<Record<string, string>>({});
  const [track, setTrack] = useState<Record<string, string>>({});
  const [postage, setPostage] = useState<Record<string, string>>({});
  const load = useCallback(() => { api("/services/staff/queue").then(setQ).catch(setErr); }, []);
  useEffect(load, [load]);
  const act = async (path: string, json: any) => { setErr(null); try { await api(path, { method: "POST", json }); load(); } catch (x) { setErr(x); } };
  if (!q) return <ErrorNote error={err} />;
  return (
    <div className="space-y-4">
      <PageTitle>Services queue</PageTitle>
      <ErrorNote error={err} />
      <section className="card space-y-3">
        <h2 className="font-serif font-bold text-navy">Notarizations</h2>
        {q.notary.length === 0 && <p className="text-sm">None waiting.</p>}
        {q.notary.map((r: any) => (
          <div key={r.id} className="border-t border-navy/10 pt-2 text-sm space-y-1">
            <p><strong>{r.state}</strong> · {r.acts} act(s) · {r.status.replace("_", " ")} {r.preferred_times && `· prefers: ${r.preferred_times}`}</p>
            <p>{r.documents.map((d: string) => <a key={d} className="underline mr-2" href={`/api/v1/services/staff/notary/${r.id}/documents/${d}`} target="_blank" rel="noreferrer">document</a>)}</p>
            {r.status === "requested" && <div className="flex gap-2"><input type="datetime-local" className="input" value={when[r.id] || ""} onChange={(e) => setWhen({ ...when, [r.id]: e.target.value })} />
              <button className="btn btn-primary text-sm" onClick={() => act(`/services/staff/notary/${r.id}`, { action: "schedule", scheduled_at: new Date(when[r.id]).toISOString() })}>Schedule</button></div>}
            {r.status === "scheduled" && <div className="flex gap-2 flex-wrap">
              <button className="btn btn-ghost text-sm" onClick={async () => { const v = await api(`/services/notary/${r.id}/video`); window.open(`${v.url}?jwt=${v.jwt}`, "_blank"); }}>Join call</button>
              <button className="btn btn-primary text-sm" onClick={() => act(`/services/staff/notary/${r.id}`, { action: "call_done" })}>Call done: wait for original</button></div>}
            {r.status === "awaiting_original" && <div className="flex gap-2 flex-wrap">
              <button className="btn btn-ghost text-sm" onClick={() => act(`/services/staff/notary/${r.id}`, { action: "original_received" })}>Original received</button>
              <button className="btn btn-primary text-sm" onClick={() => act(`/services/staff/notary/${r.id}`, { action: "complete" })}>Certificate done, mailed back</button></div>}
            <button className="btn btn-ghost text-xs" onClick={() => act(`/services/staff/notary/${r.id}`, { action: "refuse", note: prompt("Reason for refusing") || undefined })}>Refuse</button>
          </div>
        ))}
      </section>
      <section className="card space-y-3">
        <h2 className="font-serif font-bold text-navy">Print and mail</h2>
        {q.print.length === 0 && <p className="text-sm">None waiting.</p>}
        {q.print.map((o: any) => (
          <div key={o.id} className="border-t border-navy/10 pt-2 text-sm space-y-1">
            <p><strong>Mail {fmtDate(o.mail_on)}</strong> · {o.pages} pages per set · {o.printed_pages} pages to print · {o.status}</p>
            <p>{o.documents.map((d: string) => <a key={d} className="underline mr-2" href={`/api/v1/services/staff/print/${o.id}/documents/${d}`} target="_blank" rel="noreferrer">print file</a>)}</p>
            <ul className="text-xs">{o.recipients.map((r: any, i: number) => <li key={i}>{r.copies} × {r.name}, {r.address} ({r.role})</li>)}</ul>
            {o.status === "paid" && <button className="btn btn-ghost text-sm" onClick={() => act(`/services/staff/print/${o.id}`, { action: "printing" })}>Printing</button>}
            <div className="flex gap-2 flex-wrap">
              <input className="input" placeholder="Tracking numbers, one per recipient, comma-separated" value={track[o.id] || ""} onChange={(e) => setTrack({ ...track, [o.id]: e.target.value })} />
              <input className="input w-36" placeholder={`Postage (est. ${money(o.postage_estimate_cents)})`} value={postage[o.id] || ""} onChange={(e) => setPostage({ ...postage, [o.id]: e.target.value })} />
              <button className="btn btn-primary text-sm" onClick={() => act(`/services/staff/print/${o.id}`, {
                action: "mailed", postage_actual_cents: Math.round(Number(postage[o.id] || 0) * 100),
                tracking: (track[o.id] || "").split(",").map((n, i) => ({ recipient: o.recipients[i]?.name, number: n.trim() })).filter((t) => t.number) })}>Mailed</button>
            </div>
          </div>
        ))}
      </section>
    </div>
  );
}
export default function Page() { return <RequireSignIn><Staff /></RequireSignIn>; }
