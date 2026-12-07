import { Bar, BarChart, CartesianGrid, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatCompactCurrency, formatCurrency, labelize } from "../../utils/format";

// Single-series charts use categorical slot 1 (validated reference palette).
const SERIES_1 = "#257de0";
const GRID = "#e2e8f0";
const AXIS_TEXT = "#64748b";

interface TooltipRow {
  label: string;
  value: string;
}

function ChartTooltip({ title, rows }: { title: string; rows: TooltipRow[] }) {
  return (
    <div className="rounded-md border border-slate-200 bg-white px-3 py-2 text-xs shadow-md">
      <p className="mb-1 font-medium text-slate-900">{title}</p>
      {rows.map((r) => (
        <p key={r.label} className="flex justify-between gap-4 text-slate-600">
          <span>{r.label}</span>
          <span className="font-medium text-slate-900 tabular-nums">{r.value}</span>
        </p>
      ))}
    </div>
  );
}

export interface MonthlyPoint {
  label: string;
  won_value: number;
  won_count: number;
  lost_count: number;
}

export function MonthlySalesChart({ data }: { data: MonthlyPoint[] }) {
  return (
    <ResponsiveContainer width="100%" height={260}>
      <BarChart data={data} margin={{ top: 16, right: 8, left: 0, bottom: 0 }}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="label" tickLine={false} axisLine={{ stroke: GRID }} tick={{ fill: AXIS_TEXT, fontSize: 12 }} />
        <YAxis
          tickFormatter={(v: number) => formatCompactCurrency(v)}
          tickLine={false}
          axisLine={false}
          width={56}
          tick={{ fill: AXIS_TEXT, fontSize: 12 }}
        />
        <Tooltip
          cursor={{ fill: "#f1f5f9" }}
          content={({ active, payload }) => {
            if (!active || !payload?.length) return null;
            const p = payload[0].payload as MonthlyPoint;
            return (
              <ChartTooltip
                title={p.label}
                rows={[
                  { label: "Won revenue", value: formatCurrency(p.won_value) },
                  { label: "Deals won", value: String(p.won_count) },
                  { label: "Deals lost", value: String(p.lost_count) },
                ]}
              />
            );
          }}
        />
        <Bar dataKey="won_value" name="Won revenue" fill={SERIES_1} radius={[4, 4, 0, 0]} maxBarSize={40} isAnimationActive={false} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function LeadStatusChart({ data }: { data: { status: string; count: number }[] }) {
  const rows = data.map((d) => ({ ...d, label: labelize(d.status) }));
  return (
    <ResponsiveContainer width="100%" height={240}>
      <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 32, left: 8, bottom: 4 }} barCategoryGap={8}>
        <XAxis type="number" hide allowDecimals={false} />
        <YAxis
          type="category"
          dataKey="label"
          width={84}
          tickLine={false}
          axisLine={false}
          tick={{ fill: AXIS_TEXT, fontSize: 12 }}
        />
        <Tooltip
          cursor={{ fill: "#f1f5f9" }}
          content={({ active, payload }) => {
            if (!active || !payload?.length) return null;
            const p = payload[0].payload as { label: string; count: number };
            return <ChartTooltip title={p.label} rows={[{ label: "Leads", value: String(p.count) }]} />;
          }}
        />
        <Bar dataKey="count" fill={SERIES_1} radius={[0, 4, 4, 0]} maxBarSize={22} isAnimationActive={false}>
          <LabelList dataKey="count" position="right" fill="#334155" fontSize={12} />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
