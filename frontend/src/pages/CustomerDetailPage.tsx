import { ArrowLeft, Bot, Mail, MapPin, Pencil, Phone, Plus, Sparkles, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ActivityFormModal } from "../components/forms/ActivityFormModal";
import { CustomerFormModal } from "../components/forms/CustomerFormModal";
import { OpportunityFormModal } from "../components/forms/OpportunityFormModal";
import { AIResult } from "../components/AIResult";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { ConfirmDialog } from "../components/ui/ConfirmDialog";
import { EmptyState, ErrorAlert, Spinner } from "../components/ui/Feedback";
import { StatCard } from "../components/ui/Layout";
import { useAsync } from "../hooks/useAsync";
import { useAuth } from "../hooks/useAuth";
import { useToast } from "../hooks/useToast";
import { aiService } from "../services/ai";
import { getErrorMessage } from "../services/api";
import { activityService, customerService, opportunityService } from "../services/crm";
import type { CustomerSummaryResult } from "../types";
import { formatCurrency, formatDate } from "../utils/format";

export default function CustomerDetailPage() {
  const id = Number(useParams().id);
  const navigate = useNavigate();
  const toast = useToast();
  const { canManage } = useAuth();

  const customer = useAsync(() => customerService.get(id), [id]);
  const opportunities = useAsync(() => opportunityService.list({ customer_id: id }), [id]);
  const activities = useAsync(() => activityService.list({ customer_id: id }), [id]);

  const [editOpen, setEditOpen] = useState(false);
  const [oppOpen, setOppOpen] = useState(false);
  const [actOpen, setActOpen] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const [summary, setSummary] = useState<CustomerSummaryResult | null>(null);
  const [summaryLoading, setSummaryLoading] = useState(false);
  const [summaryError, setSummaryError] = useState<string | null>(null);

  async function generateSummary() {
    setSummaryLoading(true);
    setSummaryError(null);
    try {
      setSummary(await aiService.customerSummary(id));
    } catch (e) {
      setSummaryError(getErrorMessage(e));
    } finally {
      setSummaryLoading(false);
    }
  }

  async function doDelete() {
    setDeleting(true);
    try {
      await customerService.remove(id);
      toast.success("Customer deleted");
      navigate("/customers");
    } catch (e) {
      toast.error(getErrorMessage(e));
      setDeleting(false);
    }
  }

  if (customer.loading && !customer.data) return <Spinner />;
  if (customer.error) return <ErrorAlert message={customer.error} onRetry={customer.reload} />;
  const c = customer.data;
  if (!c) return null;

  const refreshAll = () => {
    void customer.reload();
    void opportunities.reload();
    void activities.reload();
  };

  return (
    <>
      <Link to="/customers" className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-700">
        <ArrowLeft className="h-4 w-4" /> Customers
      </Link>

      <div className="card mb-4 p-5">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-xl font-semibold text-slate-900">{c.name}</h1>
              <Badge value={c.status} />
            </div>
            <p className="mt-0.5 text-sm text-slate-600">
              {[c.company, c.industry].filter(Boolean).join(" · ") || "No company details"}
            </p>
            <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm text-slate-600">
              <span className="inline-flex items-center gap-1.5">
                <Mail className="h-4 w-4 text-slate-400" />
                {c.email}
              </span>
              {c.phone && (
                <span className="inline-flex items-center gap-1.5">
                  <Phone className="h-4 w-4 text-slate-400" />
                  {c.phone}
                </span>
              )}
              {c.location && (
                <span className="inline-flex items-center gap-1.5">
                  <MapPin className="h-4 w-4 text-slate-400" />
                  {c.location}
                </span>
              )}
            </div>
            <p className="mt-2 text-xs text-slate-500">
              Customer #{c.id} · Owner: {c.owner?.full_name ?? "Unassigned"} · Created {formatDate(c.created_at)}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" icon={<Bot className="h-4 w-4" />} onClick={() => navigate(`/assistant?customer=${c.id}`)}>
              Ask AI
            </Button>
            <Button variant="secondary" icon={<Pencil className="h-4 w-4" />} onClick={() => setEditOpen(true)}>
              Edit
            </Button>
            {canManage && (
              <Button variant="secondary" icon={<Trash2 className="h-4 w-4 text-red-600" />} onClick={() => setConfirmDelete(true)}>
                Delete
              </Button>
            )}
          </div>
        </div>
      </div>

      <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-4">
        <StatCard label="Opportunities" value={c.opportunity_count} />
        <StatCard label="Open pipeline" value={formatCurrency(c.open_pipeline_value)} />
        <StatCard label="Won revenue" value={formatCurrency(c.won_value)} />
        <StatCard label="Open activities" value={c.open_activity_count} />
      </div>

      <section className="card mb-4 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Sparkles className="h-4 w-4 text-brand-600" /> AI customer summary
          </h2>
          <Button size="sm" variant="secondary" loading={summaryLoading} onClick={generateSummary}>
            {summary ? "Regenerate" : "Generate summary"}
          </Button>
        </div>
        <div className="mt-3">
          {summaryError && <ErrorAlert message={summaryError} />}
          {summary && <AIResult text={summary.summary} mode={summary.mode} fallbackReason={summary.fallback_reason} />}
          {!summary && !summaryError && !summaryLoading && (
            <p className="text-sm text-slate-500">Generate a concise profile summary from this customer's deals and interaction history.</p>
          )}
        </div>
      </section>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section className="card">
          <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-900">Opportunities</h2>
            <Button size="sm" variant="secondary" icon={<Plus className="h-3.5 w-3.5" />} onClick={() => setOppOpen(true)}>
              Add
            </Button>
          </div>
          {opportunities.error ? (
            <div className="p-4">
              <ErrorAlert message={opportunities.error} onRetry={opportunities.reload} />
            </div>
          ) : opportunities.loading && !opportunities.data ? (
            <Spinner />
          ) : !opportunities.data?.length ? (
            <EmptyState title="No opportunities" />
          ) : (
            <ul className="divide-y divide-slate-100">
              {opportunities.data.map((o) => (
                <li key={o.id} className="flex items-center gap-3 px-4 py-3 text-sm">
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-medium text-slate-800">{o.title}</p>
                    <p className="text-xs text-slate-500">Expected close {formatDate(o.expected_close_date)}</p>
                  </div>
                  <span className="font-medium text-slate-900 tabular-nums">{formatCurrency(o.value)}</span>
                  <Badge value={o.stage} />
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="card">
          <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-900">Interaction history</h2>
            <Button size="sm" variant="secondary" icon={<Plus className="h-3.5 w-3.5" />} onClick={() => setActOpen(true)}>
              Log activity
            </Button>
          </div>
          {activities.error ? (
            <div className="p-4">
              <ErrorAlert message={activities.error} onRetry={activities.reload} />
            </div>
          ) : activities.loading && !activities.data ? (
            <Spinner />
          ) : !activities.data?.length ? (
            <EmptyState title="No activities" />
          ) : (
            <ul className="divide-y divide-slate-100">
              {activities.data.map((a) => (
                <li key={a.id} className="px-4 py-3 text-sm">
                  <div className="flex items-center gap-2">
                    <Badge value={a.type} tone="gray" />
                    <span className="min-w-0 flex-1 truncate font-medium text-slate-800">{a.title}</span>
                    {a.is_overdue && <Badge value="overdue" tone="red" />}
                    <Badge value={a.status} />
                  </div>
                  {a.description && <p className="mt-1 text-xs text-slate-500">{a.description}</p>}
                  <p className="mt-1 text-xs text-slate-400">Due {formatDate(a.due_date)}</p>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <CustomerFormModal
        open={editOpen}
        customer={c}
        onClose={() => setEditOpen(false)}
        onSaved={() => {
          setEditOpen(false);
          toast.success("Customer updated");
          refreshAll();
        }}
      />
      <OpportunityFormModal
        open={oppOpen}
        opportunity={null}
        defaultCustomerId={c.id}
        onClose={() => setOppOpen(false)}
        onSaved={() => {
          setOppOpen(false);
          toast.success("Opportunity created");
          refreshAll();
        }}
      />
      <ActivityFormModal
        open={actOpen}
        activity={null}
        defaultCustomerId={c.id}
        onClose={() => setActOpen(false)}
        onSaved={() => {
          setActOpen(false);
          toast.success("Activity logged");
          refreshAll();
        }}
      />
      <ConfirmDialog
        open={confirmDelete}
        title="Delete customer"
        message={
          <>
            Delete <strong>{c.name}</strong> and all related opportunities and activities? This cannot be undone.
          </>
        }
        loading={deleting}
        onConfirm={doDelete}
        onCancel={() => setConfirmDelete(false)}
      />
    </>
  );
}
