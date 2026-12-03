"use client";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import BoardAgree from "@/components/BoardAgree";
import { ErrorNote, PageTitle } from "@/components/ui";
import { api, fmtDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";

export default function Category() {
  const { t } = useI18n();
  const { me } = useSession();
  const { category } = useParams<{ category: string }>();
  const router = useRouter();
  const [threads, setThreads] = useState<any[]>([]);
  const [f, setF] = useState({ title: "", body: "" });
  const [agree, setAgree] = useState(false);
  const [err, setErr] = useState<any>(null);

  const [cat, setCat] = useState<any>(null);
  useEffect(() => { api(`/board/categories/${category}/threads`).then(setThreads).catch(() => {}); }, [category]);
  useEffect(() => { api("/board/categories").then((cs: any[]) => setCat(cs.find((c) => c.id === category))).catch(() => {}); }, [category]);

  const post = async (e?: React.FormEvent) => {
    e?.preventDefault(); setErr(null);
    try {
      const r = await api("/board/threads", { method: "POST", json: { category_id: category, ...f } });
      router.push(`/board/thread/${r.id}`);
    } catch (x: any) {
      if (x?.detail?.agreement === "BRD") setAgree(true); else setErr(x);
    }
  };

  return (
    <div className="space-y-4">
      <PageTitle>{t("board.title")}</PageTitle>
      {cat?.code === "site-suggestions" && (
        <div className="card border-gold bg-gold/10">
          <p className="font-serif text-lg font-bold text-navy">This site was created to help you. Please tell us how we can, or how we have.</p>
          <p className="text-sm">Requests, ideas, problems and thanks are all welcome here. A Court of Record reads every post.</p>
        </div>
      )}
      {threads.map((th) => (
        <Link key={th.id} href={`/board/thread/${th.id}`} className="card block hover:border-gold">
          <strong className="text-navy">{th.title}</strong>
          <span className="block text-xs text-black/60">{th.author} · {fmtDate(th.last_post_at)}{th.locked ? " · locked" : ""}</span>
        </Link>
      ))}
      {me ? (
        <form onSubmit={post} className="card space-y-2">
          <h2 className="font-serif font-bold text-navy">{t("board.newthread")}</h2>
          <input className="input" placeholder="Title" required minLength={3} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} />
          <textarea className="input" rows={5} required value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} />
          <ErrorNote error={err} />
          <button className="btn btn-primary">{t("common.send")}</button>
        </form>
      ) : <p className="text-sm"><Link className="underline" href="/signin">{t("nav.signin")}</Link> to post.</p>}
      {agree && <BoardAgree onDone={() => { setAgree(false); post(); }} onCancel={() => setAgree(false)} />}
    </div>
  );
}
