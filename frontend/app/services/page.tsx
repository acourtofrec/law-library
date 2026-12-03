"use client";
import { useCallback, useEffect, useState } from "react";
import { ErrorNote, Markdown, PageTitle, RequireSignIn } from "@/components/ui";
import { api, fmtDate, money } from "@/lib/api";

// Member services (GRAM, 2026-12-02): remote notarization by our staff notary, and same-day
// printing and Priority Mail to the court and every party.
function useMyDocs() {
  const [docs, setDocs] = useState<any[]>([]);
  useEffect(() => {
    (async () => {
      const ms = await api("/matters").catch(() => []);
      const all: any[] = [];
      for (const m of ms) {
        const d = await api(`/matters/${m.id}`).catch(() => null);
        d?.documents.forEach((x: any) => all.push({ ...x, matter: m.title }));
      }
      setDocs(all);
    })();
  }, []);
  return docs;
}

function DocPicker({ docs, value, onChange }: { docs: any[]; value: string[]; onChange: (v: string[]) => void }) {
  if (docs.length === 0) return <p className="text-sm text-black/60">Upload the document to one of your cases first.</p>;
  return (
    <div className="space-y-1 max-h-48 overflow-y-auto">
      {docs.map((d) => (
        <label key={d.id} className="flex gap-2 text-sm">
          <input type="checkbox" checked={value.includes(d.id)} onChange={() => onChange(value.includes(d.id) ? value.filter((x) => x !== d.id) : [...value, d.id])} />
          {d.filename} <span className="text-black/60">({d.matter})</span>
        </label>
      ))}
    </div>
  );
}

function Notary({ docs, done }: { docs: any[]; done: () => void }) {
  const [rules, setRules] = useState<any>(null);
  const [state, setState] = useState("");
  const [popup, setPopup] = useState<any>(null);
  const [sel, setSel] = useState<string[]>([]);
  const [acts, setActs] = useState(1);
  const [times, setTimes] = useState("");
  const [ok1, setOk1] = useState(false);
  const [ok2, setOk2] = useState(false);
  const [err, setErr] = useState<any>(null);
  useEffect(() => { api("/services/notary/rules").then(setRules).catch(() => {}); }, []);
  const pick = async (code: string) => {
    setState(code); setOk1(false); setOk2(false);
    setPopup(code ? await api(`/services/notary/rules/${code}`).catch(() => null) : null);
  };
  const submit = async () => {
    setErr(null);
    try {
      const r = await api("/services/notary", { method: "POST", json: { document_ids: sel, signer_state: state, acts, preferred_times: times, rules_confirmed: ok1, not_excluded_confirmed: ok2 } });
      if (r.redirect_url) window.location.href = r.redirect_url;
      else if (r.test_mode) { await api(`/billing/test-confirm/${r.reference}`, { method: "POST" }); done(); }
    } catch (x) { setErr(x); }
  };
  if (!rules) return null;
  return (
    <section className="card space-y-3">
      <h2 className="font-serif font-bold text-navy">Remote notarization</h2>
      <p className="text-sm">By live video with A Court of Record's notary. {money(rules.fee_cents_per_act)} per notarial act (each signature notarized).</p>
      <label className="block text-sm">Where will you be during the call?
        <select className="input mt-1" value={state} onChange={(e) => pick(e.target.value)}>
          <option value="">Choose</option>
          {rules.states.filter((s: any) => s.available).map((s: any) => <option key={s.code} value={s.code}>{s.code}</option>)}
        </select>
      </label>
      <p className="text-xs text-black/60">More states are being added as each state's rules are checked.</p>
      {popup && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-end sm:items-center justify-center p-2" role="dialog" aria-modal="true">
          <div className="bg-paper rounded-2xl max-w-2xl w-full max-h-[85vh] overflow-y-auto p-4 space-y-3">
            <Markdown text={popup.popup} />
            <ul className="text-xs">{popup.sources.map((s: any) => <li key={s.url}><a className="underline" href={s.url} target="_blank" rel="noreferrer">{s.label}</a></li>)}</ul>
            <label className="flex gap-2 text-sm"><input type="checkbox" checked={ok1} onChange={(e) => setOk1(e.target.checked)} /> I have read these rules and will follow them.</label>
            <label className="flex gap-2 text-sm"><input type="checkbox" checked={ok2} onChange={(e) => setOk2(e.target.checked)} /> My document is not one of the kinds that may not be notarized remotely.</label>
            <button className="btn btn-primary" disabled={!ok1 || !ok2} onClick={() => setPopup(null)}>Continue</button>
          </div>
        </div>
      )}
      {state && ok1 && ok2 && (
        <div className="space-y-2">
          <DocPicker docs={docs} value={sel} onChange={setSel} />
          <label className="block text-sm">Signatures to notarize <input type="number" min={1} max={50} className="input w-24 ml-2" value={acts} onChange={(e) => setActs(Number(e.target.value))} /></label>
          <input className="input" placeholder="Times that work for you (optional)" value={times} onChange={(e) => setTimes(e.target.value)} />
          <button className="btn btn-primary" disabled={sel.length === 0} onClick={submit}>Request and pay {money(acts * rules.fee_cents_per_act)}</button>
        </div>
      )}
      <ErrorNote error={err} />
    </section>
  );
}

function PrintMail({ docs, done }: { docs: any[]; done: () => void }) {
  const [sel, setSel] = useState<string[]>([]);
  const [rec, setRec] = useState<any[]>([{ name: "", address: "", role: "court", copies: 1 }]);
  const [q, setQ] = useState<any>(null);
  const [err, setErr] = useState<any>(null);
  const body = () => ({ document_ids: sel, recipients: rec });
  const quote = async () => { setErr(null); try { setQ(await api("/services/print/quote", { method: "POST", json: body() })); } catch (x) { setErr(x); } };
  const order = async () => {
    setErr(null);
    try {
      const r = await api("/services/print", { method: "POST", json: body() });
      if (r.redirect_url) window.location.href = r.redirect_url;
      else if (r.test_mode) { await api(`/billing/test-confirm/${r.reference}`, { method: "POST" }); setQ(null); done(); }
    } catch (x) { setErr(x); }
  };
  const set = (i: number, k: string, v: any) => { setQ(null); setRec(rec.map((r, j) => (j === i ? { ...r, [k]: v } : r))); };
  return (
    <section className="card space-y-3">
      <h2 className="font-serif font-bold text-navy">Print and mail</h2>
      <p className="text-sm">We print your papers and send them by Priority Mail to the court and every party, the same day when you order before 2 p.m. Eastern on a weekday. $1 per printed page (every copy counts), plus postage, plus $10 handling.</p>
      <DocPicker docs={docs} value={sel} onChange={(v) => { setQ(null); setSel(v); }} />
      {rec.map((r, i) => (
        <div key={i} className="grid gap-2 sm:grid-cols-6 border-t border-navy/10 pt-2">
          <input className="input sm:col-span-2" placeholder="Name (court clerk or party)" value={r.name} onChange={(e) => set(i, "name", e.target.value)} />
          <input className="input sm:col-span-2" placeholder="Full mailing address" value={r.address} onChange={(e) => set(i, "address", e.target.value)} />
          <select className="input" value={r.role} onChange={(e) => set(i, "role", e.target.value)} aria-label="Who"><option value="court">Court</option><option value="party">Party</option><option value="other">Other</option></select>
          <select className="input" value={r.copies} onChange={(e) => set(i, "copies", Number(e.target.value))} aria-label="Copies">{[1, 2, 3].map((n) => <option key={n} value={n}>{n} {n === 1 ? "copy" : "copies"}</option>)}</select>
        </div>
      ))}
      <div className="flex gap-2 flex-wrap">
        <button className="btn btn-ghost text-sm" onClick={() => setRec([...rec, { name: "", address: "", role: "party", copies: 1 }])}>Add a recipient</button>
        <button className="btn btn-ghost text-sm" onClick={quote} disabled={sel.length === 0}>Get the price</button>
      </div>
      {q && (
        <div className="text-sm space-y-1">
          <p>{q.pages_per_set} pages × {q.copies} copies = {q.printed_pages} printed pages: {money(q.print_cents)}</p>
          <p>Postage, {q.envelopes} Priority Mail envelope(s), estimated: {money(q.postage_estimate_cents)}</p>
          <p>Handling: {money(q.handling_cents)}</p>
          <p className="font-semibold">Total: {money(q.total_cents)} · mails {fmtDate(q.mail_on)}</p>
          {q.large && <p className="text-xs">Large sets may need a box; we will tell you if postage differs.</p>}
          <button className="btn btn-primary" onClick={order}>Order and pay</button>
        </div>
      )}
      <p className="text-xs text-black/60">You are responsible for what you file and for your own certificate of service. Delivery is by mail only; this does not serve a summons.</p>
      <ErrorNote error={err} />
    </section>
  );
}

function Services() {
  const docs = useMyDocs();
  const [mine, setMine] = useState<any>(null);
  const load = useCallback(() => { api("/services/mine").then(setMine).catch(() => {}); }, []);
  useEffect(load, [load]);
  return (
    <div className="space-y-4">
      <PageTitle>Services</PageTitle>
      <Notary docs={docs} done={load} />
      <PrintMail docs={docs} done={load} />
      {mine && (mine.notary.length > 0 || mine.print.length > 0) && (
        <section className="card text-sm space-y-1">
          <h2 className="font-serif font-bold text-navy">Your requests</h2>
          {mine.notary.map((r: any) => <p key={r.id}>Notarization ({r.state}, {r.acts} act{r.acts > 1 ? "s" : ""}): {r.status.replace("_", " ")}{r.scheduled_at ? `, ${new Date(r.scheduled_at).toLocaleString()}` : ""}</p>)}
          {mine.print.map((o: any) => <p key={o.id}>Print and mail to {o.recipients.join(", ")}: {o.status}, mails {fmtDate(o.mail_on)}{o.tracking?.length ? ` · tracking ${o.tracking.map((t: any) => t.number).join(", ")}` : ""}</p>)}
        </section>
      )}
    </div>
  );
}
export default function Page() { return <RequireSignIn><Services /></RequireSignIn>; }
