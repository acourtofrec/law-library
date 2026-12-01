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

export const viewport: Viewport = { themeColor: "#1f2f4f", width: "device-width", initialScale: 1, viewportFit: "cover" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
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
