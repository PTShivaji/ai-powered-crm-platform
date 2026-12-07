import { useEffect, useState } from "react";
import { useUserOptions } from "../../hooks/useLookups";
import { getErrorMessage } from "../../services/api";
import { leadService } from "../../services/crm";
import type { Lead, LeadInput, LeadSource, LeadStatus } from "../../types";
import { emptyToNull, LEAD_SOURCES, LEAD_STATUSES } from "../../utils/format";
import { Button } from "../ui/Button";
import { Field, FormError, Select } from "../ui/Form";
import { Modal } from "../ui/Modal";

interface Props {
  open: boolean;
  lead: Lead | null;
  onClose: () => void;
  onSaved: (l: Lead) => void;
}

const EMPTY = {
  name: "",
  company: "",
  email: "",
  phone: "",
  source: "website",
  status: "new",
  estimated_value: "0",
  assigned_to_id: "",
};

export function LeadFormModal({ open, lead, onClose, onSaved }: Props) {
  const [form, setForm] = useState(EMPTY);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const users = useUserOptions(open);

  useEffect(() => {
    if (!open) return;
    setError(null);
    setForm(
      lead
        ? {
            name: lead.name,
            company: lead.company ?? "",
            email: lead.email,
            phone: lead.phone ?? "",
            source: lead.source,
            status: lead.status,
            estimated_value: String(Number(lead.estimated_value)),
            assigned_to_id: lead.assigned_to_id ? String(lead.assigned_to_id) : "",
          }
        : EMPTY,
    );
  }, [open, lead]);

  const set = (k: keyof typeof EMPTY) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm((f) => ({ ...f, [k]: e.target.value }));

  // "converted" is only reachable through the Convert action.
  const statusOptions = lead?.status === "converted" ? LEAD_STATUSES : LEAD_STATUSES.filter((s) => s !== "converted");

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    const payload: LeadInput = {
      name: form.name.trim(),
      company: emptyToNull(form.company),
      email: form.email.trim(),
      phone: emptyToNull(form.phone),
      source: form.source as LeadSource,
      status: form.status as LeadStatus,
      estimated_value: form.estimated_value || "0",
      assigned_to_id: form.assigned_to_id ? Number(form.assigned_to_id) : null,
    };
    try {
      const saved = lead ? await leadService.update(lead.id, payload) : await leadService.create(payload);
      onSaved(saved);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open={open}
      title={lead ? "Edit lead" : "New lead"}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button type="submit" form="lead-form" loading={saving}>
            {lead ? "Save changes" : "Create lead"}
          </Button>
        </>
      }
    >
      <form id="lead-form" onSubmit={submit}>
        <FormError message={error} />
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Field label="Lead name" required>
            <input className="input" required maxLength={120} value={form.name} onChange={set("name")} />
          </Field>
          <Field label="Company">
            <input className="input" maxLength={160} value={form.company} onChange={set("company")} />
          </Field>
          <Field label="Email" required>
            <input className="input" type="email" required value={form.email} onChange={set("email")} />
          </Field>
          <Field label="Phone">
            <input className="input" type="tel" maxLength={40} value={form.phone} onChange={set("phone")} />
          </Field>
          <Field label="Source" required>
            <Select options={LEAD_SOURCES} value={form.source} onChange={set("source")} />
          </Field>
          <Field label="Status" required>
            <Select options={statusOptions} value={form.status} onChange={set("status")} disabled={lead?.status === "converted"} />
          </Field>
          <Field label="Estimated deal value (USD)">
            <input className="input" type="number" min={0} step="0.01" value={form.estimated_value} onChange={set("estimated_value")} />
          </Field>
          <Field label="Assigned salesperson">
            <Select options={users} placeholder="Unassigned" value={form.assigned_to_id} onChange={set("assigned_to_id")} />
          </Field>
        </div>
      </form>
    </Modal>
  );
}
