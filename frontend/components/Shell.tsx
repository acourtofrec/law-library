"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import ChatNow from "./ChatNow";
import NativeBridge from "./NativeBridge";
import { PaywallModal } from "./ui";

export default function Shell({ children }: { children: ReactNode }) {
  const { t, lang, setLang } = useI18n();
  const { me, refresh } = useSession();
  const [site, setSite] = useState<any>(null);
  useEffect(() => { api("/site").then(setSite).catch(() => {}); }, []);
  const path = usePathname();
  const router = useRouter();
  const [more, setMore] = useState(false);
  useEffect(() => setMore(false), [path]);

  useEffect(() => {
    if ("serviceWorker" in navigator && process.env.NODE_ENV === "production") {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
  }, []);

  // Theme: auto (device setting) -> dark -> light
  const [theme, setTheme] = useState<"auto" | "dark" | "light">("auto");
  useEffect(() => { try { setTheme((localStorage.getItem("theme") as any) || "auto"); } catch {} }, []);
  const cycleTheme = () => {
    const next = theme === "auto" ? "dark" : theme === "dark" ? "light" : "auto";
    setTheme(next);
    try { next === "auto" ? localStorage.removeItem("theme") : localStorage.setItem("theme", next); } catch {}
    const dark = next === "dark" || (next === "auto" && matchMedia("(prefers-color-scheme: dark)").matches);
    document.documentElement.classList.toggle("dark", dark);
  };

  const signOut = async () => {
    try { await api("/auth/logout", { method: "POST" }); } catch {}
    await refresh();
    router.push("/");
  };

  const top = [
    ["/search", t("nav.search")], ["/research", t("nav.research")], ["/pricing", t("nav.pricing")], ["/education", t("nav.education")],
    ["/education#podcasts", t("nav.podcasts")], ["/resources", t("nav.resources")], ["/board", t("nav.board")],
  ];
  const mine = me ? [
    ["/matters", t("nav.matters")], ["/deadlines", t("nav.deadlines")], ["/messages", t("nav.messages")], ["/sharing", t("nav.sharing")], ["/services", t("nav.services")],
    ["/special-master", t("nav.special")], ["/account", t("nav.account")],
    ...(me.role === "admin" ? [["/admin", t("nav.admin")]] : []),
    ...(me.role === "admin" || me.role === "notary" ? [["/services/staff", t("nav.staffqueue")]] : []),
  ] : [];
  const bottom = [
    ["/", t("nav.home"), "⌂"], ["/search", t("nav.search"), "⌕"], ["/matters", t("nav.matters"), "▤"],
    ["/board", t("nav.board"), "☰"],
  ];

  return (
    <>
      <div className="site-bg" aria-hidden />
      <div className="site-content min-h-screen flex flex-col pb-[calc(4rem+env(safe-area-inset-bottom))] lg:pb-0">
        <header className="bg-navy text-white">
          <div className="mx-auto max-w-6xl px-4 py-3 flex items-center gap-4">
            <Link href="/" className="font-serif text-lg font-bold leading-tight">
              A Court of Record<span className="block text-xs font-normal text-gold">Administrative Services</span>
            </Link>
            <nav className="hidden lg:flex flex-wrap gap-3 text-sm ml-auto">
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
            <button onClick={cycleTheme} className="ml-auto lg:ml-2 rounded border border-white/40 px-3 py-1.5 text-sm"
                    aria-label="Light or dark display" title={theme === "auto" ? "Display: automatic" : theme === "dark" ? "Display: dark" : "Display: light"}>
              {theme === "auto" ? "◐" : theme === "dark" ? "☾" : "☀"}
            </button>
            <button
              onClick={() => setLang(lang === "en" ? "es" : "en")}
              className="rounded border border-white/40 px-3 py-1.5 text-sm"
              aria-label="Language"
            >
              {lang === "en" ? "Español" : "English"}
            </button>
          </div>
        </header>

        <main className="flex-1 mx-auto w-full max-w-6xl px-4 py-6">{children}</main>

        <footer className="bg-navy-dark/95 text-white/80 text-xs">
          <div className="mx-auto max-w-6xl px-4 py-4 space-y-1">
            {(site?.app_store_url || site?.play_store_url) && (
              <p className="flex gap-3 flex-wrap items-center">
                <span>{t("footer.getapp")}</span>
                {site.app_store_url && <a className="underline" href={site.app_store_url} target="_blank" rel="noreferrer">App Store</a>}
                {site.play_store_url && <a className="underline" href={site.play_store_url} target="_blank" rel="noreferrer">Google Play</a>}
              </p>
            )}
            {site?.social?.length > 0 && (
              <p className="flex gap-3 flex-wrap">{site.social.map((l: any) => <a key={l.url} className="underline" href={l.url} target="_blank" rel="noreferrer me">{l.name}</a>)}</p>
            )}
            <p><Link className="underline" href="/board">{t("footer.suggest")}</Link></p>
            <p>{t("site.notcourt")}</p>
            <p>© {new Date().getFullYear()} A Court of Record</p>
          </div>
        </footer>

        {more && (
          <div className="lg:hidden fixed inset-0 z-40 bg-black/30" onClick={() => setMore(false)}>
            <div className="absolute bottom-[calc(4rem+env(safe-area-inset-bottom))] inset-x-0 bg-paper rounded-t-2xl p-2 grid grid-cols-2 sm:grid-cols-3 gap-1"
                 onClick={(e) => e.stopPropagation()}>
              {[...top, ...mine, ...(me ? [] : [["/signin", t("nav.signin")]])].filter(([h]) => !bottom.some(([b]) => b === h)).map(([href, label]) => (
                <Link key={href} href={href} className="rounded-lg px-4 py-3 text-navy font-medium hover:bg-navy/5">{label}</Link>
              ))}
              {me ? <button onClick={signOut} className="rounded-lg px-4 py-3 text-left text-navy font-medium">{t("nav.signout")}</button>
                  : <Link href="/signup" className="rounded-lg px-4 py-3 text-navy font-medium">{t("nav.signup")}</Link>}
            </div>
          </div>
        )}
        <nav className="lg:hidden fixed bottom-0 inset-x-0 z-50 bg-navy text-white grid grid-cols-5 text-[11px] sm:text-xs pb-[env(safe-area-inset-bottom)]">
          {bottom.slice(0, 4).map(([href, label, icon]) => (
            <Link key={label} href={href} className={`flex flex-col items-center justify-center min-h-14 ${path === href ? "text-gold" : ""}`}>
              <span className="text-lg leading-none">{icon}</span>{label}
            </Link>
          ))}
          <button onClick={() => setMore(!more)} className={`flex flex-col items-center justify-center min-h-14 ${more ? "text-gold" : ""}`} aria-expanded={more}>
            <span className="text-lg leading-none">⋯</span>{t("nav.more")}
          </button>
        </nav>
      </div>
      <ChatNow />
      <PaywallModal />
      <NativeBridge />
    </>
  );
}
