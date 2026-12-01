"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ErrorNote, PageTitle } from "@/components/ui";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export default function Reset() {
  const { t } = useI18n();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [code, setCode] = useState("");
  const [pw, setPw] = useState("");
  const [err, setErr] = useState<any>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setErr(null);
    try {
      if (!sent) { await api("/auth/password-reset", { method: "POST", json: { email } }); setSent(true); return; }
      await api("/auth/password-reset/confirm", { method: "POST", json: { email, code, new_password: pw } });
      router.push("/signin");
    } catch (x) { setErr(x); }
  };

  return (
    <form onSubmit={submit} className="card max-w-md mx-auto space-y-3">
      <PageTitle>{t("auth.forgot")}</PageTitle>
      <input className="input" type="email" placeholder={t("auth.email")} value={email} onChange={(e) => setEmail(e.target.value)} disabled={sent} required />
      {sent && (
        <>
          <p className="text-sm">{t("auth.checkemail")}</p>
          <input className="input" inputMode="numeric" maxLength={6} placeholder={t("auth.code")} value={code} onChange={(e) => setCode(e.target.value)} required />
          <input className="input" type="password" minLength={12} placeholder={`${t("auth.password")} (12+)`} value={pw} onChange={(e) => setPw(e.target.value)} required />
        </>
      )}
      <ErrorNote error={err} />
      <button className="btn btn-primary w-full">{sent ? t("common.save") : t("common.send")}</button>
    </form>
  );
}
