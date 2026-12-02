"use client";
import { useEffect, useState } from "react";
import { PageTitle } from "@/components/ui";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

// Reference directory (GRAM, 2026-12-01). Free for everyone. Pick a state to add its
// e-filing, courthouses, fee-waiver steps, local rules and records-request guide.
export default function Resources() {
  const { t } = useI18n();
  const [jurs, setJurs] = useState<any[]>([]);
  const [jur, setJur] = useState("");
  const [data, setData] = useState<{ categories: string[]; items: any[] } | null>(null);
  useEffect(() => { api("/library/jurisdictions").then((j) => setJurs(j.filter((x: any) => x.kind !== "federal"))).catch(() => {}); }, []);
  useEffect(() => { api(`/library/resources${jur ? `?jurisdiction=${jur}` : ""}`).then(setData).catch(() => {}); }, [jur]);

  return (
    <div className="space-y-4">
      <PageTitle>{t("res.title")}</PageTitle>
      <p className="text-sm">{t("res.sub")}</p>
      <select className="input max-w-sm" value={jur} onChange={(e) => setJur(e.target.value)} aria-label="State">
        <option value="">{t("res.pick")}</option>
        {jurs.map((j) => <option key={j.code} value={j.code}>{j.name}</option>)}
      </select>
      <div className="grid gap-3 md:grid-cols-2">
        {data?.categories.map((cat) => {
          const rows = data.items.filter((i) => i.category === cat);
          return (
            <section key={cat} id={cat} className="card space-y-2">
              <h2 className="font-serif font-bold text-navy">{t(`res.cat.${cat}` as any)}</h2>
              {rows.length === 0 && <p className="text-sm text-black/60">{t("res.empty")}</p>}
              <ul className="space-y-2">
                {rows.map((r) => (
                  <li key={r.id} className="text-sm">
                    {r.url ? <a className="underline font-medium" href={r.url} target="_blank" rel="noreferrer">{r.title}</a>
                           : <span className="font-medium">{r.title}</span>}
                    {r.jurisdiction && <span className="ml-1 text-xs text-black/60">({r.jurisdiction})</span>}
                    {r.notes && <span className="block text-black/70">{r.notes}</span>}
                    {(r.address || r.phone) && <span className="block text-black/70">{[r.address, r.phone].filter(Boolean).join(" · ")}</span>}
                  </li>
                ))}
              </ul>
            </section>
          );
        })}
      </div>
    </div>
  );
}
