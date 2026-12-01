"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ErrorNote, Markdown, PageTitle } from "@/components/ui";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export default function SignUp() {
  const { t, lang } = useI18n();
  const router = useRouter();
  const [ag, setAg] = useState<any>(null);
  const [f, setF] = useState({ email: "", password: "", username: "" });
  const [age, setAge] = useState(false);
  const [agree, setAgree] = useState(false);
  const [err, setErr] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => { api(`/agreements/AG1?language=${lang}`).then(setAg).catch(setErr); }, [lang]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true); setErr(null);
    try {
      await api("/auth/register", { method: "POST", json: { ...f, age_confirmed: age, language: lang, agreement_version_id: ag.id } });
      router.push(`/verify?email=${encodeURIComponent(f.email)}`);
    } catch (x) { setErr(x); } finally { setBusy(false); }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-4">
      <PageTitle>{t("nav.signup")}</PageTitle>
      {ag && (
        <section className="card max-h-[50vh] overflow-y-auto">
          <h2 className="font-serif text-lg font-bold text-navy">{ag.title}</h2>
          <p className="text-xs text-black/60">Version {ag.version}{ag.language !== lang ? " · shown in English" : ""}</p>
          <Markdown text={ag.body} />
        </section>
      )}
      <form onSubmit={submit} className="card space-y-3">
        <div><label className="label">{t("auth.email")}</label><input className="input" type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></div>
        <div><label className="label">{t("auth.password")} (12+)</label><input className="input" type="password" minLength={12} required value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></div>
        <div><label className="label">{t("auth.username")}</label><input className="input" pattern="[A-Za-z0-9_.\-]{3,40}" required value={f.username} onChange={(e) => setF({ ...f, username: e.target.value })} /></div>
        <label className="flex gap-2 items-start"><input type="checkbox" checked={age} onChange={(e) => setAge(e.target.checked)} required /> {t("auth.age")}</label>
        <label className="flex gap-2 items-start"><input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} required /> {t("auth.agree")}</label>
        <ErrorNote error={err} />
        <button className="btn btn-primary w-full" disabled={busy || !ag || !age || !agree}>{t("auth.create")}</button>
        <p className="text-sm text-center"><Link className="underline" href="/signin">{t("nav.signin")}</Link></p>
      </form>
    </div>
  );
}
