import { AuthForm } from "../../components/auth-form";

export default function LoginPage() {
  return (
    <main>
      <span className="badge">ACCOUNT</span>
      <h1>Sign in to ReleaseCost AI</h1>
      <p>Your account and workspace are secured by Supabase Auth.</p>
      <AuthForm />
    </main>
  );
}
