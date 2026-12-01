"use client";
import { useCallback, useEffect, useState } from "react";
import { ErrorNote, PageTitle, RequireSignIn } from "@/components/ui";
import { api, fmtDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

function Messages() {
  const { t } = useI18n();
  const [threads, setThreads] = useState<any[]>([]);
  const [open, setOpen] = useState<any>(null);
  const [body, setBody] = useState("");
  const [subject, setSubject] = useState("");
  const [err, setErr] = useState<any>(null);

  const load = useCallback(() => { api("/messages/threads").then(setThreads).catch(() => {}); }, []);
  useEffect(load, [load]);
  const show = async (id: string) => setOpen(await api(`/messages/threads/${id}`));

  const send = async (e: React.FormEvent) => {
    e.preventDefault(); setErr(null);
    try {
      if (open) { await api(`/messages/threads/${open.id}`, { method: "POST", json: { body } }); await show(open.id); }
      else { const r = await api("/messages/threads", { method: "POST", json: { kind: "gram", subject, body } }); await show(r.id); load(); }
      setBody("");
    } catch (x) { setErr(x); }
  };

  return (
    <div className="grid gap-4 sm:grid-cols-3">
      <div className="space-y-2">
        <PageTitle>{t("msg.title")}</PageTitle>
        <button className="btn btn-primary w-full" onClick={() => setOpen(null)}>{t("msg.new")}</button>
        {threads.map((th) => (
          <button key={th.id} onClick={() => show(th.id)} className="card w-full text-left text-sm">
            <strong>{th.subject || th.kind}</strong><span className="block text-xs">{fmtDate(th.last_message_at)}</span>
          </button>
        ))}
      </div>
      <div className="sm:col-span-2 card space-y-2">
        {open?.messages.map((m: any) => (
          <div key={m.id} className={`rounded-lg p-2 text-sm ${m.from === "user" ? "bg-navy/5 ml-8" : "bg-gold/10 mr-8"}`}>
            <p className="text-xs text-black/60">{m.from} · {new Date(m.created_at).toLocaleString()}</p>
            <p className="whitespace-pre-wrap">{m.body}</p>
          </div>
        ))}
        <form onSubmit={send} className="space-y-2">
          {!open && <input className="input" placeholder="Subject" value={subject} onChange={(e) => setSubject(e.target.value)} />}
          <textarea className="input" rows={4} required value={body} onChange={(e) => setBody(e.target.value)} />
          <ErrorNote error={err} />
          <button className="btn btn-primary">{t("common.send")}</button>
        </form>
      </div>
    </div>
  );
}

export default function Page() { return <RequireSignIn><Messages /></RequireSignIn>; }
