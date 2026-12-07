import { BookOpen, Bot, FileText, FlaskConical, ListChecks, Mail, MessageSquare, Send, Sparkles, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { AIResult } from "../components/AIResult";
import { Button } from "../components/ui/Button";
import { ConfirmDialog } from "../components/ui/ConfirmDialog";
import { EmptyState, ErrorAlert, Spinner } from "../components/ui/Feedback";
import { Field, Select } from "../components/ui/Form";
import { PageHeader } from "../components/ui/Layout";
import { useAsync } from "../hooks/useAsync";
import { useAuth } from "../hooks/useAuth";
import { useCustomerOptions } from "../hooks/useLookups";
import { useToast } from "../hooks/useToast";
import { aiService, faqService } from "../services/ai";
import { getErrorMessage } from "../services/api";
import type { AIMode, AssistantTask, FaqDocument, FaqQueryResult, FollowUpEmailResult } from "../types";
import { formatDate } from "../utils/format";

type Tab = "assistant" | "email" | "faq";

interface ChatTurn {
  role: "user" | "assistant";
  text: string;
  mode?: AIMode;
  fallbackReason?: string | null;
}

function ModeBanner() {
  const { data } = useAsync(() => aiService.status(), []);
  if (!data) return null;
  return data.mode === "live" ? (
    <div className="mb-4 flex items-center gap-2 rounded-md border border-blue-200 bg-blue-50 px-4 py-2.5 text-sm text-blue-800">
      <Sparkles className="h-4 w-4" /> Live AI enabled · model <code className="font-mono text-xs">{data.model}</code>
      {data.fallback_to_demo && <span className="text-blue-700/80">· labeled demo fallback if the provider is unavailable</span>}
    </div>
  ) : (
    <div className="mb-4 flex items-start gap-2 rounded-md border border-amber-200 bg-amber-50 px-4 py-2.5 text-sm text-amber-900">
      <FlaskConical className="mt-0.5 h-4 w-4 shrink-0" />
      <span>
        <strong>Demo mode.</strong> No LLM API key is configured on the server, so responses are deterministic and rule-based, built from
        real CRM data. Set <code className="font-mono text-xs">ANTHROPIC_API_KEY</code> in <code className="font-mono text-xs">backend/.env</code> to enable live AI.
      </span>
    </div>
  );
}

function CustomerAssistant({ initialCustomer }: { initialCustomer: string }) {
  const customers = useCustomerOptions();
  const [customerId, setCustomerId] = useState(initialCustomer);
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [busy, setBusy] = useState<AssistantTask | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function run(task: AssistantTask, q = "") {
    const label =
      task === "next_actions" ? "Suggest next actions" : task === "interaction_summary" ? "Summarize interaction history" : q;
    setBusy(task);
    setError(null);
    setTurns((t) => [...t, { role: "user", text: label }]);
    try {
      const res = await aiService.assistant({ question: q, customer_id: customerId ? Number(customerId) : null, task });
      setTurns((t) => [...t, { role: "assistant", text: res.answer, mode: res.mode, fallbackReason: res.fallback_reason }]);
      if (task === "question") setQuestion("");
    } catch (e) {
      setTurns((t) => t.slice(0, -1));
      setError(getErrorMessage(e));
    } finally {
      setBusy(null);
    }
  }

  async function summarize() {
    if (!customerId) return;
    setBusy("interaction_summary");
    setError(null);
    setTurns((t) => [...t, { role: "user", text: "Summarize this customer's profile" }]);
    try {
      const res = await aiService.customerSummary(Number(customerId));
      setTurns((t) => [...t, { role: "assistant", text: res.summary, mode: res.mode, fallbackReason: res.fallback_reason }]);
    } catch (e) {
      setTurns((t) => t.slice(0, -1));
      setError(getErrorMessage(e));
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      <div className="card space-y-4 p-4">
        <Field label="Customer" hint="Leave empty to ask about the overall CRM">
          <Select
            options={customers}
            placeholder="All customers (CRM overview)"
            value={customerId}
            onChange={(e) => {
              setCustomerId(e.target.value);
              setTurns([]);
              setError(null);
            }}
          />
        </Field>
        <div className="space-y-2">
          <p className="text-xs font-medium tracking-wide text-slate-500 uppercase">Quick actions</p>
          <Button variant="secondary" className="w-full justify-start" disabled={!customerId || !!busy} icon={<Sparkles className="h-4 w-4" />} onClick={summarize}>
            Summarize profile
          </Button>
          <Button variant="secondary" className="w-full justify-start" disabled={!customerId || !!busy} icon={<ListChecks className="h-4 w-4" />} onClick={() => run("next_actions")}>
            Suggest next actions
          </Button>
          <Button
            variant="secondary"
            className="w-full justify-start"
            disabled={!customerId || !!busy}
            icon={<MessageSquare className="h-4 w-4" />}
            onClick={() => run("interaction_summary")}
          >
            Summarize interactions
          </Button>
          {!customerId && <p className="text-xs text-slate-500">Select a customer to enable quick actions.</p>}
        </div>
        <p className="border-t border-slate-200 pt-3 text-xs text-slate-500">
          Privacy: email addresses and phone numbers are never sent to the AI provider.
        </p>
      </div>

      <div className="card flex min-h-[28rem] flex-col lg:col-span-2">
        <div className="flex-1 space-y-4 overflow-y-auto p-4">
          {turns.length === 0 && !busy && (
            <EmptyState title="Ask about your customers" description='Try "What deals are open?" or "What should I do next?"' />
          )}
          {turns.map((t, i) =>
            t.role === "user" ? (
              <div key={i} className="flex justify-end">
                <p className="max-w-[85%] rounded-lg bg-brand-600 px-3 py-2 text-sm text-white">{t.text}</p>
              </div>
            ) : (
              <div key={i} className="max-w-[95%]">
                <AIResult text={t.text} mode={t.mode ?? "demo"} fallbackReason={t.fallbackReason} />
              </div>
            ),
          )}
          {busy && <Spinner label="Thinking..." />}
          {error && <ErrorAlert message={error} />}
        </div>
        <form
          className="flex gap-2 border-t border-slate-200 p-3"
          onSubmit={(e) => {
            e.preventDefault();
            if (question.trim()) void run("question", question.trim());
          }}
        >
          <input
            className="input"
            placeholder={customerId ? "Ask a question about this customer..." : "Ask about the CRM..."}
            value={question}
            maxLength={2000}
            onChange={(e) => setQuestion(e.target.value)}
            aria-label="Question"
          />
          <Button type="submit" disabled={!question.trim() || !!busy} icon={<Send className="h-4 w-4" />}>
            Ask
          </Button>
        </form>
      </div>
    </div>
  );
}

function EmailGenerator({ initialCustomer }: { initialCustomer: string }) {
  const customers = useCustomerOptions();
  const [customerId, setCustomerId] = useState(initialCustomer);
  const [purpose, setPurpose] = useState("Follow up on our recent conversation and agree next steps");
  const [tone, setTone] = useState("formal");
  const [context, setContext] = useState("");
  const [result, setResult] = useState<FollowUpEmailResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function generate(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      setResult(
        await aiService.followUpEmail({
          customer_id: Number(customerId),
          purpose,
          tone,
          additional_context: context.trim() || undefined,
        }),
      );
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      <form onSubmit={generate} className="card space-y-4 p-4">
        <Field label="Customer" required>
          <Select options={customers} placeholder="Select a customer" required value={customerId} onChange={(e) => setCustomerId(e.target.value)} />
        </Field>
        <Field label="Purpose" required>
          <input className="input" required maxLength={300} value={purpose} onChange={(e) => setPurpose(e.target.value)} />
        </Field>
        <Field label="Tone">
          <Select options={["formal", "friendly", "concise"]} value={tone} onChange={(e) => setTone(e.target.value)} />
        </Field>
        <Field label="Additional context" hint="Optional notes for the AI (max 1000 characters)">
          <textarea className="input min-h-24" maxLength={1000} value={context} onChange={(e) => setContext(e.target.value)} />
        </Field>
        <Button type="submit" loading={loading} disabled={!customerId} icon={<Mail className="h-4 w-4" />}>
          Generate email
        </Button>
      </form>
      <div className="card p-4">
        <h2 className="mb-3 text-sm font-semibold text-slate-900">Draft</h2>
        {error && <ErrorAlert message={error} />}
        {loading && <Spinner label="Drafting email..." />}
        {!loading && result && <AIResult title={`Subject: ${result.subject}`} text={result.body} mode={result.mode} fallbackReason={result.fallback_reason} />}
        {!loading && !result && !error && <EmptyState title="No draft yet" description="Choose a customer and generate a follow-up email." />}
      </div>
    </div>
  );
}

function FaqAssistant() {
  const { canManage } = useAuth();
  const toast = useToast();
  const docs = useAsync(() => faqService.list(), []);
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<FaqQueryResult | null>(null);
  const [asked, setAsked] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [toDelete, setToDelete] = useState<FaqDocument | null>(null);
  const [deleting, setDeleting] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  async function ask(e: React.FormEvent) {
    e.preventDefault();
    if (question.trim().length < 2) return;
    setLoading(true);
    setError(null);
    try {
      setResult(await aiService.faqQuery(question.trim()));
      setAsked(question.trim());
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  async function upload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setUploading(true);
    try {
      const doc = await faqService.upload(file);
      toast.success(`Uploaded "${doc.title}" (${doc.chunk_count} passages indexed)`);
      void docs.reload();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setUploading(false);
    }
  }

  async function confirmDelete() {
    if (!toDelete) return;
    setDeleting(true);
    try {
      await faqService.remove(toDelete.id);
      toast.success("Document removed");
      setToDelete(null);
      void docs.reload();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setDeleting(false);
    }
  }

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      <div className="space-y-4 lg:col-span-2">
        <form onSubmit={ask} className="card flex gap-2 p-3">
          <input
            className="input"
            placeholder="e.g. What are your support hours?"
            value={question}
            maxLength={1000}
            onChange={(e) => setQuestion(e.target.value)}
            aria-label="FAQ question"
          />
          <Button type="submit" loading={loading} disabled={question.trim().length < 2} icon={<Send className="h-4 w-4" />}>
            Ask
          </Button>
        </form>
        <div className="card p-4">
          {error && <ErrorAlert message={error} />}
          {loading && <Spinner label="Searching knowledge base..." />}
          {!loading && !result && !error && (
            <EmptyState title="Ask the FAQ assistant" description="Answers are grounded in the uploaded FAQ documents, with source references." />
          )}
          {!loading && result && (
            <div className="space-y-4">
              <p className="text-sm text-slate-500">
                Question: <span className="font-medium text-slate-800">{asked}</span>
              </p>
              {result.found ? (
                <AIResult text={result.answer} mode={result.mode} fallbackReason={result.fallback_reason} />
              ) : (
                <div className="rounded-md border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700">{result.answer}</div>
              )}
              {result.sources.length > 0 && (
                <div>
                  <p className="mb-2 text-xs font-medium tracking-wide text-slate-500 uppercase">Sources</p>
                  <ol className="space-y-2">
                    {result.sources.map((s, i) => (
                      <li key={`${s.document_id}-${s.chunk_index}`} className="rounded-md border border-slate-200 p-3 text-sm">
                        <p className="flex items-center gap-1.5 font-medium text-slate-800">
                          <span className="text-brand-600">[{i + 1}]</span> {s.document_title}
                          <span className="ml-auto text-xs font-normal text-slate-400">passage {s.chunk_index + 1} · score {s.score.toFixed(2)}</span>
                        </p>
                        <p className="mt-1 text-xs whitespace-pre-wrap text-slate-600">{s.excerpt}</p>
                      </li>
                    ))}
                  </ol>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      <div className="card self-start">
        <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <BookOpen className="h-4 w-4" /> Knowledge base
          </h2>
          {canManage && (
            <>
              <input ref={fileRef} type="file" accept=".txt,.md,.markdown" className="hidden" onChange={upload} />
              <Button size="sm" variant="secondary" loading={uploading} icon={<Upload className="h-3.5 w-3.5" />} onClick={() => fileRef.current?.click()}>
                Upload
              </Button>
            </>
          )}
        </div>
        {docs.error ? (
          <div className="p-4">
            <ErrorAlert message={docs.error} onRetry={docs.reload} />
          </div>
        ) : docs.loading && !docs.data ? (
          <Spinner />
        ) : !docs.data?.length ? (
          <EmptyState title="No FAQ documents" description={canManage ? "Upload a .txt or .md file." : "Ask a manager to upload FAQ documents."} />
        ) : (
          <ul className="divide-y divide-slate-100">
            {docs.data.map((d) => (
              <li key={d.id} className="flex items-start gap-2 px-4 py-3 text-sm">
                <FileText className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
                <div className="min-w-0 flex-1">
                  <p className="truncate font-medium text-slate-800">{d.title}</p>
                  <p className="text-xs text-slate-500">
                    {d.chunk_count} passages · {formatDate(d.created_at)}
                  </p>
                </div>
                {canManage && (
                  <Button size="sm" variant="ghost" aria-label={`Delete ${d.title}`} icon={<Trash2 className="h-3.5 w-3.5 text-red-600" />} onClick={() => setToDelete(d)} />
                )}
              </li>
            ))}
          </ul>
        )}
        {canManage && <p className="border-t border-slate-200 px-4 py-2 text-xs text-slate-500">Plain text or Markdown, UTF-8, up to 1 MB.</p>}
      </div>

      <ConfirmDialog
        open={!!toDelete}
        title="Remove FAQ document"
        message={
          <>
            Remove <strong>{toDelete?.title}</strong> from the knowledge base?
          </>
        }
        confirmLabel="Remove"
        loading={deleting}
        onConfirm={confirmDelete}
        onCancel={() => setToDelete(null)}
      />
    </div>
  );
}

const TABS: { id: Tab; label: string; icon: typeof Bot }[] = [
  { id: "assistant", label: "Customer assistant", icon: Bot },
  { id: "email", label: "Follow-up email", icon: Mail },
  { id: "faq", label: "FAQ assistant", icon: BookOpen },
];

export default function AIAssistantPage() {
  const [params] = useSearchParams();
  const initialCustomer = params.get("customer") ?? "";
  const [tab, setTab] = useState<Tab>("assistant");

  return (
    <>
      <PageHeader title="AI Assistant" subtitle="Customer insights, follow-up emails and FAQ answers" />
      <ModeBanner />
      <div className="mb-4 flex gap-1 overflow-x-auto border-b border-slate-200" role="tablist">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            role="tab"
            aria-selected={tab === id}
            onClick={() => setTab(id)}
            className={`-mb-px flex items-center gap-1.5 border-b-2 px-3 py-2 text-sm font-medium whitespace-nowrap ${
              tab === id ? "border-brand-600 text-brand-700" : "border-transparent text-slate-500 hover:text-slate-700"
            }`}
          >
            <Icon className="h-4 w-4" />
            {label}
          </button>
        ))}
      </div>
      {tab === "assistant" && <CustomerAssistant initialCustomer={initialCustomer} />}
      {tab === "email" && <EmailGenerator initialCustomer={initialCustomer} />}
      {tab === "faq" && <FaqAssistant />}
    </>
  );
}
