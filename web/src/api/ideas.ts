import { api, streamSSE } from "@/api/client";
import type { IdeaRun, Page } from "@/api/types";

export interface GenerateBody {
  idea: string;
  style?: string;
  length?: string;
  language?: string;
  with_code?: boolean;
  code_topic?: string;
  extra?: string;
  temperature?: number;
  model?: string;
}

export const ideasApi = {
  generate: (body: GenerateBody, handlers: any, signal?: AbortSignal) =>
    streamSSE("/ideas/generate", body, handlers, signal),
  refine: (runId: number, body: any, handlers: any, signal?: AbortSignal) =>
    streamSSE(`/ideas/${runId}/refine`, body, handlers, signal),
  list: (page = 1) => api.get<Page<IdeaRun>>(`/ideas?page=${page}`),
  get: (id: number) => api.get<IdeaRun>(`/ideas/${id}`),
  remove: (id: number) => api.del(`/ideas/${id}`),
  save: (id: number, body: any) => api.post(`/ideas/${id}/save`, body),
};
