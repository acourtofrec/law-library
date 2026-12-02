"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";

// Case / law page additions from the 2026-12-01 gap list: follow (citation alert), copy citation,
// notes and highlights, editions and compare, citing timeline, related cases, topics, author.
export default function CaseExtras({ c }: { c: any }) {
  const [x, setX] = useState<any>(null);
  const [notes, setNotes] = useState<any[]>([]);
  const [quote, setQuote] = useState("");
  const [note, setNote] = useState("");
  const [folder, setFolder] = useState("");
  const [msg, setMsg] = useState("");
  useEffect(() => { api(`/research/documents/${c.id}/extras`).then(setX).catch(() => {}); }, [c.id]);
  const loadNotes = useCallback(() => { api(`/research/notes?document_id=${c.id}`).then(setNotes).catch(() => {}); }, [c.id]);
  useEffect(loadNotes, [loadNotes]);

  const follow = async () => {
    try { await api("/research/alerts", { method: "POST", json: { kind: "citation", document_id: c.id } }); setMsg("You will be told when a new case cites this one."); } catch (e: any) { setMsg(e.message); }
  };
  const copyCite = () => {
    const cite = `${c.title}, ${c.citation || ""}${c.date ? ` (${String(c.date).slice(0, 4)})` : ""}`;
    navigator.clipboard?.writeText(cite); setMsg(`Copied: ${cite}`);
  };
  const grabSelection = () => setQuote(String(window.getSelection() || "").slice(0, 5000));
  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    await api("/research/notes", { method: "POST", json: { document_id: c.id, quote: quote || null, note: note || null, folder: folder || null } });
    setQuote(""); setNote(""); loadNotes();
  };
  const max = Math.max(1, ...(x?.citing_timeline || []).map((y: any) => y.count));
  const current = x?.versions.find((v: any) => v.current);

  return (
    <div className="space-y-4">
      <div className="flex gap-2 flex-wrap">
        <button className="btn btn-ghost text-sm" onClick={follow}>🔔 Alert me when this is cited</button>
        <button className="btn btn-ghost text-sm" onClick={copyCite}>Copy citation</button>
        {x?.author && <Link className="btn btn-ghost text-sm" href={`/judges/${x.author.id}`}>By {x.author.name}</Link>}
      </div>
      {msg && <p className="text-sm text-green-800">{msg}</p>}

      {x?.topics.length > 0 && (
        <section className="card"><h2 className="font-serif font-bold text-navy mb-1">Topics</h2>
          <ul className="text-sm space-y-1">{x.topics.map((t: any) => <li key={t.code}><Link className="underline" href={`/topics/${t.code}`}>{t.name}</Link>{t.point ? `: ${t.point}` : ""}</li>)}</ul></section>
      )}

      {x?.versions.length > 1 && (
        <section className="card"><h2 className="font-serif font-bold text-navy mb-1">Editions</h2>
          <ul className="text-sm space-y-1">
            {x.versions.map((v: any) => (
              <li key={v.id}>{v.current ? <strong>{v.edition} (this one)</strong> : <Link className="underline" href={`/cases/${v.id}`}>{v.edition}</Link>}
                {!v.current && current && <> · <Link className="underline" href={`/compare?a=${current.id}&b=${v.id}`}>compare with this one</Link></>}</li>
            ))}
          </ul></section>
      )}

      {x?.citing_timeline.length > 0 && (
        <section className="card"><h2 className="font-serif font-bold text-navy mb-1">Cited over time</h2>
          <div className="flex items-end gap-1 h-24" aria-label="Citing cases by year">
            {x.citing_timeline.map((y: any) => <div key={y.year} title={`${y.year}: ${y.count}`} className="bg-gold w-3" style={{ height: `${(y.count / max) * 100}%` }} />)}
          </div>
          <p className="text-xs text-black/60">{x.citing_timeline[0].year} to {x.citing_timeline[x.citing_timeline.length - 1].year}</p></section>
      )}

      {x?.related.length > 0 && (
        <section className="card"><h2 className="font-serif font-bold text-navy mb-1">Related cases</h2>
          <p className="text-xs text-black/60">Cases that rely on the same authorities as this one.</p>
          <ul className="text-sm space-y-1">{x.related.map((r: any) => <li key={r.id}><Link className="underline" href={`/cases/${r.id}`}>{r.title}</Link> {r.citation} ({r.shared} shared)</li>)}</ul></section>
      )}

      <section className="card space-y-2">
        <h2 className="font-serif font-bold text-navy">My notes</h2>
        {notes.map((n) => (
          <div key={n.id} className="text-sm border-t border-navy/10 pt-1">
            {n.quote && <blockquote className="border-l-4 border-gold pl-2 italic">{n.quote}</blockquote>}
            {n.note && <p>{n.note}</p>}
            {n.folder && <p className="text-xs text-black/60">{n.folder}</p>}
          </div>
        ))}
        <form onSubmit={save} className="grid gap-2">
          <div className="flex gap-2"><textarea className="input flex-1" rows={2} value={quote} onChange={(e) => setQuote(e.target.value)} placeholder="Highlight (select text above, then press the button)" />
            <button type="button" className="btn btn-ghost text-sm" onClick={grabSelection}>Use selection</button></div>
          <textarea className="input" rows={2} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Your note" />
          <div className="flex gap-2"><input className="input flex-1" value={folder} onChange={(e) => setFolder(e.target.value)} placeholder="Folder (optional)" />
            <button className="btn btn-primary" disabled={!quote && !note}>Save note</button></div>
        </form>
      </section>
    </div>
  );
}
