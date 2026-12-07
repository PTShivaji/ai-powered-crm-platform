import { CheckCircle2, Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ActivityFormModal } from "../components/forms/ActivityFormModal";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { ConfirmDialog } from "../components/ui/ConfirmDialog";
import { EmptyState, ErrorAlert, Spinner } from "../components/ui/Feedback";
import { Select } from "../components/ui/Form";
import { FilterBar, PageHeader, SearchInput, Table } from "../components/ui/Layout";
import { useAsync, useDebounced } from "../hooks/useAsync";
import { useToast } from "../hooks/useToast";
import { getErrorMessage } from "../services/api";
import { activityService } from "../services/crm";
import type { Activity } from "../types";
import { ACTIVITY_STATUSES, ACTIVITY_TYPES, formatDateTime, PRIORITIES } from "../utils/format";

export default function ActivitiesPage() {
  const toast = useToast();
  const [params] = useSearchParams();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [type, setType] = useState("");
  const [priority, setPriority] = useState("");
  const [overdue, setOverdue] = useState(params.get("overdue") === "1");
  const debouncedSearch = useDebounced(search);

  const { data: activities, loading, error, reload, setData } = useAsync(
    () => activityService.list({ search: debouncedSearch, status, type, priority, overdue }),
    [debouncedSearch, status, type, priority, overdue],
  );

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Activity | null>(null);
  const [toDelete, setToDelete] = useState<Activity | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [completingId, setCompletingId] = useState<number | null>(null);

  async function complete(a: Activity) {
    setCompletingId(a.id);
    try {
      const updated = await activityService.update(a.id, { status: "completed" });
      setData((list) => list?.map((x) => (x.id === updated.id ? updated : x)) ?? null);
      toast.success(`Completed "${updated.title}"`);
    } catch (e) {
      toast.error(getErrorMessage(e));
    } finally {
      setCompletingId(null);
    }
  }

  async function confirmDelete() {
    if (!toDelete) return;
    setDeleting(true);
    try {
      await activityService.remove(toDelete.id);
      toast.success("Activity deleted");
      setToDelete(null);
      void reload();
    } catch (e) {
      toast.error(getErrorMessage(e));
    } finally {
      setDeleting(false);
    }
  }

  const filtersActive = !!(search || status || type || priority || overdue);

  return (
    <>
      <PageHeader
        title="Activities & Follow-ups"
        subtitle="Calls, meetings, emails, tasks and reminders"
        actions={
          <Button
            icon={<Plus className="h-4 w-4" />}
            onClick={() => {
              setEditing(null);
              setFormOpen(true);
            }}
          >
            New activity
          </Button>
        }
      />

      <div className="card">
        <FilterBar>
          <SearchInput value={search} onChange={setSearch} placeholder="Search activities" />
          <Select className="sm:w-36" options={ACTIVITY_TYPES} placeholder="All types" value={type} onChange={(e) => setType(e.target.value)} aria-label="Filter by type" />
          <Select className="sm:w-40" options={ACTIVITY_STATUSES} placeholder="All statuses" value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Filter by status" />
          <Select className="sm:w-36" options={PRIORITIES} placeholder="All priorities" value={priority} onChange={(e) => setPriority(e.target.value)} aria-label="Filter by priority" />
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input type="checkbox" checked={overdue} onChange={(e) => setOverdue(e.target.checked)} className="h-4 w-4 rounded border-slate-300" />
            Overdue only
          </label>
        </FilterBar>

        {error ? (
          <div className="p-4">
            <ErrorAlert message={error} onRetry={reload} />
          </div>
        ) : loading && !activities ? (
          <Spinner />
        ) : !activities?.length ? (
          <EmptyState
            title={filtersActive ? "No activities match your filters" : "No activities yet"}
            description={filtersActive ? "Try adjusting the filters." : "Log a call, meeting or follow-up task."}
          />
        ) : (
          <Table head={["Activity", "Type", "Customer", "Due", "Priority", "Status", "Owner", ""]}>
            {activities.map((a) => (
              <tr key={a.id} className="hover:bg-slate-50">
                <td className="max-w-xs px-4 py-3">
                  <p className="font-medium text-slate-900">{a.title}</p>
                  {a.description && <p className="truncate text-xs text-slate-500">{a.description}</p>}
                </td>
                <td className="px-4 py-3">
                  <Badge value={a.type} tone="gray" />
                </td>
                <td className="px-4 py-3 whitespace-nowrap">
                  {a.customer ? (
                    <Link to={`/customers/${a.customer.id}`} className="text-slate-700 hover:text-brand-600">
                      {a.customer.name}
                    </Link>
                  ) : (
                    <span className="text-slate-400">Internal</span>
                  )}
                </td>
                <td className={`px-4 py-3 whitespace-nowrap ${a.is_overdue ? "font-medium text-red-700" : "text-slate-700"}`}>
                  {formatDateTime(a.due_date)}
                  {a.is_overdue && <span className="block text-xs">Overdue</span>}
                </td>
                <td className="px-4 py-3">
                  <Badge value={a.priority} />
                </td>
                <td className="px-4 py-3">
                  <Badge value={a.status} />
                </td>
                <td className="px-4 py-3 whitespace-nowrap text-slate-600">{a.owner?.full_name ?? "—"}</td>
                <td className="px-4 py-3">
                  <div className="flex justify-end gap-1">
                    {a.status !== "completed" && a.status !== "cancelled" && (
                      <Button
                        size="sm"
                        variant="secondary"
                        loading={completingId === a.id}
                        icon={<CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />}
                        onClick={() => complete(a)}
                      >
                        Done
                      </Button>
                    )}
                    <Button
                      size="sm"
                      variant="ghost"
                      aria-label={`Edit ${a.title}`}
                      icon={<Pencil className="h-3.5 w-3.5" />}
                      onClick={() => {
                        setEditing(a);
                        setFormOpen(true);
                      }}
                    />
                    <Button size="sm" variant="ghost" aria-label={`Delete ${a.title}`} icon={<Trash2 className="h-3.5 w-3.5 text-red-600" />} onClick={() => setToDelete(a)} />
                  </div>
                </td>
              </tr>
            ))}
          </Table>
        )}
      </div>

      <ActivityFormModal
        open={formOpen}
        activity={editing}
        onClose={() => setFormOpen(false)}
        onSaved={(a) => {
          setFormOpen(false);
          toast.success(editing ? `Updated "${a.title}"` : `Created "${a.title}"`);
          void reload();
        }}
      />
      <ConfirmDialog
        open={!!toDelete}
        title="Delete activity"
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
