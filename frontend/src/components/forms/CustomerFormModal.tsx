import { useEffect, useState } from "react";
import { useUserOptions } from "../../hooks/useLookups";
import { getErrorMessage } from "../../services/api";
import { customerService } from "../../services/crm";
import type { Customer, CustomerInput, CustomerStatus } from "../../types";
import { CUSTOMER_STATUSES, emptyToNull } from "../../utils/format";
import { Button } from "../ui/Button";
import { Field, FormError, Select } from "../ui/Form";
import { Modal } from "../ui/Modal";

interface Props {
  open: boolean;
  customer: Customer | null;
  onClose: () => void;
  onSaved: (c: Customer) => void;
}

const EMPTY = { name: "", email: "", phone: "", company: "", industry: "", location: "", status: "active", owner_id: "" };

export function CustomerFormModal({ open, customer, onClose, onSaved }: Props) {
  const [form, setForm] = useState(EMPTY);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const users = useUserOptions(open);

  useEffect(() => {
    if (!open) return;
    setError(null);
    setForm(
      customer
        ? {
            name: customer.name,
            email: customer.email,
            phone: customer.phone ?? "",
            company: customer.company ?? "",
            industry: customer.industry ?? "",
            location: customer.location ?? "",
            status: customer.status,
            owner_id: customer.owner_id ? String(customer.owner_id) : "",
          }
        : EMPTY,
    );
  }, [open, customer]);

  const set = (k: keyof typeof EMPTY) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm((f) => ({ ...f, [k]: e.target.value }));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    const payload: CustomerInput = {
      name: form.name.trim(),
      email: form.email.trim(),
      phone: emptyToNull(form.phone),
      company: emptyToNull(form.company),
      industry: emptyToNull(form.industry),
      location: emptyToNull(form.location),
      status: form.status as CustomerStatus,
      owner_id: form.owner_id ? Number(form.owner_id) : null,
    };
    try {
      const saved = customer ? await customerService.update(customer.id, payload) : await customerService.create(payload);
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
      title={customer ? "Edit customer" : "Add customer"}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button type="submit" form="customer-form" loading={saving}>
            {customer ? "Save changes" : "Create customer"}
          </Button>
        </>
      }
    >
      <form id="customer-form" onSubmit={submit}>
        <FormError message={error} />
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Field label="Full name" required>
            <input className="input" required maxLength={120} value={form.name} onChange={set("name")} />
          </Field>
          <Field label="Email" required>
            <input className="input" type="email" required value={form.email} onChange={set("email")} />
          </Field>
          <Field label="Phone">
            <input className="input" type="tel" maxLength={40} value={form.phone} onChange={set("phone")} />
          </Field>
          <Field label="Company">
            <input className="input" maxLength={160} value={form.company} onChange={set("company")} />
          </Field>
          <Field label="Industry">
            <input className="input" maxLength={80} value={form.industry} onChange={set("industry")} />
          </Field>
          <Field label="Location">
            <input className="input" maxLength={120} value={form.location} onChange={set("location")} />
          </Field>
          <Field label="Status" required>
            <Select options={CUSTOMER_STATUSES} value={form.status} onChange={set("status")} />
          </Field>
          <Field label="Account owner">
            <Select options={users} placeholder="Unassigned" value={form.owner_id} onChange={set("owner_id")} />
          </Field>
        </div>
      </form>
    </Modal>
  );
}
