import { AlertTriangle, Briefcase, CheckCircle2, Percent, Target, TrendingUp, Users, XCircle } from "lucide-react";
import { Link } from "react-router-dom";
import { LeadStatusChart, MonthlySalesChart } from "../components/charts/Charts";
import { Badge } from "../components/ui/Badge";
import { EmptyState, ErrorAlert, Spinner } from "../components/ui/Feedback";
import { PageHeader, StatCard } from "../components/ui/Layout";
import { useAsync } from "../hooks/useAsync";
import { dashboardService } from "../services/crm";
import { formatCompactCurrency, formatCurrency, formatDate, labelize } from "../utils/format";

export default function DashboardPage() {
  const { data, loading, error, reload } = useAsync(
    () => Promise.all([dashboardService.summary(), dashboardService.sales(6)]),
    [],
  );

  if (loading && !data) return <Spinner label="Loading dashboard..." />;
  if (error) return <ErrorAlert message={error} onRetry={reload} />;
  if (!data) return null;
  const [s, sales] = data;

  const monthly = sales.months.map((m) => ({ ...m, won_value: Number(m.won_value) }));

  return (
    <>
      <PageHeader title="Dashboard" subtitle="Live overview of customers, leads and sales performance" />

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <StatCard label="Total customers" value={s.total_customers} hint={`${s.active_customers} active`} icon={<Users className="h-4 w-4" />} />
        <StatCard label="Total leads" value={s.total_leads} hint={`${s.open_leads} open`} icon={<Target className="h-4 w-4" />} />
        <StatCard
          label="Active opportunities"
          value={s.active_opportunities}
          hint={`${formatCompactCurrency(s.pipeline_value)} in pipeline`}
          icon={<Briefcase className="h-4 w-4" />}
        />
        <StatCard
          label="Conversion rate"
          value={`${s.conversion_rate}%`}
          hint="Leads converted to customers"
          icon={<Percent className="h-4 w-4" />}
        />
        <StatCard label="Won deals" value={s.won_deals} hint={`${formatCurrency(s.won_value)} revenue`} icon={<CheckCircle2 className="h-4 w-4" />} />
        <StatCard label="Lost deals" value={s.lost_deals} hint="Closed lost" icon={<XCircle className="h-4 w-4" />} />
        <StatCard label="Win rate" value={`${s.win_rate}%`} hint="Won / (won + lost)" icon={<TrendingUp className="h-4 w-4" />} />
        <StatCard
          label="Overdue activities"
          value={s.overdue_activities}
          hint={
            <Link to="/activities?overdue=1" className="text-brand-600 hover:underline">
              View overdue
            </Link>
          }
          icon={<AlertTriangle className="h-4 w-4" />}
        />
      </div>

      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-3">
        <section className="card p-4 lg:col-span-2">
          <div className="mb-2 flex items-baseline justify-between">
            <h2 className="text-sm font-semibold text-slate-900">Monthly sales performance</h2>
            <span className="text-xs text-slate-500">Won revenue, last 6 months · total {formatCurrency(sales.total_won_value)}</span>
          </div>
          <MonthlySalesChart data={monthly} />
        </section>
        <section className="card p-4">
          <h2 className="mb-2 text-sm font-semibold text-slate-900">Lead status distribution</h2>
          {s.total_leads === 0 ? <EmptyState title="No leads yet" /> : <LeadStatusChart data={s.lead_status_distribution} />}
        </section>
      </div>

      <section className="card mt-4">
        <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
          <h2 className="text-sm font-semibold text-slate-900">Recent activities</h2>
          <Link to="/activities" className="text-xs font-medium text-brand-600 hover:underline">
            View all
          </Link>
        </div>
        {s.recent_activities.length === 0 ? (
          <EmptyState title="No activities yet" description="Calls, meetings and follow-ups will appear here." />
        ) : (
          <ul className="divide-y divide-slate-100">
            {s.recent_activities.map((a) => (
              <li key={a.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 px-4 py-2.5 text-sm">
                <Badge value={a.type} tone="gray" />
                <span className="min-w-0 flex-1 truncate font-medium text-slate-800">{a.title}</span>
                {a.customer_id && (
                  <Link to={`/customers/${a.customer_id}`} className="text-slate-500 hover:text-brand-600">
                    {a.customer_name}
                  </Link>
                )}
                <span className="text-xs text-slate-500">Due {formatDate(a.due_date)}</span>
                <Badge value={a.status} />
                <span className="sr-only">Priority {labelize(a.priority)}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
