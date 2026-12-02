"use client";
import Link from "next/link";
import { useState } from "react";
import { ErrorNote, PageTitle, RequireSignIn, StatusBadge } from "@/components/ui";
import { api } from "@/lib/api";

// Citation checker (our own version of Quick Check / Brief Analyzer / Authority Check).
function Checker() {
  const [text, setText] = useState("");
  const [r, setR] = useState<any>(null);
  const [err, setErr] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const run = async () => {
    setErr(null); setBusy(true);
    try { setR(await api("/research/cite-check", { method: "POST", json: { text } })); } catch (x) { setErr(x); }
    setBusy(false);
  };
  const toaText = () => {
    if (!r) return "";
    const line = (e: any) => `${e.name || e.library_title || ""}${e.name || e.library_title ? ", " : ""}${e.citation}`;
    return ["TABLE OF AUTHORITIES", "", "Cases", ...r.table_of_authorities.cases.map(line), "", "Statutes",
            ...r.table_of_authorities.statutes.map((e: any) => e.citation)].join("\n");
  };
  return (
    <div className="space-y-4">
      <PageTitle>Citation checker</PageTitle>
      <p className="text-sm">Paste your brief, motion or memo. Every citation is matched to the library and its status shown; every quotation is checked word for word against the opinion; a table of authorities is built for you. Your text is not saved.</p>
      <textarea className="input min-h-60 font-mono text-sm" value={text} onChange={(e) => setText(e.target.value)} aria-label="Text to check" />
      <button className="btn btn-primary" onClick={run} disabled={busy || !text.trim()}>{busy ? "Checking…" : "Check citations"}</button>
      <ErrorNote error={err} />
      {r && (
        <>
          <p className="card text-sm">
            {r.summary.total} citations · {r.summary.in_library} in the library · <strong className={r.summary.flagged ? "text-red-700" : ""}>{r.summary.flagged} flagged</strong> · {r.summary.quotes_unverified} quotations not found
          </p>
          <section className="card overflow-x-auto">
            <h2 className="font-serif font-bold text-navy mb-2">Citations</h2>
            <table className="w-full text-sm">
              <thead><tr className="text-left"><th>Citation</th><th>Name</th><th>Status</th><th>Times</th></tr></thead>
              <tbody>
                {r.citations.map((c: any) => (
                  <tr key={c.citation} className="border-t border-navy/10 align-top">
                    <td className="py-1 pr-2">{c.document_id ? <Link className="underline" href={`/cases/${c.document_id}`}>{c.citation}</Link> : c.citation}{c.pins.length ? `, at ${c.pins.join(", ")}` : ""}</td>
                    <td className="pr-2">{c.name || c.library_title || "—"}</td>
                    <td>{c.status === "not_in_library" ? <span className="text-xs">Not in the library yet: check it yourself</span> : <StatusBadge status={c.status} />}
                      {c.status_source && <span className="block text-xs">Source: {c.status_source}</span>}</td>
                    <td>{c.count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
          {r.quotations.length > 0 && (
            <section className="card">
              <h2 className="font-serif font-bold text-navy mb-2">Quotations</h2>
              <ul className="text-sm space-y-2">
                {r.quotations.map((q: any, i: number) => (
                  <li key={i}>{q.verified ? "✓ Found word for word" : "✗ Not found in any cited document in the library"}: <em>“{q.quote}”</em></li>
                ))}
              </ul>
            </section>
          )}
          <section className="card">
            <div className="flex items-center justify-between"><h2 className="font-serif font-bold text-navy">Table of authorities</h2>
              <button className="btn btn-ghost text-sm" onClick={() => navigator.clipboard?.writeText(toaText())}>Copy</button></div>
            <pre className="whitespace-pre-wrap text-sm mt-2">{toaText()}</pre>
          </section>
          <p className="text-xs text-black/60">A tool, not a guarantee. Read every authority you cite.</p>
        </>
      )}
    </div>
  );
}
export default function Tools() { return <RequireSignIn><Checker /></RequireSignIn>; }
