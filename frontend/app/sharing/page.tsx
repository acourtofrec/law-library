"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { ErrorNote, PageTitle, RequireSignIn } from "@/components/ui";
import { api, fmtDate } from "@/lib/api";

// Member-to-member sharing (GRAM, 2026-12-02): your files are yours alone unless you allow
// someone in, once (one 2-hour viewing session) or always (until you take it back). View only.
function Sharing() {
  const [o, setO] = useState<any>(null);
  const [matters, setMatters] = useState<any[]>([]);
  const [err, setErr] = useState<any>(null);
  const [msg, setMsg] = useState("");
  const [ask, setAsk] = useState({ owner_username: "", note: "" });
  const [give, setGive] = useState({ viewer_username: "", matter_id: "", mode: "permanent" });
  const load = useCallback(() => { api("/sharing").then(setO).catch(setErr); }, []);
  useEffect(load, [load]);
  useEffect(() => { api("/matters").then(setMatters).catch(() => {}); }, []);

  const run = async (fn: () => Promise<any>, done: string) => {
    setErr(null); setMsg("");
    try { await fn(); setMsg(done); load(); } catch (x) { setErr(x); }
  };
  const decide = (id: string, decision: string) =>
    run(() => api(`/sharing/${id}/decide`, { method: "POST", json: { decision } }), "Answer sent.");
  const revoke = (id: string) => run(() => api(`/sharing/${id}/revoke`, { method: "POST" }), "Access taken back.");

  if (!o) return <ErrorNote error={err} />;
  return (
    <div className="space-y-5">
      <PageTitle>Sharing</PageTitle>
      <p className="text-sm">Your files are yours alone. Another member can see them only if you allow it: once (one viewing session of 2 hours) or always (until you take it back). They can look and download, never change or delete. You see every look.</p>
      <ErrorNote error={err} />
      {msg && <p className="text-sm text-green-800">{msg}</p>}

      <section className="card space-y-2">
        <h2 className="font-serif font-bold text-navy">Requests to see your files</h2>
        {o.requests_to_me.length === 0 && <p className="text-sm text-black/60">None waiting.</p>}
        {o.requests_to_me.map((r: any) => (
          <div key={r.id} className="border-t border-navy/10 pt-2 text-sm space-y-1">
            <p><strong>{r.viewer}</strong> asks to see {r.what}. {r.note && <em>“{r.note}”</em>}</p>
            <div className="flex gap-2 flex-wrap">
              <button className="btn btn-primary text-sm" onClick={() => decide(r.id, "allow_once")}>Allow once</button>
              <button className="btn btn-primary text-sm" onClick={() => decide(r.id, "allow_always")}>Allow always</button>
              <button className="btn btn-ghost text-sm" onClick={() => decide(r.id, "deny")}>Deny</button>
            </div>
          </div>
        ))}
      </section>

      <section className="card space-y-2">
        <h2 className="font-serif font-bold text-navy">Who can see your files</h2>
        {o.my_shares.length === 0 && <p className="text-sm text-black/60">No one.</p>}
        {o.my_shares.map((s: any) => (
          <details key={s.id} className="border-t border-navy/10 pt-2 text-sm">
            <summary className="cursor-pointer">
              <strong>{s.viewer}</strong>: {s.what} · {s.status === "granted" ? (s.mode === "one_time" ? "once" : "always") : s.status}
              {s.active && <button className="btn btn-ghost text-xs ml-2" onClick={(e) => { e.preventDefault(); revoke(s.id); }}>Take back</button>}
            </summary>
            <ul className="mt-1 text-xs">
              {(s.log || []).map((l: any, i: number) => <li key={i}>{fmtDate(l.at)} {new Date(l.at).toLocaleTimeString()}: {l.action === "download" ? `downloaded ${l.target}` : "looked at the folder"}</li>)}
              {(s.log || []).length === 0 && <li>Not opened yet.</li>}
            </ul>
          </details>
        ))}
        <form className="grid gap-2 sm:grid-cols-4 pt-2 border-t border-navy/10" onSubmit={(e) => { e.preventDefault();
          run(() => api("/sharing/grants", { method: "POST", json: { ...give, matter_id: give.matter_id || null } }), "Shared."); }}>
          <input className="input" placeholder="Member's username" value={give.viewer_username} onChange={(e) => setGive({ ...give, viewer_username: e.target.value })} />
          <select className="input" value={give.matter_id} onChange={(e) => setGive({ ...give, matter_id: e.target.value })} aria-label="What to share">
            <option value="">All my files</option>
            {matters.map((m) => <option key={m.id} value={m.id}>{m.title}</option>)}
          </select>
          <select className="input" value={give.mode} onChange={(e) => setGive({ ...give, mode: e.target.value })} aria-label="How long">
            <option value="permanent">Always</option><option value="one_time">Once</option>
          </select>
          <button className="btn btn-primary">Share</button>
        </form>
      </section>

      <section className="card space-y-2">
        <h2 className="font-serif font-bold text-navy">Shared with you</h2>
        {o.shared_with_me.length === 0 && <p className="text-sm text-black/60">Nothing yet.</p>}
        {o.shared_with_me.map((s: any) => (
          <p key={s.id} className="text-sm">
            {s.active ? <Link className="underline" href={`/shared/${s.id}`}>{s.owner}: {s.what}</Link> : <span>{s.owner}: {s.what} (ended)</span>}
            {" "}· {s.mode === "one_time" ? "once" : "always"}
          </p>
        ))}
        <form className="grid gap-2 sm:grid-cols-3 pt-2 border-t border-navy/10" onSubmit={(e) => { e.preventDefault();
          run(() => api("/sharing/requests", { method: "POST", json: ask }), "Request sent. They will be asked to allow or deny."); }}>
          <input className="input" placeholder="Member's username" value={ask.owner_username} onChange={(e) => setAsk({ ...ask, owner_username: e.target.value })} />
          <input className="input" placeholder="Why (optional)" value={ask.note} onChange={(e) => setAsk({ ...ask, note: e.target.value })} />
          <button className="btn btn-ghost">Ask to see their files</button>
        </form>
        {o.my_requests.map((r: any) => <p key={r.id} className="text-xs text-black/60">Asked {r.owner} ({fmtDate(r.requested_at)}): {r.status}</p>)}
      </section>
    </div>
  );
}
export default function Page() { return <RequireSignIn><Sharing /></RequireSignIn>; }
