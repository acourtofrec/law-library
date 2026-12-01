"use client";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ErrorNote, PageTitle, RequireSignIn } from "@/components/ui";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

// Intake (site map D1): plain questions; GRAM's intake agent reads the answers.
const QUESTIONS: [string, string][] = [
  ["court", "Which court is the case in (or will it be in)?"],
  ["case_number", "Docket or case number, if there is one"],
  ["role", "Are you the one who started the case, or the one responding?"],
  ["stage", "What stage is the case at (not started, just filed, hearing scheduled, decided, on appeal)?"],
  ["what_happened", "In your own words, what happened?"],
  ["what_you_want", "What outcome are you asking for?"],
  ["deadlines", "Any dates you have been given (hearings, deadlines)?"],
  ["church_or_state", "Do you believe this involves your rights as a church member (separation of church and state)? Yes / No / Not sure"],
];

function NewMatter() {
  const { t } = useI18n();
  const router = useRouter();
  const [title, setTitle] = useState("");
  const [jur, setJur] = useState("");
  const [jurs, setJurs] = useState<any[]>([]);
  const [a, setA] = useState<Record<string, string>>({});
  const [err, setErr] = useState<any>(null);
  useEffect(() => { api("/library/jurisdictions").then(setJurs).catch(() => {}); }, []);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setErr(null);
    try {
      const r = await api("/matters", { method: "POST", json: { title, jurisdiction_code: jur || null, stage: a.stage || null, answers: a } });
      router.push(`/matters/${r.id}`);
    } catch (x) { setErr(x); }
  };

  return (
    <form onSubmit={submit} className="space-y-3 max-w-3xl">
      <PageTitle>{t("matters.new")}</PageTitle>
      <div className="card space-y-3">
        <div><label className="label">Short title for this matter</label><input className="input" required minLength={3} value={title} onChange={(e) => setTitle(e.target.value)} /></div>
        <div><label className="label">Jurisdiction</label>
          <select className="input" value={jur} onChange={(e) => setJur(e.target.value)}>
            <option value="">Choose…</option>{jurs.map((j) => <option key={j.code} value={j.code}>{j.name}</option>)}
          </select>
        </div>
        {QUESTIONS.map(([k, q]) => (
          <div key={k}><label className="label">{q}</label>
            <textarea className="input" rows={k === "what_happened" ? 5 : 2} value={a[k] || ""} onChange={(e) => setA({ ...a, [k]: e.target.value })} />
          </div>
        ))}
        <p className="text-xs text-black/60">Do not enter Social Security numbers. Your answers are encrypted and deleted with your folder after 90 days without activity.</p>
        <ErrorNote error={err} />
        <button className="btn btn-primary">{t("common.continue")}</button>
      </div>
    </form>
  );
}

export default function Page() { return <RequireSignIn><NewMatter /></RequireSignIn>; }
