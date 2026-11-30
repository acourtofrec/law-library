import type { ReactNode } from "react";

export const metadata = {
  title: "A Court of Record Administrative Services",
  description: "Law library, research and document tools for self-represented people.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
