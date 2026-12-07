import { api, cleanParams } from "./api";
import type {
  Activity,
  ActivityInput,
  Customer,
  CustomerDetail,
  CustomerInput,
  DashboardSummary,
  Lead,
  LeadConvertInput,
  LeadConvertResult,
  LeadInput,
  Opportunity,
  OpportunityInput,
  PipelineSummary,
  SalesPerformance,
  User,
} from "../types";

export const authService = {
  login: (email: string, password: string) =>
    api.post<{ access_token: string; user: User }>("/auth/login", { email, password }).then((r) => r.data),
  me: () => api.get<User>("/auth/me").then((r) => r.data),
};

export const userService = {
  list: () => api.get<User[]>("/users").then((r) => r.data),
};

export const dashboardService = {
  summary: () => api.get<DashboardSummary>("/dashboard/summary").then((r) => r.data),
  sales: (months = 6) => api.get<SalesPerformance>("/dashboard/sales", { params: { months } }).then((r) => r.data),
};

export interface CustomerFilters {
  search?: string;
  status?: string;
  industry?: string;
  sort?: string;
}

export const customerService = {
  list: (filters: CustomerFilters = {}) =>
    api.get<Customer[]>("/customers", { params: cleanParams({ limit: 500, ...filters }) }).then((r) => r.data),
  industries: () => api.get<string[]>("/customers/industries").then((r) => r.data),
  get: (id: number) => api.get<CustomerDetail>(`/customers/${id}`).then((r) => r.data),
  create: (data: CustomerInput) => api.post<Customer>("/customers", data).then((r) => r.data),
  update: (id: number, data: Partial<CustomerInput>) => api.put<Customer>(`/customers/${id}`, data).then((r) => r.data),
  remove: (id: number) => api.delete(`/customers/${id}`),
};

export interface LeadFilters {
  search?: string;
  status?: string;
  source?: string;
  assigned_to_id?: string;
}

export const leadService = {
  list: (filters: LeadFilters = {}) =>
    api.get<Lead[]>("/leads", { params: cleanParams({ limit: 500, ...filters }) }).then((r) => r.data),
  create: (data: LeadInput) => api.post<Lead>("/leads", data).then((r) => r.data),
  update: (id: number, data: Partial<LeadInput>) => api.put<Lead>(`/leads/${id}`, data).then((r) => r.data),
  remove: (id: number) => api.delete(`/leads/${id}`),
  convert: (id: number, data: LeadConvertInput) =>
    api.post<LeadConvertResult>(`/leads/${id}/convert`, data).then((r) => r.data),
};

export interface OpportunityFilters {
  search?: string;
  stage?: string;
  customer_id?: number;
  owner_id?: string;
}

export const opportunityService = {
  list: (filters: OpportunityFilters = {}) =>
    api.get<Opportunity[]>("/opportunities", { params: cleanParams(filters) }).then((r) => r.data),
  summary: () => api.get<PipelineSummary>("/opportunities/summary").then((r) => r.data),
  create: (data: OpportunityInput) => api.post<Opportunity>("/opportunities", data).then((r) => r.data),
  update: (id: number, data: Partial<OpportunityInput>) =>
    api.put<Opportunity>(`/opportunities/${id}`, data).then((r) => r.data),
  remove: (id: number) => api.delete(`/opportunities/${id}`),
};

export interface ActivityFilters {
  search?: string;
  status?: string;
  type?: string;
  priority?: string;
  customer_id?: number;
  overdue?: boolean;
}

export const activityService = {
  list: (filters: ActivityFilters = {}) =>
    api
      .get<Activity[]>("/activities", { params: cleanParams({ ...filters, overdue: filters.overdue || undefined }) })
      .then((r) => r.data),
  create: (data: ActivityInput) => api.post<Activity>("/activities", data).then((r) => r.data),
  update: (id: number, data: Partial<ActivityInput>) => api.put<Activity>(`/activities/${id}`, data).then((r) => r.data),
  remove: (id: number) => api.delete(`/activities/${id}`),
};
