import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import "./globals.css";
import Shell from "@/components/Shell";
import { LanguageProvider } from "@/lib/i18n";
import { SessionProvider } from "@/lib/session";

export const metadata: Metadata = {
  title: { default: "A Court of Record Administrative Services", template: "%s · A Court of Record" },
  description: "Law library, research assistant and document tools for people who represent themselves: cases, statutes and court rules with citation status and case summaries.",
  manifest: "/manifest.webmanifest",
  applicationName: "A Court of Record",
  appleWebApp: { capable: true, title: "Court of Record", statusBarStyle: "default" },
  icons: { icon: "/icons/icon-192.png", apple: "/icons/icon-192.png" },
  openGraph: { type: "website", siteName: "A Court of Record Administrative Services" },
};

export const viewport: Viewport = { themeColor: [{ media: "(prefers-color-scheme: dark)", color: "#10151f" }, { media: "(prefers-color-scheme: light)", color: "#1f2f4f" }], width: "device-width", initialScale: 1, viewportFit: "cover" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        {/* Set light/dark before the page paints, so there is no flash */}
        <script dangerouslySetInnerHTML={{ __html: `try{var t=localStorage.getItem("theme");if(t==="dark"||(!t&&matchMedia("(prefers-color-scheme: dark)").matches))document.documentElement.classList.add("dark")}catch(e){}` }} />
      </head>
      <body>
        <LanguageProvider>
          <SessionProvider>
            <Shell>{children}</Shell>
          </SessionProvider>
        </LanguageProvider>
      </body>
    </html>
  );
}
