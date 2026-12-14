import type { Metadata } from "next";
import Link from "next/link";
import { AuthControls } from "../components/auth-controls";

import "./globals.css";

export const metadata: Metadata = {
  title: "ReleaseCost AI",
  description: "Evidence-based cloud cost and operational investigations",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  const authEnabled = process.env.NEXT_PUBLIC_AUTH_MODE === "supabase";
  const content = (
    <>
      <nav className="site">
        <Link href="/">Home</Link>
        <Link href="/dashboard">Dashboard</Link>
        <Link href="/investigations">Investigations</Link>
        {authEnabled ? <AuthControls /> : null}
      </nav>
      {children}
    </>
  );

  return (
    <html lang="en">
      <body>
        {content}
      </body>
    </html>
  );
}
