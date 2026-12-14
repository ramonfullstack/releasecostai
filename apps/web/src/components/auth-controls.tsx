"use client";

import { signIn, signOut, useSession } from "next-auth/react";

export function AuthControls() {
  const { data: session, status } = useSession();

  if (status === "loading") return <span aria-live="polite">Checking session…</span>;
  if (session?.user) {
    return (
      <span className="auth-controls">
        <span>{session.user.email ?? session.user.name ?? "Signed in"}</span>
        <button type="button" onClick={() => signOut({ callbackUrl: "/" })}>
          Sign out
        </button>
      </span>
    );
  }

  return (
    <button type="button" onClick={() => signIn("oidc", { callbackUrl: "/dashboard" })}>
      Sign in
    </button>
  );
}
