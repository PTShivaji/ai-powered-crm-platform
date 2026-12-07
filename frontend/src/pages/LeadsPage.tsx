import { ArrowRightCircle, Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { ConvertLeadModal } from "../components/forms/ConvertLeadModal";
import { LeadFormModal } from "../components/forms/LeadFormModal";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { ConfirmDialog } from "../components/ui/ConfirmDialog";
import { EmptyState, ErrorAlert, Spinner } from "../components/ui/Feedback";
import { Select } from "../components/ui/Form";
import { FilterBar, PageHeader, SearchInput, Table } from "../components/ui/Layout";
import { useAsync, useDebounced } from "../hooks/useAsync";
import { useAuth } from "../hooks/useAuth";
import { useUserOptions } from "../hooks/useLookups";
import { useToast } from "../hooks/useToast";
import { getErrorMessage } from "../services/api";
import { leadService } from "../services/crm";
import type { Lead, LeadStatus } from "../types";
import { formatCurrency, formatDate, LEAD_SOURCES, LEAD_STATUSES, labelize } from "../utils/format";

const EDITABLE_STATUSES = LEAD_STATUSES.filter((s) => s !== "converted");

export default function LeadsPage() {
  const { canManage } = useAuth();
  const toast = useToast();
  const users = useUserOptions();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [source, setSource] = useState("");
  const [assignee, setAssignee] = useState("");
  const debouncedSearch = useDebounced(search);

  const { data: leads, loading, error, reload, setData } = useAsync(
    () => leadService.list({ search: debouncedSearch, status, source, assigned_to_id: assignee }),
    [debouncedSearch, status, source, assignee],
  );

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Lead | null>(null);
  const [converting, setConverting] = useState<Lead | null>(null);
  const [toDelete, setToDelete] = useState<Lead | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [updatingId, setUpdatingId] = useState<number | null>(null);

  async function quickUpdate(lead: Lead, patch: { status?: LeadStatus; assigned_to_id?: number | null }) {
    setUpdatingId(lead.id);
    try {
      const updated = await leadService.update(lead.id, patch);
      setData((list) => list?.map((l) => (l.id === updated.id ? updated : l)) ?? null);
      toast.success(`Updated ${updated.name}`);
    } catch (e) {
      toast.error(getErrorMessage(e));
    } finally {
      setUpdatingId(null);
    }
  }

  async function confirmDelete() {
    if (!toDelete) return;
    setDeleting(true);
    try {
      await leadService.remove(toDelete.id);
      toast.success(`Deleted lead ${toDelete.name}`);
      setToDelete(null);
      void reload();
    } catch (e) {
      toast.error(getErrorMessage(e));
    } finally {
      setDeleting(false);
    }
  }

  const filtersActive = !!(search || status || source || assignee);

  return (
    <>
      <PageHeader
        title="Leads"
        subtitle="Capture, qualify, assign and convert leads"
        actions={
          <Button
            icon={<Plus className="h-4 w-4" />}
            onClick={() => {
              setEditing(null);
              setFormOpen(true);
            }}
          >
            New lead
          </Button>
        }
      />

      <div className="card">
        <FilterBar>
          <SearchInput value={search} onChange={setSearch} placeholder="Search name, email or company" />
          <Select className="sm:w-40" options={LEAD_STATUSES} placeholder="All statuses" value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Filter by status" />
          <Select className="sm:w-44" options={LEAD_SOURCES} placeholder="All sources" value={source} onChange={(e) => setSource(e.target.value)} aria-label="Filter by source" />
          <Select className="sm:w-44" options={users} placeholder="All salespeople" value={assignee} onChange={(e) => setAssignee(e.target.value)} aria-label="Filter by salesperson" />
        </FilterBar>

        {error ? (
          <div className="p-4">
            <ErrorAlert message={error} onRetry={reload} />
          </div>
        ) : loading && !leads ? (
          <Spinner />
        ) : !leads?.length ? (
          <EmptyState
            title={filtersActive ? "No leads match your filters" : "No leads yet"}
            description={filtersActive ? "Try a different search or clear the filters." : "Create a lead to start building your pipeline."}
          />
        ) : (
          <Table head={["Lead", "Company / source", "Est. value", "Salesperson", "Status", "Created", ""]}>
            {leads.map((l) => {
              const converted = l.status === "converted";
              return (
                <tr key={l.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3">
                    <p className="font-medium text-slate-900">
                      {l.name} <span className="text-xs font-normal text-slate-400 tabular-nums">#{l.id}</span>
                    </p>
                    <p className="text-xs text-slate-500">{l.email}</p>
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap">
                    <p className="text-slate-700">{l.company ?? "—"}</p>
                    <p className="text-xs text-slate-500">{labelize(l.source)}</p>
                  </td>
                  <td className="px-4 py-3 text-right whitespace-nowrap text-slate-900 tabular-nums">{formatCurrency(l.estimated_value)}</td>
                  <td className="px-4 py-3">
                    <Select
                      className="min-w-36 py-1 text-xs"
                      aria-label={`Assign ${l.name}`}
                      options={users}
                      placeholder="Unassigned"
                      value={l.assigned_to_id ?? ""}
                      disabled={converted || updatingId === l.id}
                      onChange={(e) => quickUpdate(l, { assigned_to_id: e.target.value ? Number(e.target.value) : null })}
                    />
                  </td>
                  <td className="px-4 py-3">
                    {converted ? (
                      <div>
                        <Badge value="converted" />
                        {l.converted_customer && (
                          <Link to={`/customers/${l.converted_customer.id}`} className="mt-1 block text-xs text-brand-600 hover:underline">
                            View customer
                          </Link>
                        )}
                      </div>
                    ) : (
                      <Select
                        className="min-w-32 py-1 text-xs"
                        aria-label={`Status of ${l.name}`}
                        options={EDITABLE_STATUSES}
                        value={l.status}
                        disabled={updatingId === l.id}
                        onChange={(e) => quickUpdate(l, { status: e.target.value as LeadStatus })}
                      />
                    )}
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap text-slate-500">{formatDate(l.created_at)}</td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-1">
                      {!converted && l.status !== "unqualified" && (
                        <Button size="sm" variant="secondary" icon={<ArrowRightCircle className="h-3.5 w-3.5" />} onClick={() => setConverting(l)}>
                          Convert
                        </Button>
                      )}
                      <Button
                        size="sm"
                        variant="ghost"
                        aria-label={`Edit ${l.name}`}
                        icon={<Pencil className="h-3.5 w-3.5" />}
                        onClick={() => {
                          setEditing(l);
                          setFormOpen(true);
                        }}
                      />
                      {canManage && (
                        <Button size="sm" variant="ghost" aria-label={`Delete ${l.name}`} icon={<Trash2 className="h-3.5 w-3.5 text-red-600" />} onClick={() => setToDelete(l)} />
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </Table>
        )}
        {leads && leads.length > 0 && <p className="border-t border-slate-200 px-4 py-2 text-xs text-slate-500">{leads.length} leads</p>}
      </div>

      <LeadFormModal
        open={formOpen}
        lead={editing}
        onClose={() => setFormOpen(false)}
        onSaved={(l) => {
          setFormOpen(false);
          toast.success(editing ? `Updated ${l.name}` : `Created lead ${l.name}`);
          void reload();
        }}
      />
      <ConvertLeadModal
        lead={converting}
        onClose={() => setConverting(null)}
        onConverted={(r) => {
          setConverting(null);
          toast.success(
            `${r.lead.name} converted${r.customer_created ? " to a new customer" : " and linked to an existing customer"}${
              r.opportunity ? " with a new opportunity" : ""
            }`,
          );
          void reload();
        }}
      />
      <ConfirmDialog
        open={!!toDelete}
        title="Delete lead"
        message={
          <>
            Delete lead <strong>{toDelete?.name}</strong>? This cannot be undone.
          </>
        }
        loading={deleting}
        onConfirm={confirmDelete}
        onCancel={() => setToDelete(null)}
      />
    </>
  );
}
