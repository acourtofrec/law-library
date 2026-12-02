"use client";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";

// Chat Now (protocol 2026-11-06): a floating chat on every page. GRAM answers through the
// agent API; replies are polled every 4 seconds while the panel is open. The history stays
// in the Messages tab.
export default function ChatNow() {
  const { t } = useI18n();
  const { me } = useSession();
  const [open, setOpen] = useState(false);
  const [thread, setThread] = useState<string | null>(null);
  const [msgs, setMsgs] = useState<any[]>([]);
  const [body, setBody] = useState("");
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => { try { setThread(sessionStorage.getItem("chatNowThread")); } catch {} }, []);
  useEffect(() => {
    if (!open || !thread || !me) return;
    const load = () => api(`/messages/threads/${thread}`).then((r) => setMsgs(r.messages)).catch(() => {});
    load();
    const id = setInterval(load, 4000);
    return () => clearInterval(id);
  }, [open, thread, me]);
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [msgs]);

  const send = async (e: React.FormEvent) => {
    e.preventDefault();
    const text = body.trim();
    if (!text) return;
    setBody("");
    if (thread) {
      await api(`/messages/threads/${thread}`, { method: "POST", json: { body: text } });
    } else {
      const r = await api("/messages/threads", { method: "POST", json: { kind: "chat_now", subject: "Chat Now", body: text } });
      setThread(r.id);
      try { sessionStorage.setItem("chatNowThread", r.id); } catch {}
    }
    setMsgs((m) => [...m, { id: Math.random(), from: "user", body: text }]);
  };

  const waiting = msgs.length > 0 && msgs[msgs.length - 1].from === "user";

  return (
    <>
      <button onClick={() => setOpen(!open)} aria-expanded={open}
              className="fixed z-40 right-4 bottom-[calc(4.5rem+env(safe-area-inset-bottom))] lg:bottom-6 rounded-full bg-gold text-navy-dark font-semibold shadow-lg px-4 py-3">
        💬 {t("chat.open")}
      </button>
      {open && (
        <div className="fixed z-50 inset-x-2 bottom-[calc(8.5rem+env(safe-area-inset-bottom))] lg:inset-x-auto lg:right-6 lg:bottom-20 lg:w-96 max-h-[70vh] flex flex-col rounded-2xl bg-paper shadow-2xl border border-navy/20">
          <div className="flex items-center justify-between bg-navy text-white rounded-t-2xl px-4 py-2">
            <strong>{t("chat.title")}</strong>
            <button onClick={() => setOpen(false)} aria-label="Close">✕</button>
          </div>
          <p className="px-4 pt-2 text-xs text-black/60">{t("chat.note")}</p>
          {!me ? (
            <p className="p-4 text-sm"><Link className="underline" href="/signin">{t("chat.signin")}</Link></p>
          ) : (
            <>
              <div className="flex-1 overflow-y-auto p-3 space-y-2 text-sm">
                {msgs.map((m) => (
                  <div key={m.id} className={`rounded-lg px-3 py-2 max-w-[85%] whitespace-pre-wrap ${m.from === "user" ? "ml-auto bg-navy text-white" : "bg-navy/5"}`}>{m.body}</div>
                ))}
                {waiting && <p className="text-xs text-black/60">{t("chat.wait")}</p>}
                <div ref={end} />
              </div>
              <form onSubmit={send} className="flex gap-2 p-2 border-t border-navy/10">
                <input className="input flex-1" value={body} onChange={(e) => setBody(e.target.value)} maxLength={4000} aria-label="Message" />
                <button className="btn btn-primary">{t("chat.send")}</button>
              </form>
            </>
          )}
        </div>
      )}
    </>
  );
}
