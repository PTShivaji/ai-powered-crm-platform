export type UserRole = "admin" | "manager" | "sales_rep";
export type CustomerStatus = "active" | "inactive" | "prospect" | "churned";
export type LeadStatus = "new" | "contacted" | "qualified" | "unqualified" | "converted";
export type LeadSource = "website" | "referral" | "cold_call" | "email_campaign" | "social_media" | "event" | "other";
export type OpportunityStage = "new" | "qualified" | "proposal" | "negotiation" | "won" | "lost";
export type ActivityType = "call" | "meeting" | "email" | "task" | "reminder";
export type ActivityPriority = "low" | "medium" | "high";
export type ActivityStatus = "pending" | "in_progress" | "completed" | "cancelled";
export type AIMode = "live" | "demo";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface UserRef {
  id: number;
  full_name: string;
  email: string;
  role: UserRole;
}

export interface CustomerRef {
  id: number;
  name: string;
  company: string | null;
}

export interface Customer {
  id: number;
  name: string;
  email: string;
  phone: string | null;
  company: string | null;
  industry: string | null;
  location: string | null;
  status: CustomerStatus;
  owner_id: number | null;
  owner: UserRef | null;
  created_at: string;
  updated_at: string;
}

export interface CustomerDetail extends Customer {
  opportunity_count: number;
  open_pipeline_value: string;
  won_value: string;
  open_activity_count: number;
}

export interface CustomerInput {
  name: string;
  email: string;
  phone?: string | null;
  company?: string | null;
  industry?: string | null;
  location?: string | null;
  status: CustomerStatus;
  owner_id?: number | null;
}

export interface Lead {
  id: number;
  name: string;
  company: string | null;
  email: string;
  phone: string | null;
  source: LeadSource;
  status: LeadStatus;
  estimated_value: string;
  assigned_to_id: number | null;
  assigned_to: UserRef | null;
  converted_customer_id: number | null;
  converted_customer: CustomerRef | null;
  converted_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface LeadInput {
  name: string;
  company?: string | null;
  email: string;
  phone?: string | null;
  source: LeadSource;
  status: LeadStatus;
  estimated_value: string;
  assigned_to_id?: number | null;
}

export interface LeadConvertInput {
  create_opportunity: boolean;
  opportunity_title?: string | null;
  opportunity_value?: string | null;
  industry?: string | null;
  location?: string | null;
}

export interface LeadConvertResult {
  lead: Lead;
  customer: Customer;
  opportunity: Opportunity | null;
  customer_created: boolean;
}

export interface Opportunity {
  id: number;
  title: string;
  customer_id: number;
  customer: CustomerRef | null;
  owner_id: number | null;
  owner: UserRef | null;
  stage: OpportunityStage;
  value: string;
  expected_close_date: string | null;
  closed_at: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface OpportunityInput {
  title: string;
  customer_id: number;
  owner_id?: number | null;
  stage: OpportunityStage;
  value: string;
  expected_close_date?: string | null;
  notes?: string | null;
}

export interface StageSummary {
  stage: OpportunityStage;
  count: number;
  total_value: string;
  weighted_value: string;
}

export interface PipelineSummary {
  stages: StageSummary[];
  open_count: number;
  open_value: string;
  weighted_forecast: string;
  won_value: string;
  lost_value: string;
}

export interface Activity {
  id: number;
  title: string;
  description: string | null;
  type: ActivityType;
  customer_id: number | null;
  customer: CustomerRef | null;
  owner_id: number | null;
  owner: UserRef | null;
  due_date: string | null;
  priority: ActivityPriority;
  status: ActivityStatus;
  completed_at: string | null;
  is_overdue: boolean;
  created_at: string;
  updated_at: string;
}

export interface ActivityInput {
  title: string;
  description?: string | null;
  type: ActivityType;
  customer_id?: number | null;
  owner_id?: number | null;
  due_date?: string | null;
  priority: ActivityPriority;
  status: ActivityStatus;
}

export interface StatusCount {
  status: string;
  count: number;
}

export interface RecentActivity {
  id: number;
  title: string;
  type: ActivityType;
  status: ActivityStatus;
  priority: ActivityPriority;
  customer_id: number | null;
  customer_name: string | null;
  due_date: string | null;
  updated_at: string;
}

export interface DashboardSummary {
  total_customers: number;
  active_customers: number;
  total_leads: number;
  open_leads: number;
  active_opportunities: number;
  pipeline_value: string;
  won_deals: number;
  won_value: string;
  lost_deals: number;
  conversion_rate: number;
  win_rate: number;
  overdue_activities: number;
  lead_status_distribution: StatusCount[];
  recent_activities: RecentActivity[];
}

export interface MonthlySales {
  month: string;
  label: string;
  won_value: string;
  won_count: number;
  lost_count: number;
}

export interface SalesPerformance {
  months: MonthlySales[];
  total_won_value: string;
}

export interface AIStatus {
  mode: AIMode;
  model: string | null;
  retrieval: string;
  fallback_to_demo: boolean;
}

export interface AIVerifyResult {
  connected: boolean;
  model: string;
  model_available: boolean;
  model_display_name: string | null;
  latency_ms: number | null;
  error: string | null;
}

export interface CustomerSummaryResult {
  customer_id: number;
  summary: string;
  mode: AIMode;
  /** Set when live AI failed and a deterministic demo answer was served instead. */
  fallback_reason?: string | null;
}

export interface FollowUpEmailResult {
  customer_id: number;
  subject: string;
  body: string;
  mode: AIMode;
  /** Set when live AI failed and a deterministic demo answer was served instead. */
  fallback_reason?: string | null;
}

export type AssistantTask = "question" | "next_actions" | "interaction_summary";

export interface AssistantResult {
  answer: string;
  task: AssistantTask;
  customer_id: number | null;
  mode: AIMode;
  /** Set when live AI failed and a deterministic demo answer was served instead. */
  fallback_reason?: string | null;
}

export interface FaqSource {
  document_id: number;
  document_title: string;
  chunk_index: number;
  excerpt: string;
  score: number;
}

export interface FaqQueryResult {
  answer: string;
  found: boolean;
  sources: FaqSource[];
  mode: AIMode;
  /** Set when live AI failed and a deterministic demo answer was served instead. */
  fallback_reason?: string | null;
}

export interface FaqDocument {
  id: number;
  title: string;
  filename: string | null;
  chunk_count: number;
  char_count: number;
  created_at: string;
}
