import { api, streamSSE, getToken } from "@/api/client";
import type { ExecuteResult, Notebook, NotebookContent, Output } from "@/api/types";

export const notebooksApi = {
  list: (page = 1) => api.get<{ items: any[]; total: number; page: number; page_size: number }>(`/notebooks?page=${page}`),
  create: (title: string, content?: NotebookContent) => api.post<Notebook>("/notebooks", { title, content }),
  get: (id: number) => api.get<Notebook>(`/notebooks/${id}`),
  update: (id: number, body: any) => api.patch<Notebook>(`/notebooks/${id}`, body),
  remove: (id: number) => api.del(`/notebooks/${id}`),

  addCell: (id: number, body: any) => api.post<Notebook>(`/notebooks/${id}/cells`, body),
  updateCell: (id: number, index: number, body: any) =>
    api.patch<Notebook>(`/notebooks/${id}/cells/${index}`, body),
  deleteCell: (id: number, index: number) => api.del<Notebook>(`/notebooks/${id}/cells/${index}`),
  moveCell: (id: number, index: number, direction: "up" | "down") =>
    api.post<Notebook>(`/notebooks/${id}/cells/${index}/move`, { direction }),

  execute: (id: number, index: number, source?: string, timeout?: number) =>
    api.post<ExecuteResult>(`/notebooks/${id}/execute`, { index, source, timeout }),
  executeStream: (id: number, body: any, handlers: any, signal?: AbortSignal) =>
    streamSSE(`/notebooks/${id}/execute/stream`, body, handlers, signal),
  executeAllStream: (id: number, handlers: any, signal?: AbortSignal) =>
    streamSSE(`/notebooks/${id}/execute-all`, {}, handlers, signal),

  kernelStatus: (id: number) => api.get<any>(`/notebooks/${id}/kernel/status`),
  restart: (id: number) => api.post(`/notebooks/${id}/kernel/restart`),
  interrupt: (id: number) => api.post(`/notebooks/${id}/kernel/interrupt`),
  shutdown: (id: number) => api.del(`/notebooks/${id}/kernel`),
  variables: (id: number) => api.get<any[]>(`/notebooks/${id}/variables`),
  toPost: (id: number) => api.post(`/admin/notebooks/${id}/to-post`),
  // 导出走裸链接下载（非 fetch），需把 JWT 通过 ?token= 查询参数带上，否则后端 401
  exportIpynb: (id: number) => `/api/export/notebook/${id}.ipynb?token=${encodeURIComponent(getToken() || "")}`,
};
