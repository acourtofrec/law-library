"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { PageTitle, RequireSignIn } from "@/components/ui";
import { api, fmtDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

function List() {
  const { t } = useI18n();
  const [rows, setRows] = useState<any[] | null>(null);
  useEffect(() => { api("/matters").then(setRows).catch(() => setRows([])); }, []);
  return (
    <div className="space-y-3">
      <PageTitle>{t("nav.matters")}</PageTitle>
      <Link href="/matters/new" className="btn btn-primary">{t("matters.new")}</Link>
      {rows?.length === 0 && <p>{t("matters.none")}</p>}
      {rows?.map((m) => (
        <Link key={m.id} href={`/matters/${m.id}`} className="card block hover:border-gold">
          <strong className="font-serif text-navy">{m.title}</strong>
          <p className="text-sm">{m.status.replace("_", " ")}{m.stage ? ` · ${m.stage}` : ""}</p>
          {m.delete_after && <p className="text-xs text-black/60">{t("matters.deleteafter")} {fmtDate(m.delete_after)}</p>}
        </Link>
      ))}
    </div>
  );
}

export default function Matters() { return <RequireSignIn><List /></RequireSignIn>; }
