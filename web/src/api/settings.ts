import { api } from "@/api/client";
import type { Settings } from "@/api/types";

export const settingsApi = {
  get: () => api.get<Settings>("/settings"),
  update: (body: any) => api.put("/settings", body),
  testLlm: (body: any) => api.post("/settings/test-llm", body),
};
