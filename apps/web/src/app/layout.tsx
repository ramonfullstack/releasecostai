import type { Metadata } from "next";
import Link from "next/link";

import "./globals.css";

export const metadata: Metadata = {
  title: "ReleaseCost AI",
  description: "Evidence-based cloud cost and operational investigations",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <nav className="site">
          <Link href="/">Home</Link>
          <Link href="/dashboard">Dashboard</Link>
          <Link href="/investigations">Investigations</Link>
        </nav>
        {children}
      </body>
    </html>
  );
}
