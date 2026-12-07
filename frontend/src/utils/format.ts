const currencyFmt = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
const compactFmt = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  notation: "compact",
  maximumFractionDigits: 1,
});

export const formatCurrency = (v: string | number | null | undefined) => currencyFmt.format(Number(v ?? 0));
export const formatCompactCurrency = (v: string | number | null | undefined) => compactFmt.format(Number(v ?? 0));

export function formatDate(v: string | null | undefined): string {
  if (!v) return "—";
  // Date-only strings (YYYY-MM-DD) are calendar dates: don't shift them by timezone.
  const d = /^\d{4}-\d{2}-\d{2}$/.test(v) ? new Date(`${v}T00:00:00`) : new Date(v);
  return d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

export function formatDateTime(v: string | null | undefined): string {
  if (!v) return "—";
  return new Date(v).toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
}

/** "email_campaign" -> "Email campaign" */
export const labelize = (v: string) => v.charAt(0).toUpperCase() + v.slice(1).replace(/_/g, " ");

/** ISO string -> value for <input type="datetime-local"> in local time. */
export function toDateTimeLocal(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/** <input type="datetime-local"> value -> ISO string (UTC) or null. */
export const fromDateTimeLocal = (v: string): string | null => (v ? new Date(v).toISOString() : null);

export const emptyToNull = (v: string): string | null => (v.trim() === "" ? null : v.trim());

export const CUSTOMER_STATUSES = ["active", "prospect", "inactive", "churned"] as const;
export const LEAD_STATUSES = ["new", "contacted", "qualified", "unqualified", "converted"] as const;
export const LEAD_SOURCES = ["website", "referral", "cold_call", "email_campaign", "social_media", "event", "other"] as const;
export const STAGES = ["new", "qualified", "proposal", "negotiation", "won", "lost"] as const;
export const ACTIVITY_TYPES = ["call", "meeting", "email", "task", "reminder"] as const;
export const PRIORITIES = ["low", "medium", "high"] as const;
export const ACTIVITY_STATUSES = ["pending", "in_progress", "completed", "cancelled"] as const;
