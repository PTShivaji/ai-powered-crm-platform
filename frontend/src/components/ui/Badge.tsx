import { labelize } from "../../utils/format";

type Tone = "gray" | "blue" | "green" | "amber" | "red" | "violet" | "teal";

const TONES: Record<Tone, string> = {
  gray: "bg-slate-100 text-slate-700 ring-slate-200",
  blue: "bg-blue-50 text-blue-700 ring-blue-200",
  green: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  amber: "bg-amber-50 text-amber-800 ring-amber-200",
  red: "bg-red-50 text-red-700 ring-red-200",
  violet: "bg-violet-50 text-violet-700 ring-violet-200",
  teal: "bg-teal-50 text-teal-700 ring-teal-200",
};

const STATUS_TONES: Record<string, Tone> = {
  // customers
  active: "green",
  prospect: "blue",
  inactive: "gray",
  churned: "red",
  // leads
  new: "blue",
  contacted: "violet",
  qualified: "teal",
  unqualified: "gray",
  converted: "green",
  // opportunity stages
  proposal: "amber",
  negotiation: "violet",
  won: "green",
  lost: "red",
  // activities
  pending: "amber",
  in_progress: "blue",
  completed: "green",
  cancelled: "gray",
  // priorities
  low: "gray",
  medium: "amber",
  high: "red",
};

export function Badge({ value, tone }: { value: string; tone?: Tone }) {
  const t = tone ?? STATUS_TONES[value] ?? "gray";
  return (
    <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap ring-1 ring-inset ${TONES[t]}`}>
      {labelize(value)}
    </span>
  );
}
