"use client";
import { useEffect, useState } from "react";
import { ErrorNote, PageTitle, RequireSignIn } from "@/components/ui";
import { api, fmtDate } from "@/lib/api";
import { addToCalendar } from "@/lib/native";
import { useI18n } from "@/lib/i18n";

function Deadlines() {
  const { t } = useI18n();
  const [rows, setRows] = useState<any[]>([]);
  const [jurs, setJurs] = useState<any[]>([]);
  const [rules, setRules] = useState<any[]>([]);
  const [f, setF] = useState<any>({ title: "", due_on: "", trigger_date: "", deadline_rule_id: "", jur: "" });
  const [warn, setWarn] = useState<string | null>(null);
  const [err, setErr] = useState<any>(null);

  const load = () => api("/deadlines").then(setRows).catch(() => {});
  useEffect(() => { load(); api("/library/jurisdictions").then(setJurs).catch(() => {}); }, []);
  useEffect(() => { if (f.jur) api(`/deadline-rules?jurisdiction=${f.jur}`).then(setRules).catch(() => setRules([])); }, [f.jur]);

  const add = async (e: React.FormEvent) => {
    e.preventDefault(); setErr(null); setWarn(null);
    try {
      const r = await api("/deadlines", { method: "POST", json: {
        title: f.title, due_on: f.due_on, trigger_date: f.trigger_date || null, deadline_rule_id: f.deadline_rule_id || null } });
      if (r.note) setWarn(r.note);
      setF({ ...f, title: "", due_on: "" }); load();
    } catch (x) { setErr(x); }
  };

  return (
    <div className="space-y-4">
      <PageTitle>{t("deadlines.title")}</PageTitle>
      <form onSubmit={add} className="card grid gap-2 sm:grid-cols-2">
        <input className="input sm:col-span-2" placeholder="What is due" required value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} />
        <label className="text-sm">Due date<input className="input" type="date" required value={f.due_on} onChange={(e) => setF({ ...f, due_on: e.target.value })} /></label>
        <label className="text-sm">Jurisdiction (optional, to check the rule)
          <select className="input" value={f.jur} onChange={(e) => setF({ ...f, jur: e.target.value })}>
            <option value="">—</option>{jurs.map((j) => <option key={j.code} value={j.code}>{j.name}</option>)}
          </select>
        </label>
        {rules.length > 0 && (
          <>
            <label className="text-sm">Rule
              <select className="input" value={f.deadline_rule_id} onChange={(e) => setF({ ...f, deadline_rule_id: e.target.value })}>
                <option value="">—</option>{rules.map((r) => <option key={r.id} value={r.id}>{r.citation}: {r.days} {r.day_type} days from {r.trigger}</option>)}
              </select>
            </label>
            <label className="text-sm">Date the clock started<input className="input" type="date" value={f.trigger_date} onChange={(e) => setF({ ...f, trigger_date: e.target.value })} /></label>
          </>
        )}
        <ErrorNote error={err} />
        <button className="btn btn-primary sm:col-span-2">{t("deadlines.add")}</button>
      </form>
      {warn && <p className="card border-amber-400 bg-amber-50"><strong>{t("deadlines.warning")}:</strong> {warn}</p>}
      {rows.map((d) => (
        <div key={d.id} className={`card ${d.conflict ? "border-amber-400" : ""}`}>
          <div className="flex justify-between gap-2 items-start">
            <span><strong>{d.title}</strong> · {fmtDate(d.due_on)}</span>
            <button className="btn btn-ghost text-sm" onClick={() => { const [y, m, dd] = d.due_on.split("-").map(Number); addToCalendar(`Due: ${d.title}`, new Date(y, m - 1, dd)); }}>Add to calendar</button>
          </div>
          {d.note && <p className="text-sm text-amber-900">{d.note}</p>}
        </div>
      ))}
    </div>
  );
}

export default function Page() { return <RequireSignIn><Deadlines /></RequireSignIn>; }
