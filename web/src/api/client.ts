// 统一 API 客户端：处理 JWT、错误码、SSE 流式与文件上传。

export const TOKEN_KEY = "ln_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}
export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}
export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  code: number;
  status: number;
  constructor(message: string, code: number, status: number) {
    super(message);
    this.code = code;
    this.status = status;
    this.name = "ApiError";
  }
}

async function parseError(res: Response, fallback: string): Promise<ApiError> {
  let message = fallback;
  let code = 0;
  try {
    const json = await res.json();
    message = json.message || message;
    code = json.code || 0;
  } catch {
    /* ignore */
  }
  return new ApiError(message, code, res.status);
}

export async function request<T = unknown>(
  method: string,
  path: string,
  body?: unknown
): Promise<T> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;
  let payload: BodyInit | undefined;
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  const res = await fetch(`/api${path}`, { method, headers, body: payload });
  if (res.status === 204) return undefined as T;
  let json: any = {};
  try {
    json = await res.json();
  } catch {
    /* ignore */
  }
  if (!res.ok) {
    throw await parseError(res, `请求失败 (${res.status})`);
  }
  if (json && json.code !== undefined && json.code !== 0) {
    throw new ApiError(json.message || "请求失败", json.code, res.status);
  }
  return (json.data ?? undefined) as T;
}

export const api = {
  get: <T = unknown>(p: string) => request<T>("GET", p),
  post: <T = unknown>(p: string, b?: unknown) => request<T>("POST", p, b),
  patch: <T = unknown>(p: string, b?: unknown) => request<T>("PATCH", p, b),
  put: <T = unknown>(p: string, b?: unknown) => request<T>("PUT", p, b),
  del: <T = unknown>(p: string) => request<T>("DELETE", p),
};

export async function upload<T = unknown>(path: string, file: File): Promise<T> {
  const form = new FormData();
  form.append("file", file);
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const res = await fetch(`/api${path}`, { method: "POST", headers, body: form });
  let json: any = {};
  try {
    json = await res.json();
  } catch {
    /* ignore */
  }
  if (!res.ok) throw await parseError(res, `上传失败 (${res.status})`);
  if (json.code !== 0) throw new ApiError(json.message || "上传失败", json.code, res.status);
  return json.data as T;
}

// --------------------------------------------------------------------- SSE
export interface SSEHandlers {
  onEvent?: (event: string, data: any) => void;
  onError?: (message: string) => void;
  onDone?: () => void;
}

export async function streamSSE(
  path: string,
  body: unknown,
  handlers: SSEHandlers,
  signal?: AbortSignal
): Promise<void> {
  const token = getToken();
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`/api${path}`, {
    method: "POST",
    headers,
    body: JSON.stringify(body),
    signal,
  });
  if (!res.ok) {
    const err = await parseError(res, `流式请求失败 (${res.status})`);
    handlers.onError?.(err.message);
    return;
  }

  const reader = res.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() || "";
    for (const block of blocks) {
      if (!block.trim()) continue;
      let event = "message";
      const dataLines: string[] = [];
      for (const line of block.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
      }
      if (dataLines.length === 0) continue; // 跳过心跳/注释行（如 ": ping"）
      let data: any;
      try {
        data = JSON.parse(dataLines.join("\n"));
      } catch {
        data = dataLines.join("\n");
      }
      handlers.onEvent?.(event, data);
      if (event === "done" || event === "all_done") handlers.onDone?.();
      if (event === "error") handlers.onError?.(data?.message || "执行出错");
    }
  }
}
