import { Cloud } from "lucide-react";
import { useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { Button } from "../components/ui/Button";
import { Field, FormError } from "../components/ui/Form";
import { useAuth } from "../hooks/useAuth";
import { getErrorMessage } from "../services/api";

const DEMO_ACCOUNTS = [
  { email: "admin@nimbuscrm.dev", role: "Admin" },
  { email: "manager@nimbuscrm.dev", role: "Manager" },
  { email: "rep@nimbuscrm.dev", role: "Sales rep" },
];

export default function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("admin@nimbuscrm.dev");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (user) return <Navigate to="/" replace />;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await login(email, password);
      const from = (location.state as { from?: string } | null)?.from ?? "/";
      navigate(from, { replace: true });
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-full items-center justify-center bg-slate-100 px-4 py-12">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex flex-col items-center">
          <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-lg bg-brand-600">
            <Cloud className="h-6 w-6 text-white" />
          </div>
          <h1 className="text-xl font-semibold text-slate-900">Sign in to Nimbus CRM</h1>
          <p className="mt-1 text-sm text-slate-500">AI-powered customer relationship management</p>
        </div>
        <form onSubmit={submit} className="card space-y-4 p-6">
          <FormError message={error} />
          <Field label="Email">
            <input className="input" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </Field>
          <Field label="Password">
            <input
              className="input"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </Field>
          <Button type="submit" className="w-full" loading={loading}>
            Sign in
          </Button>
        </form>
        <div className="mt-4 rounded-md border border-slate-200 bg-white p-4 text-xs text-slate-600">
          <p className="mb-2 font-medium text-slate-700">Demo accounts (password: Password123!)</p>
          <ul className="space-y-1">
            {DEMO_ACCOUNTS.map((a) => (
              <li key={a.email}>
                <button type="button" className="text-brand-600 hover:underline" onClick={() => setEmail(a.email)}>
                  {a.email}
                </button>{" "}
                · {a.role}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
