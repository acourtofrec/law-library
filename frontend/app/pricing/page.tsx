"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { ErrorNote, Markdown, PageTitle } from "@/components/ui";
import { api, money } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import { isNativeApp, openOnWebsite } from "@/lib/native";

const NAMES: Record<string, string> = {
  free: "Free account", state: "State library (one state)", federal: "Federal library", federal_state: "Federal + State",
  full_admin: "Full administrative services", special_master: "Special master", session_extra: "Extra or emergency special master session",
  member_gram: "Members: GRAM", session_member: "Members: special master session",
};
const POINTS: Record<string, string[]> = {
  free: ["Search and result lists", "3 full cases a day", "Deadline tracker", "Community board", "Landmark cases and education"],
  state: ["Everything in Free", "Unlimited full cases for one state"],
  federal: ["Everything in Free", "Unlimited federal cases, statutes and rules"],
  federal_state: ["Federal library", "Plus one state"],
  full_admin: ["Federal and all states", "GRAM evaluation of your matter and options", "Document creation tools"],
  special_master: ["Everything in Full administrative services", "2 special master sessions a month", "Calendar access"],
  session_extra: ["One special master session", "Emergency meetings after an initial session"],
  member_gram: ["Full library (free for members)", "GRAM administrative services"],
  session_member: ["One special master session"],
};

export default function Pricing() {
  const { t } = useI18n();
  const { me } = useSession();
  const [data, setData] = useState<any>(null);
  const [state, setState] = useState("CT");
  const [jurs, setJurs] = useState<any[]>([]);
  const [need, setNeed] = useState<any>(null);   // agreement to accept first
  const [err, setErr] = useState<any>(null);
  const [msg, setMsg] = useState("");

  useEffect(() => {
    api("/billing/tiers").then(setData).catch(setErr);
    api("/library/jurisdictions").then((j) => setJurs(j.filter((x: any) => x.kind !== "federal"))).catch(() => {});
  }, []);

  const buy = async (code: string) => {
    setErr(null); setMsg("");
    if (!me) { location.href = "/signup"; return; }
    // Inside the iPhone / Android apps, plans are bought on the website (see mobile/README.md)
    if (isNativeApp()) { await openOnWebsite(`/pricing?plan=${code}`); return; }
    try {
      const r = await api("/billing/checkout", { method: "POST", json: { tier_code: code, state_code: code.includes("state") ? state : null } });
      if (r.redirect_url) { location.href = r.redirect_url; return; }
      if (r.test_mode && confirm("Test mode: no card is charged. Complete this test purchase?")) {
        await api(`/billing/test-confirm/${r.reference}`, { method: "POST" });
        setMsg("Test purchase complete. Sign in again to finish setting up text-message sign-in.");
      }
    } catch (x: any) {
      if (x?.detail?.code === "agreement_required") {
        const ag = await api(`/agreements/${x.detail.agreement}`).catch(() => null);
        setNeed({ ag, code, agreement: x.detail.agreement });
      } else setErr(x);
    }
  };

  const accept = async () => {
    if (!need?.ag) return;
    await api(`/account/agreements/${need.ag.id}/accept`, { method: "POST" });
    const code = need.code; setNeed(null); buy(code);
  };

  if (!data) return <ErrorNote error={err} />;
  const visible = data.tiers.filter((x: any) => !x.members_only || me?.entitlements.member);
  return (
    <div className="space-y-4">
      <PageTitle>{t("pricing.title")}</PageTitle>
      <p className="text-sm">{data.label} · {data.note}</p>
      <ErrorNote error={err} />
      {msg && <p className="card bg-green-50">{msg}</p>}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {visible.map((tier: any) => (
          <div key={tier.code} className="card flex flex-col">
            <h2 className="font-serif text-lg font-bold text-navy">{NAMES[tier.code] || tier.code}</h2>
            <p className="text-2xl font-bold my-1">{money(tier.price_cents)}<span className="text-sm font-normal">{tier.price_cents ? (tier.one_time ? " each" : " / month") : ""}</span></p>
            <ul className="text-sm list-disc ml-5 flex-1">{(POINTS[tier.code] || []).map((p) => <li key={p}>{p}</li>)}</ul>
            {tier.code === "state" || tier.code === "federal_state" ? (
              <select className="input mt-2" value={state} onChange={(e) => setState(e.target.value)}>
                {jurs.map((j) => <option key={j.code} value={j.code}>{j.name}</option>)}
              </select>
            ) : null}
            {tier.code === "free"
              ? !me && <Link href="/signup" className="btn btn-ghost mt-3">{t("nav.signup")}</Link>
              : <button className="btn btn-primary mt-3" onClick={() => buy(tier.code)}>{t("common.continue")}</button>}
          </div>
        ))}
      </div>
      {need && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <div className="card max-w-2xl w-full max-h-[85vh] overflow-y-auto space-y-3">
            {need.ag ? (
              <>
                <h2 className="font-serif text-lg font-bold">{need.ag.title}</h2>
                <Markdown text={need.ag.body} />
                <div className="flex gap-2 justify-end">
                  <button className="btn btn-ghost" onClick={() => setNeed(null)}>{t("common.cancel")}</button>
                  <button className="btn btn-primary" onClick={accept}>I agree</button>
                </div>
              </>
            ) : (
              <>
                <p>The {need.agreement} agreement for this plan has not been published yet. Purchases open once it is approved.</p>
                <button className="btn btn-ghost" onClick={() => setNeed(null)}>OK</button>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
