import { useEffect, useState } from "react";
import { useCustomerOptions, useUserOptions } from "../../hooks/useLookups";
import { getErrorMessage } from "../../services/api";
import { activityService } from "../../services/crm";
import type { Activity, ActivityInput, ActivityPriority, ActivityStatus, ActivityType } from "../../types";
import {
  ACTIVITY_STATUSES,
  ACTIVITY_TYPES,
  emptyToNull,
  fromDateTimeLocal,
  PRIORITIES,
  toDateTimeLocal,
} from "../../utils/format";
import { Button } from "../ui/Button";
import { Field, FormError, Select } from "../ui/Form";
import { Modal } from "../ui/Modal";

interface Props {
  open: boolean;
  activity: Activity | null;
  defaultCustomerId?: number;
  onClose: () => void;
  onSaved: (a: Activity) => void;
}

const EMPTY = {
  title: "",
  description: "",
  type: "call",
  customer_id: "",
  owner_id: "",
  due_date: "",
  priority: "medium",
  status: "pending",
};

export function ActivityFormModal({ open, activity, defaultCustomerId, onClose, onSaved }: Props) {
  const [form, setForm] = useState(EMPTY);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const users = useUserOptions(open);
  const customers = useCustomerOptions(open);

  useEffect(() => {
    if (!open) return;
    setError(null);
    setForm(
      activity
        ? {
            title: activity.title,
            description: activity.description ?? "",
            type: activity.type,
            customer_id: activity.customer_id ? String(activity.customer_id) : "",
            owner_id: activity.owner_id ? String(activity.owner_id) : "",
            due_date: toDateTimeLocal(activity.due_date),
            priority: activity.priority,
            status: activity.status,
          }
        : { ...EMPTY, customer_id: defaultCustomerId ? String(defaultCustomerId) : "" },
    );
  }, [open, activity, defaultCustomerId]);

  const set = (k: keyof typeof EMPTY) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
    setForm((f) => ({ ...f, [k]: e.target.value }));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    const payload: ActivityInput = {
      title: form.title.trim(),
      description: emptyToNull(form.description),
      type: form.type as ActivityType,
      customer_id: form.customer_id ? Number(form.customer_id) : null,
      owner_id: form.owner_id ? Number(form.owner_id) : null,
      due_date: fromDateTimeLocal(form.due_date),
      priority: form.priority as ActivityPriority,
      status: form.status as ActivityStatus,
    };
    try {
      const saved = activity ? await activityService.update(activity.id, payload) : await activityService.create(payload);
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
      title={activity ? "Edit activity" : "New activity"}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button type="submit" form="activity-form" loading={saving}>
            {activity ? "Save changes" : "Create activity"}
          </Button>
        </>
      }
    >
      <form id="activity-form" onSubmit={submit}>
        <FormError message={error} />
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Field label="Title" required className="sm:col-span-2">
            <input className="input" required maxLength={160} value={form.title} onChange={set("title")} />
          </Field>
          <Field label="Type" required>
            <Select options={ACTIVITY_TYPES} value={form.type} onChange={set("type")} />
          </Field>
          <Field label="Customer">
            <Select options={customers} placeholder="None (internal)" value={form.customer_id} onChange={set("customer_id")} />
          </Field>
          <Field label="Due date">
            <input className="input" type="datetime-local" value={form.due_date} onChange={set("due_date")} />
          </Field>
          <Field label="Assigned to" hint="Defaults to you">
            <Select options={users} placeholder="Me" value={form.owner_id} onChange={set("owner_id")} />
          </Field>
          <Field label="Priority" required>
            <Select options={PRIORITIES} value={form.priority} onChange={set("priority")} />
          </Field>
          <Field label="Status" required>
            <Select options={ACTIVITY_STATUSES} value={form.status} onChange={set("status")} />
          </Field>
          <Field label="Description" className="sm:col-span-2">
            <textarea className="input min-h-20" maxLength={5000} value={form.description} onChange={set("description")} />
          </Field>
        </div>
      </form>
    </Modal>
  );
}
