"use client";
import { useEffect, useState } from "react";
import { CaseCard, PageTitle } from "@/components/ui";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

// Educational area (GRAM, 2026-11-28): landmark cases, plus videos, podcasts and courses,
// each with an approach label so visitors can see the leaning of what they are watching.
// GRAM, 2026-12-01: the six podcasts are permanent links to each show's main page, pinned at
// the top, grouped left / middle ground / right. Courses are shown in pairs by subject.
const SIDES = ["Left", "Middle ground", "Right"];

function Item({ e }: { e: any }) {
  return (
    <a href={e.url} target="_blank" rel="noreferrer" className="card block hover:border-gold">
      <p className="text-xs uppercase text-black/60">{e.kind}{e.approach ? ` · ${e.approach}` : ""}</p>
      <strong className="text-navy">{e.title}</strong>
      {e.provider && <span className="block text-sm">{e.provider}</span>}
    </a>
  );
}

export default function Education() {
  const { t } = useI18n();
  const [items, setItems] = useState<any[]>([]);
  const [landmarks, setLandmarks] = useState<any[]>([]);
  useEffect(() => { api("/library/education").then(setItems).catch(() => {}); }, []);
  useEffect(() => { api("/library/search?landmark=true&page_size=50").then((r) => setLandmarks(r.results)).catch(() => {}); }, []);

  const pods = items.filter((e) => e.kind === "podcast");
  const courses = items.filter((e) => e.kind === "course");
  const subjects = Array.from(new Set(courses.map((c) => (c.tags || [])[0] || "other")));
  const other = items.filter((e) => e.kind !== "podcast" && e.kind !== "course");

  return (
    <div className="space-y-6">
      <PageTitle>{t("edu.title")}</PageTitle>

      <section id="podcasts" className="space-y-2 scroll-mt-4">
        <h2 className="font-serif text-xl font-bold text-navy">🎧 {t("edu.podcasts")}</h2>
        <p className="text-sm">{t("edu.podcastsnote")}</p>
        <div className="grid gap-3 md:grid-cols-3">
          {SIDES.map((side) => (
            <div key={side} className="space-y-2">
              <h3 className="text-sm font-semibold uppercase tracking-wide text-black/70">{side}</h3>
              {pods.filter((p) => p.approach === side).map((p) => <Item key={p.id} e={p} />)}
            </div>
          ))}
        </div>
      </section>

      {courses.length > 0 && (
        <section className="space-y-2">
          <h2 className="font-serif text-xl font-bold text-navy">{t("edu.courses")}</h2>
          {subjects.map((s) => (
            <div key={s} className="grid gap-3 sm:grid-cols-2">
              {courses.filter((c) => ((c.tags || [])[0] || "other") === s).map((c) => <Item key={c.id} e={c} />)}
            </div>
          ))}
        </section>
      )}

      {other.length > 0 && (
        <section className="grid gap-3 sm:grid-cols-2">{other.map((e) => <Item key={e.id} e={e} />)}</section>
      )}

      {landmarks.length > 0 && (
        <section className="space-y-2">
          <h2 className="font-serif text-xl font-bold text-navy">{t("home.landmarks")}</h2>
          <div className="grid gap-3">{landmarks.map((c) => <CaseCard key={c.id} c={c} />)}</div>
        </section>
      )}
    </div>
  );
}
