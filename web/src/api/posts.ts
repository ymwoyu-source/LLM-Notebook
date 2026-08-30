import { api, upload } from "@/api/client";
import type { Category, Page, Post, Tag } from "@/api/types";

export interface PostListParams {
  page?: number;
  page_size?: number;
  status?: string;
  tag?: string;
  category?: string;
  q?: string;
  sort?: string;
  order?: string;
}

export const postsApi = {
  list: (params: PostListParams = {}) =>
    api.get<Page<Post>>(
      `/posts?${new URLSearchParams(
        Object.entries(params)
          .filter(([, v]) => v !== undefined && v !== "")
          .map(([k, v]) => [k, String(v)])
      ).toString()}`
    ),
  get: (slug: string) => api.get<Post>(`/posts/${slug}`),
  search: (q: string, page = 1) => api.get<Page<Post>>(`/search?q=${encodeURIComponent(q)}&page=${page}`),
  tags: () => api.get<Tag[]>("/tags"),
  categories: () => api.get<Category[]>("/categories"),
  archive: () => api.get<{ year: number; month: number; count: number }[]>("/archive"),

  // 后台
  adminList: (params: PostListParams = {}) =>
    api.get<Page<Post>>(
      `/admin/posts?${new URLSearchParams(
        Object.entries(params).filter(([, v]) => v !== undefined && v !== "").map(([k, v]) => [k, String(v)])
      ).toString()}`
    ),
  adminGet: (id: number) => api.get<Post>(`/admin/posts/${id}`),
  create: (body: any) => api.post<Post>("/admin/posts", body),
  update: (id: number, body: any) => api.patch<Post>(`/admin/posts/${id}`, body),
  remove: (id: number) => api.del(`/admin/posts/${id}`),
  publish: (id: number, publish: boolean) => api.post(`/admin/posts/${id}/publish?publish=${publish}`),
  batch: (ids: number[], action: string) => api.post("/admin/posts/batch", { ids, action }),
  createTag: (name: string, color = "") => api.post("/admin/tags", { name, color }),
  deleteTag: (id: number) => api.del(`/admin/tags/${id}`),
  createCategory: (name: string, description = "") =>
    api.post("/admin/categories", { name, description }),
  overview: () => api.get<any>("/stats/overview"),
  importMarkdown: (file: File) => upload("/import/markdown", file),
};
