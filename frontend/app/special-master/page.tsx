"use client";
import { useCallback, useEffect, useState } from "react";
import { ErrorNote, Markdown, PageTitle, RequireSignIn } from "@/components/ui";
import { api, fmtDate } from "@/lib/api";
import { addToCalendar } from "@/lib/native";
import { useI18n } from "@/lib/i18n";

function SpecialMaster() {
  const { t } = useI18n();
  const [slots, setSlots] = useState<any[] | null>(null);
  const [sessions, setSessions] = useState<any[]>([]);
  const [records, setRecords] = useState<any[]>([]);
  const [popup, setPopup] = useState<any>(null);       // the SMP pop-up (role of the special master)
  const [pending, setPending] = useState<any>(null);   // request waiting on the pop-up
  const [err, setErr] = useState<any>(null);

  const load = useCallback(() => {
    api("/special-master/slots").then(setSlots).catch((x) => { setSlots([]); setErr(x); });
    api("/special-master/sessions").then(setSessions).catch(() => {});
    api("/special-master/records").then(setRecords).catch(() => {});
  }, []);
  useEffect(load, [load]);

  const request = async (body: any) => {
    setErr(null);
    try { await api("/special-master/sessions", { method: "POST", json: body }); load(); }
    catch (x: any) {
      if (x?.detail?.agreement === "SMP") {
        const ag = await api("/agreements/SMP").catch(() => null);
        setPopup(ag || { missing: true }); setPending(body);
      } else setErr(x);
    }
  };
  const ack = async () => {
    await api(`/account/agreements/${popup.id}/accept`, { method: "POST" });
    setPopup(null); request(pending);
  };
  const joinVideo = async (sid: string) => {
    const v = await api(`/special-master/sessions/${sid}/video`);
    window.open(`${v.url}?jwt=${v.jwt}`, "_blank");
  };

  return (
    <div className="space-y-4">
      <PageTitle>{t("sm.title")}</PageTitle>
      <ErrorNote error={err} />
      {slots && slots.length > 0 && (
        <section className="card">
          <h2 className="font-serif font-bold text-navy mb-2">{t("sm.slots")}</h2>
          {slots.map((s) => (
            <div key={s.slot_id} className="flex justify-between items-center border-b last:border-0 py-2 text-sm">
              <span>{new Date(s.starts_at).toLocaleString()} · {s.special_master}</span>
              <span className="flex gap-1">
                <button className="btn btn-ghost text-xs" onClick={() => request({ slot_id: s.slot_id, mode: "text" })}>Text</button>
                {s.video && <button className="btn btn-ghost text-xs" onClick={() => request({ slot_id: s.slot_id, mode: "video" })}>Video</button>}
              </span>
            </div>
          ))}
        </section>
      )}
      <section className="card">
        <h2 className="font-serif font-bold text-navy mb-2">{t("sm.sessions")}</h2>
        {sessions.map((s) => (
          <div key={s.id} className="text-sm border-b last:border-0 py-2">
            {s.starts_at ? new Date(s.starts_at).toLocaleString() : "Emergency"} · {s.mode} · {s.status}
            {s.decline_reason && <p className="text-amber-900">{s.decline_reason}</p>}
            {s.status === "confirmed" && s.mode === "video" && <button className="btn btn-primary text-xs ml-2" onClick={() => joinVideo(s.id)}>Join video</button>}
            {s.status === "confirmed" && s.starts_at && (
              <button className="btn btn-ghost text-xs ml-2" onClick={() => addToCalendar("Special master session", new Date(s.starts_at), new Date(new Date(s.starts_at).getTime() + 3600e3))}>Add to calendar</button>
            )}
          </div>
        ))}
        {sessions.some((s) => s.status === "completed") && (
          <button className="btn btn-ghost mt-2" onClick={() => request({ emergency: true, mode: "text" })}>{t("sm.emergency")}</button>
        )}
      </section>
      {records.length > 0 && (
        <section className="card">
          <h2 className="font-serif font-bold text-navy mb-2">{t("sm.records")}</h2>
          {records.map((r) => (
            <details key={r.record_number} className="border-b last:border-0 py-2">
              <summary className="cursor-pointer">{r.record_number} · {r.title} · {fmtDate(r.issued_at)}</summary>
              <p className="whitespace-pre-wrap text-sm mt-1">{r.body}</p>
              <p className="text-xs text-black/50 break-all">SHA-256 {r.sha256}</p>
            </details>
          ))}
        </section>
      )}
      {popup && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <div className="card max-w-2xl w-full max-h-[85vh] overflow-y-auto space-y-3">
            {popup.missing ? <p>The special master notice is awaiting approval. Requests open once it is published.</p>
              : <><h2 className="font-serif text-lg font-bold">{popup.title}</h2><Markdown text={popup.body} /></>}
            <div className="flex gap-2 justify-end">
              <button className="btn btn-ghost" onClick={() => setPopup(null)}>{t("common.cancel")}</button>
              {!popup.missing && <button className="btn btn-primary" onClick={ack}>I understand the special master's role</button>}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function Page() { return <RequireSignIn><SpecialMaster /></RequireSignIn>; }
