import { useEffect, useState } from "react";
import { getErrorMessage } from "../../services/api";
import { leadService } from "../../services/crm";
import type { Lead, LeadConvertResult } from "../../types";
import { emptyToNull } from "../../utils/format";
import { Button } from "../ui/Button";
import { Field, FormError } from "../ui/Form";
import { Modal } from "../ui/Modal";

interface Props {
  lead: Lead | null;
  onClose: () => void;
  onConverted: (result: LeadConvertResult) => void;
}

export function ConvertLeadModal({ lead, onClose, onConverted }: Props) {
  const [createOpp, setCreateOpp] = useState(true);
  const [title, setTitle] = useState("");
  const [value, setValue] = useState("");
  const [industry, setIndustry] = useState("");
  const [location, setLocation] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!lead) return;
    setCreateOpp(true);
    setTitle(`${lead.company ?? lead.name} - New deal`);
    setValue(String(Number(lead.estimated_value)));
    setIndustry("");
    setLocation("");
    setError(null);
  }, [lead]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!lead) return;
    setSaving(true);
    setError(null);
    try {
      const result = await leadService.convert(lead.id, {
        create_opportunity: createOpp,
        opportunity_title: createOpp ? emptyToNull(title) : null,
        opportunity_value: createOpp && value ? value : null,
        industry: emptyToNull(industry),
        location: emptyToNull(location),
      });
      onConverted(result);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open={!!lead}
      title="Convert lead to customer"
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button type="submit" form="convert-form" loading={saving}>
            Convert lead
          </Button>
        </>
      }
    >
      <form id="convert-form" onSubmit={submit} className="space-y-4">
        <FormError message={error} />
        <p className="text-sm text-slate-600">
          <span className="font-medium text-slate-900">{lead?.name}</span>
          {lead?.company ? ` (${lead.company})` : ""} will become a customer record. If a customer with the same email already
          exists, the lead is linked to it instead.
        </p>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Field label="Industry">
            <input className="input" maxLength={80} value={industry} onChange={(e) => setIndustry(e.target.value)} />
          </Field>
          <Field label="Location">
            <input className="input" maxLength={120} value={location} onChange={(e) => setLocation(e.target.value)} />
          </Field>
        </div>
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input type="checkbox" checked={createOpp} onChange={(e) => setCreateOpp(e.target.checked)} className="h-4 w-4 rounded border-slate-300" />
          Also create a sales opportunity (Qualified stage)
        </label>
        {createOpp && (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Field label="Opportunity title">
              <input className="input" maxLength={160} value={title} onChange={(e) => setTitle(e.target.value)} />
            </Field>
            <Field label="Deal value (USD)">
              <input className="input" type="number" min={0} step="0.01" value={value} onChange={(e) => setValue(e.target.value)} />
            </Field>
          </div>
        )}
      </form>
    </Modal>
  );
}
