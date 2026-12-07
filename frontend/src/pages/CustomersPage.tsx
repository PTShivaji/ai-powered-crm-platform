import { Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { CustomerFormModal } from "../components/forms/CustomerFormModal";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { ConfirmDialog } from "../components/ui/ConfirmDialog";
import { EmptyState, ErrorAlert, Spinner } from "../components/ui/Feedback";
import { Select } from "../components/ui/Form";
import { FilterBar, PageHeader, SearchInput, Table } from "../components/ui/Layout";
import { useAsync, useDebounced } from "../hooks/useAsync";
import { useAuth } from "../hooks/useAuth";
import { useToast } from "../hooks/useToast";
import { getErrorMessage } from "../services/api";
import { customerService } from "../services/crm";
import type { Customer } from "../types";
import { CUSTOMER_STATUSES, formatDate } from "../utils/format";

export default function CustomersPage() {
  const { canManage } = useAuth();
  const toast = useToast();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [industry, setIndustry] = useState("");
  const [sort, setSort] = useState("created_desc");
  const debouncedSearch = useDebounced(search);

  const { data: customers, loading, error, reload } = useAsync(
    () => customerService.list({ search: debouncedSearch, status, industry, sort }),
    [debouncedSearch, status, industry, sort],
  );
  const { data: industries } = useAsync(() => customerService.industries(), []);

  const [editing, setEditing] = useState<Customer | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [toDelete, setToDelete] = useState<Customer | null>(null);
  const [deleting, setDeleting] = useState(false);

  async function confirmDelete() {
    if (!toDelete) return;
    setDeleting(true);
    try {
      await customerService.remove(toDelete.id);
      toast.success(`Deleted ${toDelete.name}`);
      setToDelete(null);
      void reload();
    } catch (e) {
      toast.error(getErrorMessage(e));
    } finally {
      setDeleting(false);
    }
  }

  const filtersActive = !!(search || status || industry);

  return (
    <>
      <PageHeader
        title="Customers"
        subtitle="Manage customer accounts and contact details"
        actions={
          <Button
            icon={<Plus className="h-4 w-4" />}
            onClick={() => {
              setEditing(null);
              setFormOpen(true);
            }}
          >
            Add customer
          </Button>
        }
      />

      <div className="card">
        <FilterBar>
          <SearchInput value={search} onChange={setSearch} placeholder="Search name, email or company" />
          <Select className="sm:w-40" options={CUSTOMER_STATUSES} placeholder="All statuses" value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Filter by status" />
          <Select className="sm:w-44" options={industries ?? []} placeholder="All industries" value={industry} onChange={(e) => setIndustry(e.target.value)} aria-label="Filter by industry" />
          <Select
            className="sm:ml-auto sm:w-44"
            aria-label="Sort"
            value={sort}
            onChange={(e) => setSort(e.target.value)}
            options={[
              { value: "created_desc", label: "Newest first" },
              { value: "created_asc", label: "Oldest first" },
              { value: "name_asc", label: "Name A–Z" },
              { value: "name_desc", label: "Name Z–A" },
            ]}
          />
        </FilterBar>

        {error ? (
          <div className="p-4">
            <ErrorAlert message={error} onRetry={reload} />
          </div>
        ) : loading && !customers ? (
          <Spinner />
        ) : !customers?.length ? (
          <EmptyState
            title={filtersActive ? "No customers match your filters" : "No customers yet"}
            description={filtersActive ? "Try a different search or clear the filters." : "Add your first customer to get started."}
          />
        ) : (
          <Table head={["ID", "Customer", "Company", "Industry", "Location", "Phone", "Status", "Created", ""]}>
            {customers.map((c) => (
              <tr key={c.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 text-slate-500 tabular-nums">#{c.id}</td>
                <td className="px-4 py-3">
                  <Link to={`/customers/${c.id}`} className="font-medium text-slate-900 hover:text-brand-600">
                    {c.name}
                  </Link>
                  <div className="text-xs text-slate-500">{c.email}</div>
                </td>
                <td className="px-4 py-3 whitespace-nowrap text-slate-700">{c.company ?? "—"}</td>
                <td className="px-4 py-3 whitespace-nowrap text-slate-700">{c.industry ?? "—"}</td>
                <td className="px-4 py-3 whitespace-nowrap text-slate-700">{c.location ?? "—"}</td>
                <td className="px-4 py-3 whitespace-nowrap text-slate-700">{c.phone ?? "—"}</td>
                <td className="px-4 py-3">
                  <Badge value={c.status} />
                </td>
                <td className="px-4 py-3 whitespace-nowrap text-slate-500">{formatDate(c.created_at)}</td>
                <td className="px-4 py-3">
                  <div className="flex justify-end gap-1">
                    <Button
                      size="sm"
                      variant="ghost"
                      aria-label={`Edit ${c.name}`}
                      icon={<Pencil className="h-3.5 w-3.5" />}
                      onClick={() => {
                        setEditing(c);
                        setFormOpen(true);
                      }}
                    />
                    {canManage && (
                      <Button size="sm" variant="ghost" aria-label={`Delete ${c.name}`} icon={<Trash2 className="h-3.5 w-3.5 text-red-600" />} onClick={() => setToDelete(c)} />
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </Table>
        )}
        {customers && customers.length > 0 && (
          <p className="border-t border-slate-200 px-4 py-2 text-xs text-slate-500">{customers.length} customers</p>
        )}
      </div>

      <CustomerFormModal
        open={formOpen}
        customer={editing}
        onClose={() => setFormOpen(false)}
        onSaved={(c) => {
          setFormOpen(false);
          toast.success(editing ? `Updated ${c.name}` : `Created ${c.name}`);
          void reload();
        }}
      />
      <ConfirmDialog
        open={!!toDelete}
        title="Delete customer"
        message={
          <>
            Delete <strong>{toDelete?.name}</strong>? Their opportunities and activities will also be deleted. This cannot be undone.
          </>
        }
        loading={deleting}
        onConfirm={confirmDelete}
        onCancel={() => setToDelete(null)}
      />
    </>
  );
}
