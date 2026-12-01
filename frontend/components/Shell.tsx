"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import { PaywallModal } from "./ui";

export default function Shell({ children }: { children: ReactNode }) {
  const { t, lang, setLang } = useI18n();
  const { me, refresh } = useSession();
  const path = usePathname();
  const router = useRouter();

  useEffect(() => {
    if ("serviceWorker" in navigator && process.env.NODE_ENV === "production") {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
  }, []);

  const signOut = async () => {
    try { await api("/auth/logout", { method: "POST" }); } catch {}
    await refresh();
    router.push("/");
  };

  const top = [
    ["/search", t("nav.search")], ["/pricing", t("nav.pricing")], ["/education", t("nav.education")],
    ["/board", t("nav.board")],
  ];
  const mine = me ? [
    ["/matters", t("nav.matters")], ["/deadlines", t("nav.deadlines")], ["/messages", t("nav.messages")],
    ["/special-master", t("nav.special")], ["/account", t("nav.account")],
    ...(me.role === "admin" ? [["/admin", t("nav.admin")]] : []),
  ] : [];
  const bottom = [
    ["/", t("nav.home"), "⌂"], ["/search", t("nav.search"), "⌕"], ["/matters", t("nav.matters"), "▤"],
    ["/board", t("nav.board"), "☰"], [me ? "/account" : "/signin", me ? t("nav.account") : t("nav.signin"), "◉"],
  ];

  return (
    <>
      <div className="site-bg" aria-hidden />
      <div className="site-content min-h-screen flex flex-col pb-16 sm:pb-0">
        <header className="bg-navy text-white">
          <div className="mx-auto max-w-6xl px-4 py-3 flex items-center gap-4">
            <Link href="/" className="font-serif text-lg font-bold leading-tight">
              A Court of Record<span className="block text-xs font-normal text-gold">Administrative Services</span>
            </Link>
            <nav className="hidden sm:flex flex-wrap gap-3 text-sm ml-auto">
              {[...top, ...mine].map(([href, label]) => (
                <Link key={href} href={href} className={path === href ? "text-gold" : "hover:text-gold"}>{label}</Link>
              ))}
              {me ? (
                <button onClick={signOut} className="hover:text-gold">{t("nav.signout")}</button>
              ) : (
                <>
                  <Link href="/signin" className="hover:text-gold">{t("nav.signin")}</Link>
                  <Link href="/signup" className="rounded bg-gold px-2 text-navy-dark font-semibold">{t("nav.signup")}</Link>
                </>
              )}
            </nav>
            <button
              onClick={() => setLang(lang === "en" ? "es" : "en")}
              className="ml-auto sm:ml-2 rounded border border-white/40 px-2 py-0.5 text-xs"
              aria-label="Language"
            >
              {lang === "en" ? "Español" : "English"}
            </button>
          </div>
        </header>

        <main className="flex-1 mx-auto w-full max-w-6xl px-4 py-6">{children}</main>

        <footer className="bg-navy-dark/95 text-white/80 text-xs">
          <div className="mx-auto max-w-6xl px-4 py-4 space-y-1">
            <p>{t("site.notcourt")}</p>
            <p>© {new Date().getFullYear()} A Court of Record</p>
          </div>
        </footer>

        <nav className="sm:hidden fixed bottom-0 inset-x-0 z-40 bg-navy text-white grid grid-cols-5 text-[11px]">
          {bottom.map(([href, label, icon]) => (
            <Link key={label} href={href} className={`flex flex-col items-center py-2 ${path === href ? "text-gold" : ""}`}>
              <span className="text-lg leading-none">{icon}</span>{label}
            </Link>
          ))}
        </nav>
      </div>
      <PaywallModal />
    </>
  );
}
