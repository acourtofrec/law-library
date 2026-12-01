"use client";
import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";
import ReactMarkdown from "react-markdown";
import { useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";

export function Markdown({ text }: { text: string }) {
  return <div className="prose-legal"><ReactMarkdown>{text}</ReactMarkdown></div>;
}

export function StatusBadge({ status }: { status: string }) {
  const { t } = useI18n();
  const color: Record<string, string> = {
    good_law: "bg-green-100 text-green-900 border-green-300",
    overruled: "bg-red-100 text-red-900 border-red-300",
    partly_overruled: "bg-amber-100 text-amber-900 border-amber-300",
    unknown: "bg-gray-100 text-gray-700 border-gray-300",
  };
  return (
    <span className={`inline-block rounded-full border px-2 py-0.5 text-xs font-medium ${color[status] || color.unknown}`}>
      {t(`status.${status}` as any) || status}
    </span>
  );
}

export function CaseCard({ c }: { c: any }) {
  return (
    <Link href={`/cases/${c.id}`} className="card block hover:border-gold">
      <div className="flex items-start justify-between gap-3">
        <h3 className="font-serif text-lg font-semibold text-navy">{c.title}</h3>
        <StatusBadge status={c.status} />
      </div>
      <div className="mt-1 text-sm text-black/70">
        {[c.citation, c.jurisdiction, c.date && new Date(c.date).getFullYear()].filter(Boolean).join(" · ")}
      </div>
      {c.summary && <p className="mt-2 text-sm line-clamp-3">{c.summary}</p>}
    </Link>
  );
}

export function ErrorNote({ error }: { error: any }) {
  if (!error) return null;
  const msg = typeof error === "string" ? error : error?.message || "Something went wrong.";
  return <p className="rounded-lg bg-red-50 border border-red-200 p-3 text-sm text-red-900">{msg}</p>;
}

export function RequireSignIn({ children }: { children: ReactNode }) {
  const { me, loading } = useSession();
  const { t } = useI18n();
  if (loading) return <p>{t("common.loading")}</p>;
  if (!me) {
    return (
      <div className="card text-center space-y-3">
        <p>Please sign in to continue.</p>
        <div className="flex justify-center gap-2">
          <Link className="btn btn-primary" href="/signin">{t("nav.signin")}</Link>
          <Link className="btn btn-ghost" href="/signup">{t("nav.signup")}</Link>
        </div>
      </div>
    );
  }
  if (!me.signed_in_fully) {
    return <div className="card"><p>Finish signing in. <Link className="underline" href="/signin?step=2">Continue</Link></p></div>;
  }
  return <>{children}</>;
}

/** Tier-choice screen for any 402 answer (P1-P5). */
export function PaywallModal() {
  const { t } = useI18n();
  const [detail, setDetail] = useState<any>(null);
  useEffect(() => {
    const h = (e: Event) => setDetail((e as CustomEvent).detail);
    window.addEventListener("paywall", h);
    return () => window.removeEventListener("paywall", h);
  }, []);
  if (!detail) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/40 p-4" role="dialog" aria-modal>
      <div className="card max-w-md w-full space-y-3">
        <h2 className="font-serif text-xl font-bold text-navy">{t("pay.title")}</h2>
        <p>{detail?.message}</p>
        <div className="flex gap-2 justify-end">
          <button className="btn btn-ghost" onClick={() => setDetail(null)}>{t("pay.close")}</button>
          <Link className="btn btn-primary" href={`/pricing?from=${detail?.paywall || ""}`} onClick={() => setDetail(null)}>
            {t("pay.see")}
          </Link>
        </div>
      </div>
    </div>
  );
}

export function PageTitle({ children }: { children: ReactNode }) {
  return <h1 className="font-serif text-2xl sm:text-3xl font-bold text-navy mb-4">{children}</h1>;
}
