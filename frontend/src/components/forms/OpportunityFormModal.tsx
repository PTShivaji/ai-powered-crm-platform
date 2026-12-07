import { useEffect, useState } from "react";
import { useCustomerOptions, useUserOptions } from "../../hooks/useLookups";
import { getErrorMessage } from "../../services/api";
import { opportunityService } from "../../services/crm";
import type { Opportunity, OpportunityInput, OpportunityStage } from "../../types";
import { emptyToNull, STAGES } from "../../utils/format";
import { Button } from "../ui/Button";
import { Field, FormError, Select } from "../ui/Form";
import { Modal } from "../ui/Modal";

interface Props {
  open: boolean;
  opportunity: Opportunity | null;
  defaultCustomerId?: number;
  onClose: () => void;
  onSaved: (o: Opportunity) => void;
}

const EMPTY = { title: "", customer_id: "", owner_id: "", stage: "new", value: "0", expected_close_date: "", notes: "" };

export function OpportunityFormModal({ open, opportunity, defaultCustomerId, onClose, onSaved }: Props) {
  const [form, setForm] = useState(EMPTY);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const users = useUserOptions(open);
  const customers = useCustomerOptions(open);

  useEffect(() => {
    if (!open) return;
    setError(null);
    setForm(
      opportunity
        ? {
            title: opportunity.title,
            customer_id: String(opportunity.customer_id),
            owner_id: opportunity.owner_id ? String(opportunity.owner_id) : "",
            stage: opportunity.stage,
            value: String(Number(opportunity.value)),
            expected_close_date: opportunity.expected_close_date ?? "",
            notes: opportunity.notes ?? "",
          }
        : { ...EMPTY, customer_id: defaultCustomerId ? String(defaultCustomerId) : "" },
    );
  }, [open, opportunity, defaultCustomerId]);

  const set = (k: keyof typeof EMPTY) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
    setForm((f) => ({ ...f, [k]: e.target.value }));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    const payload: OpportunityInput = {
      title: form.title.trim(),
      customer_id: Number(form.customer_id),
      owner_id: form.owner_id ? Number(form.owner_id) : null,
      stage: form.stage as OpportunityStage,
      value: form.value || "0",
      expected_close_date: form.expected_close_date || null,
      notes: emptyToNull(form.notes),
    };
    try {
      const saved = opportunity
        ? await opportunityService.update(opportunity.id, payload)
        : await opportunityService.create(payload);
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
      title={opportunity ? "Edit opportunity" : "New opportunity"}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button type="submit" form="opp-form" loading={saving}>
            {opportunity ? "Save changes" : "Create opportunity"}
          </Button>
        </>
      }
    >
      <form id="opp-form" onSubmit={submit}>
        <FormError message={error} />
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Field label="Title" required className="sm:col-span-2">
            <input className="input" required maxLength={160} value={form.title} onChange={set("title")} />
          </Field>
          <Field label="Customer" required>
            <Select options={customers} placeholder="Select a customer" required value={form.customer_id} onChange={set("customer_id")} />
          </Field>
          <Field label="Salesperson">
            <Select options={users} placeholder="Unassigned" value={form.owner_id} onChange={set("owner_id")} />
          </Field>
          <Field label="Stage" required>
            <Select options={STAGES} value={form.stage} onChange={set("stage")} />
          </Field>
          <Field label="Deal value (USD)" required>
            <input className="input" type="number" required min={0} step="0.01" value={form.value} onChange={set("value")} />
          </Field>
          <Field label="Expected closing date">
            <input className="input" type="date" value={form.expected_close_date} onChange={set("expected_close_date")} />
          </Field>
          <Field label="Notes" className="sm:col-span-2">
            <textarea className="input min-h-20" maxLength={5000} value={form.notes} onChange={set("notes")} />
          </Field>
        </div>
      </form>
    </Modal>
  );
}
