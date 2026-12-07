import { CalendarDays, Pencil, Plus, Trash2, User } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { OpportunityFormModal } from "../components/forms/OpportunityFormModal";
import { Button } from "../components/ui/Button";
import { ConfirmDialog } from "../components/ui/ConfirmDialog";
import { ErrorAlert, Spinner } from "../components/ui/Feedback";
import { Select } from "../components/ui/Form";
import { FilterBar, PageHeader, SearchInput, StatCard } from "../components/ui/Layout";
import { useAsync, useDebounced } from "../hooks/useAsync";
import { useAuth } from "../hooks/useAuth";
import { useUserOptions } from "../hooks/useLookups";
import { useToast } from "../hooks/useToast";
import { getErrorMessage } from "../services/api";
import { opportunityService } from "../services/crm";
import type { Opportunity, OpportunityStage } from "../types";
import { formatCompactCurrency, formatCurrency, formatDate, labelize, STAGES } from "../utils/format";

const STAGE_ACCENT: Record<OpportunityStage, string> = {
  new: "border-t-slate-400",
  qualified: "border-t-teal-500",
  proposal: "border-t-amber-500",
  negotiation: "border-t-violet-500",
  won: "border-t-emerald-600",
  lost: "border-t-red-500",
};

export default function PipelinePage() {
  const toast = useToast();
  const { canManage } = useAuth();
  const users = useUserOptions();
  const [search, setSearch] = useState("");
  const [owner, setOwner] = useState("");
  const debouncedSearch = useDebounced(search);

  const opps = useAsync(() => opportunityService.list({ search: debouncedSearch, owner_id: owner }), [debouncedSearch, owner]);
  const summary = useAsync(() => opportunityService.summary(), []);

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Opportunity | null>(null);
  const [toDelete, setToDelete] = useState<Opportunity | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [dragOver, setDragOver] = useState<OpportunityStage | null>(null);
  const [movingId, setMovingId] = useState<number | null>(null);

  async function moveTo(opp: Opportunity, stage: OpportunityStage) {
    if (opp.stage === stage) return;
    setMovingId(opp.id);
    try {
      const updated = await opportunityService.update(opp.id, { stage });
      opps.setData((list) => list?.map((o) => (o.id === updated.id ? updated : o)) ?? null);
      toast.success(`"${updated.title}" moved to ${labelize(stage)}`);
      void summary.reload();
    } catch (e) {
      toast.error(getErrorMessage(e));
    } finally {
      setMovingId(null);
    }
  }

  async function confirmDelete() {
    if (!toDelete) return;
    setDeleting(true);
    try {
      await opportunityService.remove(toDelete.id);
      toast.success("Opportunity deleted");
      setToDelete(null);
      void opps.reload();
      void summary.reload();
    } catch (e) {
      toast.error(getErrorMessage(e));
    } finally {
      setDeleting(false);
    }
  }

  const s = summary.data;
  const byStage = (stage: OpportunityStage) => (opps.data ?? []).filter((o) => o.stage === stage);

  return (
    <>
      <PageHeader
        title="Sales Pipeline"
        subtitle="Drag deals between stages or use the stage menu on each card"
        actions={
          <Button
            icon={<Plus className="h-4 w-4" />}
            onClick={() => {
              setEditing(null);
              setFormOpen(true);
            }}
          >
            New opportunity
          </Button>
        }
      />

      {summary.error ? (
        <div className="mb-4">
          <ErrorAlert message={summary.error} onRetry={summary.reload} />
        </div>
      ) : (
        s && (
          <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-4">
            <StatCard label="Open deals" value={s.open_count} hint={`${formatCurrency(s.open_value)} total`} />
            <StatCard label="Weighted forecast" value={formatCurrency(s.weighted_forecast)} hint="Value × stage probability" />
            <StatCard label="Won" value={formatCurrency(s.won_value)} />
            <StatCard label="Lost" value={formatCurrency(s.lost_value)} />
          </div>
        )
      )}

      <div className="card mb-4">
        <FilterBar>
          <SearchInput value={search} onChange={setSearch} placeholder="Search deal or customer" />
          <Select className="sm:w-48" options={users} placeholder="All salespeople" value={owner} onChange={(e) => setOwner(e.target.value)} aria-label="Filter by salesperson" />
        </FilterBar>
      </div>

      {opps.error ? (
        <ErrorAlert message={opps.error} onRetry={opps.reload} />
      ) : opps.loading && !opps.data ? (
        <Spinner />
      ) : (
        <div className="-mx-4 overflow-x-auto px-4 pb-2 sm:mx-0 sm:px-0">
          <div className="grid min-w-[1100px] grid-cols-6 gap-3">
            {STAGES.map((stage) => {
              const items = byStage(stage);
              const total = items.reduce((sum, o) => sum + Number(o.value), 0);
              return (
                <div
                  key={stage}
                  onDragOver={(e) => {
                    e.preventDefault();
                    setDragOver(stage);
                  }}
                  onDragLeave={() => setDragOver((d) => (d === stage ? null : d))}
                  onDrop={(e) => {
                    e.preventDefault();
                    setDragOver(null);
                    const id = Number(e.dataTransfer.getData("text/plain"));
                    const opp = opps.data?.find((o) => o.id === id);
                    if (opp) void moveTo(opp, stage);
                  }}
                  className={`flex min-h-64 flex-col rounded-lg border border-t-4 border-slate-200 bg-slate-100/70 ${STAGE_ACCENT[stage]} ${
                    dragOver === stage ? "ring-2 ring-brand-600/40" : ""
                  }`}
                >
                  <div className="px-3 py-2.5">
                    <div className="flex items-center justify-between">
                      <h3 className="text-sm font-semibold text-slate-800">{labelize(stage)}</h3>
                      <span className="rounded-full bg-white px-2 py-0.5 text-xs font-medium text-slate-600">{items.length}</span>
                    </div>
                    <p className="text-xs text-slate-500 tabular-nums">{formatCompactCurrency(total)}</p>
                  </div>
                  <div className="flex flex-1 flex-col gap-2 px-2 pb-2">
                    {items.length === 0 && <p className="px-1 py-4 text-center text-xs text-slate-400">No deals</p>}
                    {items.map((o) => (
                      <article
                        key={o.id}
                        draggable
                        onDragStart={(e) => e.dataTransfer.setData("text/plain", String(o.id))}
                        className={`cursor-grab rounded-md border border-slate-200 bg-white p-3 shadow-xs active:cursor-grabbing ${
                          movingId === o.id ? "opacity-50" : ""
                        }`}
                      >
                        <p className="text-sm leading-snug font-medium text-slate-900">{o.title}</p>
                        {o.customer && (
                          <Link to={`/customers/${o.customer.id}`} className="mt-0.5 block truncate text-xs text-brand-600 hover:underline">
                            {o.customer.company ?? o.customer.name}
                          </Link>
                        )}
                        <p className="mt-2 text-base font-semibold text-slate-900 tabular-nums">{formatCurrency(o.value)}</p>
                        <div className="mt-1 space-y-0.5 text-xs text-slate-500">
                          <p className="flex items-center gap-1">
                            <CalendarDays className="h-3 w-3" />
                            {o.closed_at ? `Closed ${formatDate(o.closed_at)}` : `Close ${formatDate(o.expected_close_date)}`}
                          </p>
                          <p className="flex items-center gap-1">
                            <User className="h-3 w-3" />
                            {o.owner?.full_name ?? "Unassigned"}
                          </p>
                        </div>
                        <div className="mt-2 flex items-center gap-1">
                          <Select
                            className="min-w-0 flex-1 py-1 text-xs"
                            aria-label={`Stage of ${o.title}`}
                            options={STAGES}
                            value={o.stage}
                            disabled={movingId === o.id}
                            onChange={(e) => moveTo(o, e.target.value as OpportunityStage)}
                          />
                          <Button
                            size="sm"
                            variant="ghost"
                            aria-label={`Edit ${o.title}`}
                            icon={<Pencil className="h-3.5 w-3.5" />}
                            onClick={() => {
                              setEditing(o);
                              setFormOpen(true);
                            }}
                          />
                          {canManage && (
                            <Button size="sm" variant="ghost" aria-label={`Delete ${o.title}`} icon={<Trash2 className="h-3.5 w-3.5 text-red-600" />} onClick={() => setToDelete(o)} />
                          )}
                        </div>
                      </article>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      <OpportunityFormModal
        open={formOpen}
        opportunity={editing}
        onClose={() => setFormOpen(false)}
        onSaved={(o) => {
          setFormOpen(false);
          toast.success(editing ? `Updated "${o.title}"` : `Created "${o.title}"`);
          void opps.reload();
          void summary.reload();
        }}
      />
      <ConfirmDialog
        open={!!toDelete}
        title="Delete opportunity"
        message={
          <>
            Delete <strong>{toDelete?.title}</strong>? This cannot be undone.
          </>
        }
        loading={deleting}
        onConfirm={confirmDelete}
        onCancel={() => setToDelete(null)}
      />
    </>
  );
}
