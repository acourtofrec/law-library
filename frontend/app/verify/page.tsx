"use client";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { ErrorNote, PageTitle } from "@/components/ui";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

function VerifyInner() {
  const { t } = useI18n();
  const sp = useSearchParams();
  const router = useRouter();
  const [email, setEmail] = useState(sp.get("email") || "");
  const [code, setCode] = useState("");
  const [err, setErr] = useState<any>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    try {
      await api("/auth/verify-email", { method: "POST", json: { email, code } });
      router.push("/signin?verified=1");
    } catch (x) { setErr(x); }
  };

  return (
    <form onSubmit={submit} className="card max-w-md mx-auto space-y-3">
      <PageTitle>{t("auth.verify")}</PageTitle>
      <p>{t("auth.checkemail")}</p>
      <input className="input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
      <input className="input tracking-widest text-center text-xl" inputMode="numeric" maxLength={6} value={code} onChange={(e) => setCode(e.target.value)} placeholder="000000" required />
      <ErrorNote error={err} />
      <button className="btn btn-primary w-full">{t("auth.verify")}</button>
    </form>
  );
}

export default function Verify() { return <Suspense><VerifyInner /></Suspense>; }
