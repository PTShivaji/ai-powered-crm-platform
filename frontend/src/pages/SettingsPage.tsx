import { CheckCircle2, Database, PlugZap, ShieldCheck, Sparkles, XCircle } from "lucide-react";
import { useState } from "react";
import { Button } from "../components/ui/Button";
import { Badge } from "../components/ui/Badge";
import { ErrorAlert, Spinner } from "../components/ui/Feedback";
import { PageHeader, Table } from "../components/ui/Layout";
import { useAsync } from "../hooks/useAsync";
import { useAuth } from "../hooks/useAuth";
import { aiService } from "../services/ai";
import { api, getErrorMessage } from "../services/api";
import { userService } from "../services/crm";
import type { AIVerifyResult } from "../types";
import { formatDate, labelize } from "../utils/format";

const PERMISSIONS = [
  { action: "View and edit customers, leads, deals, activities", admin: true, manager: true, rep: true },
  { action: "Convert leads and use AI assistant", admin: true, manager: true, rep: true },
  { action: "Delete customers, leads and opportunities", admin: true, manager: true, rep: false },
  { action: "Upload / remove FAQ documents", admin: true, manager: true, rep: false },
];

function Check({ ok }: { ok: boolean }) {
  return ok ? <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-label="Allowed" /> : <XCircle className="h-4 w-4 text-slate-300" aria-label="Not allowed" />;
}

export default function SettingsPage() {
  const { user } = useAuth();
  const health = useAsync(() => api.get<{ status: string; database: string; ai_mode: string }>("/health").then((r) => r.data), []);
  const ai = useAsync(() => aiService.status(), []);
  const users = useAsync(() => userService.list(), []);

  return (
    <>
      <PageHeader title="Settings" subtitle="Profile, team, permissions and system status" />
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <section className="card p-4">
          <h2 className="mb-3 text-sm font-semibold text-slate-900">Your profile</h2>
          <dl className="space-y-2 text-sm">
            <div>
              <dt className="text-xs text-slate-500">Name</dt>
              <dd className="font-medium text-slate-800">{user?.full_name}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Email</dt>
              <dd className="text-slate-800">{user?.email}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Role</dt>
              <dd>{user && <Badge value={user.role} tone="blue" />}</dd>
            </div>
          </dl>
        </section>

        <section className="card p-4 lg:col-span-2">
          <h2 className="mb-3 text-sm font-semibold text-slate-900">System status</h2>
          {health.error && <ErrorAlert message={health.error} onRetry={health.reload} />}
          {health.loading && !health.data && <Spinner />}
          {health.data && (
            <ul className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-3">
              <li className="flex items-center gap-2 rounded-md border border-slate-200 p-3">
                <ShieldCheck className="h-5 w-5 text-emerald-600" />
                <div>
                  <p className="font-medium text-slate-800">API</p>
                  <p className="text-xs text-slate-500">{health.data.status === "ok" ? "Operational" : health.data.status}</p>
                </div>
              </li>
              <li className="flex items-center gap-2 rounded-md border border-slate-200 p-3">
                <Database className="h-5 w-5 text-emerald-600" />
                <div>
                  <p className="font-medium text-slate-800">Database</p>
                  <p className="text-xs text-slate-500">{health.data.database === "ok" ? "Connected" : health.data.database}</p>
                </div>
              </li>
              <li className="flex items-center gap-2 rounded-md border border-slate-200 p-3">
                <Sparkles className={`h-5 w-5 ${ai.data?.mode === "live" ? "text-brand-600" : "text-amber-600"}`} />
                <div>
                  <p className="font-medium text-slate-800">AI</p>
                  <p className="text-xs text-slate-500">
                    {ai.data ? (ai.data.mode === "live" ? `Live · ${ai.data.model}` : "Demo mode (no API key)") : "—"}
                  </p>
                </div>
              </li>
            </ul>
          )}
          {user && user.role !== "sales_rep" && <AIConnectionTest />}
        </section>

        <section className="card lg:col-span-2">
          <h2 className="border-b border-slate-200 px-4 py-3 text-sm font-semibold text-slate-900">Team</h2>
          {users.error ? (
            <div className="p-4">
              <ErrorAlert message={users.error} onRetry={users.reload} />
            </div>
          ) : !users.data ? (
            <Spinner />
          ) : (
            <Table head={["Name", "Email", "Role", "Since"]}>
              {users.data.map((u) => (
                <tr key={u.id}>
                  <td className="px-4 py-2.5 font-medium text-slate-800">{u.full_name}</td>
                  <td className="px-4 py-2.5 text-slate-600">{u.email}</td>
                  <td className="px-4 py-2.5">{labelize(u.role)}</td>
                  <td className="px-4 py-2.5 whitespace-nowrap text-slate-500">{formatDate(u.created_at)}</td>
                </tr>
              ))}
            </Table>
          )}
        </section>

        <section className="card">
          <h2 className="border-b border-slate-200 px-4 py-3 text-sm font-semibold text-slate-900">Role permissions</h2>
          <Table head={["Action", "Admin", "Mgr", "Rep"]}>
            {PERMISSIONS.map((p) => (
              <tr key={p.action}>
                <td className="px-4 py-2.5 text-xs text-slate-700">{p.action}</td>
                <td className="px-4 py-2.5">
                  <Check ok={p.admin} />
                </td>
                <td className="px-4 py-2.5">
                  <Check ok={p.manager} />
                </td>
                <td className="px-4 py-2.5">
                  <Check ok={p.rep} />
                </td>
              </tr>
            ))}
          </Table>
        </section>
      </div>
    </>
  );
}

/** Manager/admin check that sends one real request to the AI provider (POST /api/ai/verify). */
function AIConnectionTest() {
  const [result, setResult] = useState<AIVerifyResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function test() {
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      setResult(await aiService.verify());
    } catch (e) {
      setError(getErrorMessage(e));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mt-4 flex flex-wrap items-start gap-3 border-t border-slate-200 pt-4 text-sm">
      <Button variant="secondary" size="sm" loading={loading} icon={<PlugZap className="h-4 w-4" />} onClick={test}>
        Test AI connection
      </Button>
      {error && <p className="text-red-700">{error}</p>}
      {result &&
        (result.connected ? (
          <p className="flex items-center gap-1.5 text-emerald-700" role="status">
            <CheckCircle2 className="h-4 w-4" /> Connected to Anthropic · {result.model_display_name ?? result.model} ({result.model}) ·{" "}
            {result.latency_ms} ms
          </p>
        ) : (
          <p className="flex items-center gap-1.5 text-red-700" role="status">
            <XCircle className="h-4 w-4" /> Not connected · {result.error}
          </p>
        ))}
    </div>
  );
}
