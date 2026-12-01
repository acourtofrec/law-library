"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ErrorNote, PageTitle } from "@/components/ui";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";

// Second step depends on the account (GRAM, 2026-11-29):
// none (free) · sms (paid) · totp (staff, or anyone who added an app)
// sms_setup (paid, no phone yet) · totp_setup (staff, no app yet)
export default function SignIn() {
  const { t } = useI18n();
  const { refresh } = useSession();
  const router = useRouter();
  const [f, setF] = useState({ email: "", password: "" });
  const [step, setStep] = useState<string>("password");
  const [code, setCode] = useState("");
  const [phone, setPhone] = useState("");
  const [phoneSent, setPhoneSent] = useState(false);
  const [totp, setTotp] = useState<any>(null);
  const [err, setErr] = useState<any>(null);

  const done = async () => { await refresh(); router.push("/"); };

  const login = async (e: React.FormEvent) => {
    e.preventDefault(); setErr(null);
    try {
      const r = await api("/auth/login", { method: "POST", json: f });
      if (r.second_factor === "none") return done();
      setStep(r.second_factor);
      if (r.second_factor === "totp_setup") setTotp(await api("/account/mfa/totp/setup", { method: "POST" }));
    } catch (x: any) {
      if (x?.detail?.code === "email_unverified") router.push(`/verify?email=${encodeURIComponent(f.email)}`);
      else setErr(x);
    }
  };

  const second = async (e: React.FormEvent) => {
    e.preventDefault(); setErr(null);
    try {
      if (step === "sms" || step === "totp") await api("/auth/mfa", { method: "POST", json: { method: step, code } });
      else if (step === "sms_setup") {
        if (!phoneSent) { await api("/account/phone", { method: "POST", json: { phone } }); setPhoneSent(true); return; }
        await api("/account/phone/verify", { method: "POST", json: { code } });
      } else if (step === "totp_setup") {
        await api("/account/mfa/totp/confirm", { method: "POST", json: { credential_id: totp.credential_id, code } });
      }
      await done();
    } catch (x) { setErr(x); }
  };

  if (step === "password") return (
    <form onSubmit={login} className="card max-w-md mx-auto space-y-3">
      <PageTitle>{t("nav.signin")}</PageTitle>
      <input className="input" type="email" placeholder={t("auth.email")} required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />
      <input className="input" type="password" placeholder={t("auth.password")} required value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} />
      <ErrorNote error={err} />
      <button className="btn btn-primary w-full">{t("auth.signin")}</button>
      <div className="flex justify-between text-sm">
        <Link className="underline" href="/account/reset">{t("auth.forgot")}</Link>
        <Link className="underline" href="/signup">{t("nav.signup")}</Link>
      </div>
    </form>
  );

  return (
    <form onSubmit={second} className="card max-w-md mx-auto space-y-3">
      <PageTitle>{t("nav.signin")}</PageTitle>
      {step === "sms" && <p>{t("auth.sms")}</p>}
      {step === "totp" && <p>{t("auth.totp")}</p>}
      {step === "sms_setup" && (
        <>
          <p>{t("auth.addphone")}</p>
          <input className="input" placeholder="+18605551234" value={phone} onChange={(e) => setPhone(e.target.value)} disabled={phoneSent} />
          {phoneSent && <p>{t("auth.sms")}</p>}
        </>
      )}
      {step === "totp_setup" && totp && (
        <>
          <p>{t("auth.setuptotp")}</p>
          <p className="text-sm break-all">Key: <code>{totp.secret}</code></p>
          <a className="underline text-sm" href={totp.otpauth_uri}>Open in authenticator app</a>
        </>
      )}
      {(step !== "sms_setup" || phoneSent) && (
        <input className="input tracking-widest text-center text-xl" inputMode="numeric" maxLength={6} value={code} onChange={(e) => setCode(e.target.value)} placeholder="000000" />
      )}
      <ErrorNote error={err} />
      <button className="btn btn-primary w-full">{step === "sms_setup" && !phoneSent ? t("common.send") : t("auth.verify")}</button>
    </form>
  );
}
