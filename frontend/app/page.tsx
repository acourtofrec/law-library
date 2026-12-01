"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { CaseCard } from "@/components/ui";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

const CHURCH_URL = process.env.NEXT_PUBLIC_CHURCH_URL || "#";

export default function Home() {
  const { t } = useI18n();
  const router = useRouter();
  const [q, setQ] = useState("");
  const [home, setHome] = useState<any>(null);
  useEffect(() => { api("/library/home").then(setHome).catch(() => {}); }, []);

  return (
    <div className="space-y-6">
      <section className="card text-center py-8 space-y-4">
        <h1 className="font-serif text-3xl sm:text-4xl font-bold text-navy">{t("home.title")}</h1>
        <p className="max-w-2xl mx-auto">{t("home.sub")}</p>
        <form
          onSubmit={(e) => { e.preventDefault(); router.push(`/search?q=${encodeURIComponent(q)}`); }}
          className="flex gap-2 max-w-2xl mx-auto"
        >
          <input className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("home.search")} aria-label={t("nav.search")} />
          <button className="btn btn-primary">{t("nav.search")}</button>
        </form>
        {home && (
          <p className="text-sm text-black/70">
            <strong>{home.case_count.toLocaleString()}</strong> {t("home.count")} · <strong>{home.new_this_month.toLocaleString()}</strong> {t("home.new")}
          </p>
        )}
      </section>

      {/* Approved banner (GRAM, 2026-11-30) */}
      <section className="rounded-xl border-2 border-gold bg-navy text-white p-5 space-y-2">
        <h2 className="font-serif text-2xl font-extrabold tracking-wide">{t("banner.title")}</h2>
        <p>{t("banner.body")}</p>
        <p className="font-semibold text-gold">{t("banner.free")}</p>
        <p className="text-xs text-white/70">{t("banner.note")}</p>
        <Link href="/pricing" className="btn bg-gold text-navy-dark mt-2">{t("nav.pricing")}</Link>
      </section>

      {home?.banners?.length > 0 && (
        <section className="space-y-2">
          {home.banners.map((b: any, i: number) => (
            <div key={i} className="card border-l-4 border-l-gold">
              <strong>{b.title}</strong>{b.jurisdiction ? ` (${b.jurisdiction})` : ""}
              <p className="text-sm">{b.body}</p>
            </div>
          ))}
        </section>
      )}

      {home?.landmarks?.length > 0 && (
        <section>
          <h2 className="font-serif text-xl font-bold text-navy mb-2">{t("home.landmarks")}</h2>
          <div className="grid gap-3 sm:grid-cols-2">{home.landmarks.map((c: any) => <CaseCard key={c.id} c={c} />)}</div>
        </section>
      )}

      {/* Membership notice (GRAM, 2026-11-28) */}
      <p className="text-center font-serif italic">
        <a href={CHURCH_URL} className="underline decoration-gold">{t("home.membership")}</a>
      </p>
    </div>
  );
}
