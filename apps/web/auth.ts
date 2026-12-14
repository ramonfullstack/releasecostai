import NextAuth from "next-auth";

const issuer = process.env.AUTH_OIDC_ISSUER;
const clientId = process.env.AUTH_OIDC_ID;
const clientSecret = process.env.AUTH_OIDC_SECRET;
const scope = process.env.AUTH_OIDC_SCOPE ?? "openid profile email";
const audience = process.env.AUTH_OIDC_AUDIENCE;

export const { handlers, auth, signIn, signOut } = NextAuth({
  trustHost: true,
  session: { strategy: "jwt", maxAge: 60 * 60 },
  providers: [
    {
      id: "oidc",
      name: "OpenID Connect",
      type: "oidc",
      issuer: issuer ?? "https://issuer-not-configured.invalid",
      clientId: clientId ?? "not-configured",
      clientSecret: clientSecret ?? "not-configured",
      checks: ["pkce", "state", "nonce"],
      authorization: {
        params: { scope, ...(audience ? { audience } : {}) },
      },
    },
  ],
  callbacks: {
    async jwt({ token, account }) {
      if (account) {
        token.apiAccessToken = account.access_token;
        token.apiAccessTokenExpiresAt = account.expires_at;
      }
      return token;
    },
    async session({ session }) {
      return session;
    },
  },
});
