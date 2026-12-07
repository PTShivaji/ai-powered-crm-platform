import { api } from "./api";
import type {
  AIStatus,
  AIVerifyResult,
  AssistantResult,
  AssistantTask,
  CustomerSummaryResult,
  FaqDocument,
  FaqQueryResult,
  FollowUpEmailResult,
} from "../types";

export const aiService = {
  status: () => api.get<AIStatus>("/ai/status").then((r) => r.data),
  verify: () => api.post<AIVerifyResult>("/ai/verify").then((r) => r.data),
  customerSummary: (customer_id: number) =>
    api.post<CustomerSummaryResult>("/ai/customer-summary", { customer_id }).then((r) => r.data),
  followUpEmail: (data: { customer_id: number; purpose: string; tone: string; additional_context?: string }) =>
    api.post<FollowUpEmailResult>("/ai/follow-up-email", data).then((r) => r.data),
  assistant: (data: { question: string; customer_id?: number | null; task: AssistantTask }) =>
    api.post<AssistantResult>("/ai/assistant", data).then((r) => r.data),
  faqQuery: (question: string) => api.post<FaqQueryResult>("/ai/faq-query", { question }).then((r) => r.data),
};

export const faqService = {
  list: () => api.get<FaqDocument[]>("/faq/documents").then((r) => r.data),
  upload: (file: File, title?: string) => {
    const form = new FormData();
    form.append("file", file);
    if (title) form.append("title", title);
    return api.post<FaqDocument>("/faq/documents", form).then((r) => r.data);
  },
  remove: (id: number) => api.delete(`/faq/documents/${id}`),
};
