"use client";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import BoardAgree from "@/components/BoardAgree";
import { ErrorNote, PageTitle } from "@/components/ui";
import { api, fmtDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";

export default function Thread() {
  const { t } = useI18n();
  const { me } = useSession();
  const { id } = useParams<{ id: string }>();
  const [th, setTh] = useState<any>(null);
  const [body, setBody] = useState("");
  const [agree, setAgree] = useState(false);
  const [err, setErr] = useState<any>(null);

  const load = useCallback(() => { api(`/board/threads/${id}`).then(setTh).catch(setErr); }, [id]);
  useEffect(load, [load]);

  const reply = async (e?: React.FormEvent) => {
    e?.preventDefault(); setErr(null);
    try { await api(`/board/threads/${id}/posts`, { method: "POST", json: { body } }); setBody(""); load(); }
    catch (x: any) { if (x?.detail?.agreement === "BRD") setAgree(true); else setErr(x); }
  };
  const like = async (pid: string) => { await api(`/board/posts/${pid}/like`, { method: "POST" }); load(); };
  const block = async (username: string) => {
    if (!confirm(`Hide everything ${username} posts? You can undo this later.`)) return;
    await api(`/board/users/${encodeURIComponent(username)}/block`, { method: "POST" }); load();
  };
  const report = async (pid: string) => {
    const reason = prompt("Which rule does this post break, and why?");
    if (reason) await api(`/board/posts/${pid}/report`, { method: "POST", json: { reason } });
  };

  if (!th) return <ErrorNote error={err} />;
  return (
    <div className="space-y-3">
      <PageTitle>{th.title}</PageTitle>
      <p className="text-xs">{t("board.notice")}</p>
      {th.posts.map((p: any) => (
        <div key={p.id} className="card">
          <p className="text-xs text-black/60">{p.author} · {fmtDate(p.created_at)}</p>
          <p className="whitespace-pre-wrap mt-1">{p.body}</p>
          {me && !p.removed && (
            <div className="flex gap-2 text-sm mt-2">
              <button className="btn btn-ghost min-h-11" onClick={() => like(p.id)}>♥ {p.likes}</button>
              <button className="btn btn-ghost min-h-11" onClick={() => report(p.id)}>{t("board.report")}</button>
              {p.author && p.author !== me.username && !p.author.includes("(AI)") && (
                <button className="btn btn-ghost min-h-11" onClick={() => block(p.author)}>Block</button>
              )}
            </div>
          )}
        </div>
      ))}
      {me && !th.locked && (
        <form onSubmit={reply} className="card space-y-2">
          <textarea className="input" rows={4} required value={body} onChange={(e) => setBody(e.target.value)} placeholder="@username to mention someone" />
          <ErrorNote error={err} />
          <button className="btn btn-primary">{t("board.reply")}</button>
        </form>
      )}
      {agree && <BoardAgree onDone={() => { setAgree(false); reply(); }} onCancel={() => setAgree(false)} />}
    </div>
  );
}
