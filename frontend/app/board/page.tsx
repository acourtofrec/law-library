"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Markdown, PageTitle } from "@/components/ui";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

const CAT_NAMES: Record<string, string> = {
  "board.cat.general": "General discussion", "board.cat.procedure": "Court procedure",
  "board.cat.rights": "Constitutional rights", "board.cat.family": "Family matters", "board.cat.criminal": "Criminal matters",
  "board.cat.property": "Property and housing", "board.cat.federal": "Federal courts", "board.cat.state": "State courts",
  "board.cat.appeals": "Appeals", "board.cat.help": "Using this site",
  "board.cat.suggestions": "Suggestions for this site",
};

export default function Board() {
  const { t } = useI18n();
  const [cats, setCats] = useState<any[]>([]);
  const [rules, setRules] = useState<any>(null);
  useEffect(() => {
    api("/board/categories").then(setCats).catch(() => {});
    api("/agreements/BRD").then(setRules).catch(() => {});
  }, []);
  return (
    <div className="space-y-4">
      <PageTitle>{t("board.title")}</PageTitle>
      <p className="text-sm">{t("board.notice")}</p>
      <div className="grid gap-2 sm:grid-cols-2">
        {cats.map((c) => (
          <Link key={c.id} href={`/board/${c.id}`} className="card hover:border-gold">
            <strong className="text-navy">{CAT_NAMES[c.name_key] || c.code}</strong>
            <span className="block text-xs text-black/60">{c.kind}</span>
          </Link>
        ))}
      </div>
      {rules && (
        <details className="card">
          <summary className="cursor-pointer font-serif font-bold text-navy">{t("board.rules")}</summary>
          <Markdown text={rules.body} />
        </details>
      )}
    </div>
  );
}
