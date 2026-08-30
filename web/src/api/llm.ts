import { streamSSE, type SSEHandlers } from "@/api/client";

export interface ChatMsg {
  role: "user" | "assistant" | "system";
  content: string;
}

export interface ChatBody {
  messages: ChatMsg[];
  system?: string;
  temperature?: number;
  model?: string;
  max_tokens?: number;
}

export const llmApi = {
  chat: (body: ChatBody, handlers: SSEHandlers, signal?: AbortSignal) =>
    streamSSE("/llm/chat", body, handlers, signal),
};
