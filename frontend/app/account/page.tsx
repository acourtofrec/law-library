"use client";
import { useEffect, useState } from "react";
import { ErrorNote, PageTitle, RequireSignIn } from "@/components/ui";
import { api, fmtDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import { appLockEnabled, isNativeApp, setAppLock } from "@/lib/native";

function AccountView() {
  const { t } = useI18n();
  const { me } = useSession();
  const [subs, setSubs] = useState<any[]>([]);
  const [ags, setAgs] = useState<any[]>([]);
  const [notes, setNotes] = useState<any[]>([]);
  const [reqs, setReqs] = useState<any[]>([]);
  const [receipts, setReceipts] = useState<any[]>([]);
  const [err, setErr] = useState<any>(null);
  const [lock, setLock] = useState(false);
  useEffect(() => { appLockEnabled().then(setLock); }, []);

  const load = () => {
    api("/billing/subscriptions").then(setSubs).catch(() => {});
    api("/account/agreements").then(setAgs).catch(() => {});
    api("/account/notifications").then(setNotes).catch(() => {});
    api("/account/requests").then(setReqs).catch(() => {});
    api("/billing/receipts").then(setReceipts).catch(() => {});
  };
  useEffect(load, []);

  const cancel = async (id: string) => {
    if (!confirm("Cancel this plan at the end of the paid month?")) return;
    try { await api(`/billing/subscriptions/${id}/cancel`, { method: "POST" }); load(); } catch (x) { setErr(x); }
  };

  if (!me) return null;
  const e = me.entitlements;
  return (
    <div className="space-y-4">
      <PageTitle>{t("nav.account")}</PageTitle>
      <ErrorNote error={err} />
      <section className="card space-y-1">
        <p><strong>{me.username}</strong> · {me.email}</p>
        <p className="text-sm">Plan: {e.tier_codes.join(", ")}{e.member ? " · Church member" : ""}{e.staff ? ` · ${me.role}` : ""}</p>
        <p className="text-sm">Library: {e.unlimited_cases ? [e.library_federal && "Federal", ...e.library_states, (e.member || e.staff) && "All"].filter(Boolean).join(", ") : "3 full cases a day"}</p>
        <p className="text-sm">Text-message sign-in: {me.phone_verified ? "on" : "not set up"}</p>
      </section>

      {isNativeApp() && (
        <section className="card flex items-center justify-between">
          <span>Lock the app with Face ID or fingerprint</span>
          <button className={`btn ${lock ? "btn-primary" : "btn-ghost"}`} onClick={async () => setLock(await setAppLock(!lock).catch(() => lock))}>{lock ? "On" : "Off"}</button>
        </section>
      )}
      <section className="card">
        <h2 className="font-serif font-bold text-navy mb-2">Plans</h2>
        {subs.length === 0 && <p className="text-sm">Free account.</p>}
        {subs.map((s) => (
          <div key={s.id} className="flex items-center justify-between border-b last:border-0 py-2 text-sm">
            <span>{s.tier}{s.state ? ` (${s.state})` : ""} · {s.status}{s.renews_or_ends ? ` · until ${fmtDate(s.renews_or_ends)}` : ""}{s.cancel_at_period_end ? " · canceling" : ""}</span>
            {s.status === "active" && !s.cancel_at_period_end && <button className="btn btn-ghost text-xs" onClick={() => cancel(s.id)}>Cancel online</button>}
          </div>
        ))}
        {receipts.length > 0 && <p className="text-xs mt-2">Receipts: {receipts.map((r) => `${r.receipt} ($${(r.amount_cents / 100).toFixed(2)})`).join(" · ")}</p>}
      </section>

      <section className="card">
        <h2 className="font-serif font-bold text-navy mb-2">Notifications</h2>
        {notes.length === 0 && <p className="text-sm">None.</p>}
        {notes.slice(0, 20).map((n) => (
          <div key={n.id} className={`text-sm py-1 ${n.read ? "text-black/60" : ""}`}>
            <a href={n.link || "#"} onClick={() => api(`/account/notifications/${n.id}/read`, { method: "POST" })}>{n.title}</a> · {fmtDate(n.created_at)}
          </div>
        ))}
      </section>

      <section className="card">
        <h2 className="font-serif font-bold text-navy mb-2">Agreements signed (kept permanently)</h2>
        {ags.map((a, i) => <p key={i} className="text-sm">{a.title} · v{a.version} · {fmtDate(a.accepted_at)}</p>)}
      </section>

      <section className="card">
        <h2 className="font-serif font-bold text-navy mb-2">Previous requests</h2>
        {reqs.map((r, i) => <p key={i} className="text-sm">{r.title} · {fmtDate(r.date)}</p>)}
      </section>
    </div>
  );
}

export default function Account() { return <RequireSignIn><AccountView /></RequireSignIn>; }
