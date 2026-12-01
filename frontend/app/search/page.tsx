"use client";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { CaseCard, ErrorNote, PageTitle } from "@/components/ui";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

function SearchInner() {
  const { t } = useI18n();
  const sp = useSearchParams();
  const router = useRouter();
  const [q, setQ] = useState(sp.get("q") || "");
  const [kind, setKind] = useState(sp.get("kind") || "");
  const [jur, setJur] = useState(sp.get("jurisdiction") || "");
  const [status, setStatus] = useState(sp.get("status") || "");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<any>(null);
  const [jurs, setJurs] = useState<any[]>([]);
  const [err, setErr] = useState<any>(null);

  useEffect(() => { api("/library/jurisdictions").then(setJurs).catch(() => {}); }, []);
  useEffect(() => {
    const p = new URLSearchParams();
    if (q) p.set("q", q);
    if (kind) p.set("kind", kind);
    if (jur) p.set("jurisdiction", jur);
    if (status) p.set("status", status);
    p.set("page", String(page));
    setErr(null);
    api(`/library/search?${p}`).then(setData).catch(setErr);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sp, page]);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const p = new URLSearchParams();
    if (q) p.set("q", q);
    if (kind) p.set("kind", kind);
    if (jur) p.set("jurisdiction", jur);
    if (status) p.set("status", status);
    setPage(1);
    router.push(`/search?${p}`);
  };

  return (
    <div className="space-y-4">
      <PageTitle>{t("nav.search")}</PageTitle>
      <form onSubmit={submit} className="card grid gap-3 sm:grid-cols-5">
        <input className="input sm:col-span-2" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("home.search")} />
        <select className="input" value={kind} onChange={(e) => setKind(e.target.value)} aria-label="Kind">
          <option value="">All kinds</option>
          {["opinion", "constitution", "statute", "rule", "regulation", "form", "secondary", "reference"].map((k) => (
            <option key={k} value={k}>{k}</option>
          ))}
        </select>
        <select className="input" value={jur} onChange={(e) => setJur(e.target.value)} aria-label="Jurisdiction">
          <option value="">All jurisdictions</option>
          {jurs.map((j) => <option key={j.code} value={j.code}>{j.name}</option>)}
        </select>
        <select className="input" value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status">
          <option value="">Any status</option>
          {["good_law", "overruled", "partly_overruled", "unknown"].map((s) => <option key={s} value={s}>{t(`status.${s}` as any)}</option>)}
        </select>
        <button className="btn btn-primary sm:col-span-5">{t("nav.search")}</button>
      </form>
      <ErrorNote error={err} />
      {data && (
        <>
          <p className="text-sm">{data.total.toLocaleString()} {t("search.results")}</p>
          {data.results.length === 0 && <p>{t("search.none")}</p>}
          <div className="grid gap-3">{data.results.map((c: any) => <CaseCard key={c.id} c={c} />)}</div>
          <div className="flex gap-2 justify-center">
            <button className="btn btn-ghost" disabled={page <= 1} onClick={() => setPage(page - 1)}>←</button>
            <span className="px-2 py-2">{page}</span>
            <button className="btn btn-ghost" disabled={page * 20 >= data.total} onClick={() => setPage(page + 1)}>→</button>
          </div>
        </>
      )}
    </div>
  );
}

export default function SearchPage() {
  return <Suspense><SearchInner /></Suspense>;
}
