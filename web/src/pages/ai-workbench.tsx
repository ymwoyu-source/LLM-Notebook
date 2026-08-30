import { useEffect, useRef, useState } from "react";
import {
  Sparkles,
  Bot,
  Wrench,
  KeyRound,
  Send,
  Square,
  Copy,
  Check,
  RotateCcw,
  Trash2,
  Loader2,
  Zap,
  Braces,
  Binary,
  Link2,
  Clock,
  Hash,
  Fingerprint,
  Regex as RegexIcon,
  Palette,
  Type,
  CaseSensitive,
} from "lucide-react";
import { settingsApi } from "@/api/settings";
import { llmApi, type ChatMsg } from "@/api/llm";
import { toast } from "@/store/toastStore";
import { Button, TextInput, TextArea, Select, Field, Badge, Spinner } from "@/components/ui";
import { MarkdownView } from "@/components/markdown";
import { cn } from "@/lib/utils";

type TabId = "config" | "chat" | "tools";
const TABS: { id: TabId; label: string; Icon: any }[] = [
  { id: "config", label: "模型配置", Icon: KeyRound },
  { id: "chat", label: "AI 助手", Icon: Bot },
  { id: "tools", label: "开发者工具", Icon: Wrench },
];

export function AiWorkbenchPage() {
  const [tab, setTab] = useState<TabId>("chat");
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="eyebrow">AI Workbench</div>
          <h1 className="mt-2 flex items-center gap-2 font-display text-2xl font-bold text-ink dark:text-slate-50">
            <Sparkles size={22} className="text-brand-500" /> AI 工作台
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">配置大模型、随手调用常用 AI 能力，以及一组开发者效率工具。</p>
        </div>
      </div>

      <div className="flex gap-1 rounded-xl border border-slate-200 bg-white p-1 dark:border-slate-800 dark:bg-slate-900">
        {TABS.map(({ id, label, Icon }) => (
          <button
            key={id}
            onClick={() => setTab(id)}
            className={cn(
              "flex flex-1 items-center justify-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition",
              tab === id
                ? "bg-ink text-white shadow-sm dark:bg-slate-50 dark:text-slate-900"
                : "text-slate-500 hover:bg-slate-100 hover:text-ink dark:text-slate-400 dark:hover:bg-slate-800"
            )}
          >
            <Icon size={16} /> {label}
          </button>
        ))}
      </div>

      {tab === "config" && <ModelConfig />}
      {tab === "chat" && <Assistant />}
      {tab === "tools" && <DevTools />}
    </div>
  );
}

// ---------------------------------------------------------- 复制按钮
function CopyButton({ text, label = "复制" }: { text: string; label?: string }) {
  const [ok, setOk] = useState(false);
  return (
    <button
      type="button"
      onClick={async () => {
        if (!text) return;
        try {
          await navigator.clipboard.writeText(text);
          setOk(true);
          toast.success("已复制到剪贴板");
          setTimeout(() => setOk(false), 1200);
        } catch {
          toast.error("复制失败");
        }
      }}
      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-600 transition hover:border-brand-300 hover:text-brand-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:text-brand-300"
    >
      {ok ? <Check size={13} /> : <Copy size={13} />}
      {ok ? "已复制" : label}
    </button>
  );
}

// ---------------------------------------------------------- 模型配置
interface LlmForm {
  provider: string;
  base_url: string;
  api_key: string;
  model: string;
  temperature: number;
  max_tokens: number;
  timeout: number;
}

function ModelConfig() {
  const [form, setForm] = useState<LlmForm | null>(null);
  const [configured, setConfigured] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [result, setResult] = useState<{ success: boolean; message: string; latency: number } | null>(null);

  useEffect(() => {
    settingsApi
      .get()
      .then((s) => {
        setForm(s.llm as unknown as LlmForm);
        setConfigured(s.llm_configured);
      })
      .catch((e: any) => toast.error(e.message || "加载配置失败"));
  }, []);

  const set = (patch: Partial<LlmForm>) => setForm((f) => (f ? { ...f, ...patch } : f));

  const save = async () => {
    if (!form) return;
    setSaving(true);
    try {
      await settingsApi.update({ llm: form });
      toast.success("模型配置已保存");
      const s = await settingsApi.get();
      setForm(s.llm as unknown as LlmForm);
      setConfigured(s.llm_configured);
    } catch (e: any) {
      toast.error(e.message || "保存失败");
    } finally {
      setSaving(false);
    }
  };

  const test = async () => {
    if (!form) return;
    setTesting(true);
    setResult(null);
    try {
      const r = (await settingsApi.testLlm({
        provider: form.provider,
        base_url: form.base_url,
        api_key: form.api_key.includes("****") ? "" : form.api_key,
        model: form.model,
        prompt: "请用一句话介绍你自己。",
      })) as { success?: boolean; message?: string; latency_ms?: number };
      setResult({ success: !!r.success, message: r.message || "", latency: r.latency_ms || 0 });
    } catch (e: any) {
      setResult({ success: false, message: e.message || "测试失败", latency: 0 });
    } finally {
      setTesting(false);
    }
  };

  if (!form) {
    return (
      <div className="card flex items-center justify-center gap-2 p-16 text-sm text-slate-400">
        <Spinner size={18} /> 加载配置中…
      </div>
    );
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
      <div className="card space-y-4 p-5">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-base font-semibold text-ink dark:text-slate-50">大模型接入</h2>
          <Badge variant={configured ? "success" : "warning"}>{configured ? "已配置" : "未配置 / Mock"}</Badge>
        </div>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          兼容 OpenAI 协议（含 DeepSeek、通义、Kimi、OneAPI 等网关）。选择 <b>Mock</b> 可离线体验完整流程，不调用真实模型。
        </p>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Provider 服务商">
            <Select value={form.provider} onChange={(e) => set({ provider: e.target.value })}>
              <option value="openai">OpenAI 兼容</option>
              <option value="mock">Mock（本地演示）</option>
            </Select>
          </Field>
          <Field label="模型名称" hint="如 gpt-4o-mini / deepseek-chat">
            <TextInput value={form.model} onChange={(e) => set({ model: e.target.value })} placeholder="gpt-4o-mini" />
          </Field>
        </div>
        <Field label="Base URL" hint="留空默认 https://api.openai.com/v1">
          <TextInput value={form.base_url} onChange={(e) => set({ base_url: e.target.value })} placeholder="https://api.openai.com/v1" />
        </Field>
        <Field label="API Key" hint="出于安全，回显为脱敏值；不修改则保留原密钥">
          <TextInput value={form.api_key} onChange={(e) => set({ api_key: e.target.value })} placeholder="sk-..." />
        </Field>
        <div className="grid gap-3 sm:grid-cols-3">
          <Field label="Temperature">
            <TextInput type="number" step="0.1" min="0" max="2" value={form.temperature} onChange={(e) => set({ temperature: Number(e.target.value) })} />
          </Field>
          <Field label="Max Tokens">
            <TextInput type="number" min="1" value={form.max_tokens} onChange={(e) => set({ max_tokens: Number(e.target.value) })} />
          </Field>
          <Field label="超时(秒)">
            <TextInput type="number" min="1" value={form.timeout} onChange={(e) => set({ timeout: Number(e.target.value) })} />
          </Field>
        </div>
        <div className="flex flex-wrap gap-2 pt-1">
          <Button onClick={save} loading={saving}>保存配置</Button>
          <Button variant="secondary" onClick={test} disabled={testing}>
            {testing ? <Loader2 size={15} className="animate-spin" /> : <Zap size={15} />} 测试连接
          </Button>
        </div>
        {result && (
          <div
            className={cn(
              "rounded-xl border p-3 text-sm",
              result.success
                ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300"
                : "border-red-200 bg-red-50 text-red-700 dark:border-red-800 dark:bg-red-950/40 dark:text-red-300"
            )}
          >
            <div className="font-medium">{result.success ? `连接成功 · ${result.latency}ms` : "连接失败"}</div>
            <div className="mt-1 line-clamp-3 whitespace-pre-wrap">{result.message}</div>
          </div>
        )}
      </div>

      <div className="space-y-4">
        <div className="card p-5">
          <h3 className="font-display text-sm font-semibold text-ink dark:text-slate-50">当前生效</h3>
          <dl className="mt-3 space-y-2 text-sm">
            <Row k="Provider" v={form.provider} />
            <Row k="Model" v={form.model || "—"} />
            <Row k="Base URL" v={form.base_url || "默认"} />
            <Row k="Key" v={form.api_key || "未设置"} />
          </dl>
        </div>
        <div className="card p-5 text-sm text-slate-500 dark:text-slate-400">
          <h3 className="mb-2 font-display text-sm font-semibold text-ink dark:text-slate-50">提示</h3>
          <ul className="list-disc space-y-1.5 pl-4">
            <li>保存后立即对「灵感工坊」和「AI 助手」生效。</li>
            <li>测试连接会真实调用一次模型（Mock 除外）。</li>
            <li>密钥仅存于服务端数据库，前端始终脱敏显示。</li>
          </ul>
        </div>
      </div>
    </div>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <dt className="shrink-0 text-slate-400">{k}</dt>
      <dd className="truncate font-mono text-xs text-slate-600 dark:text-slate-300">{v}</dd>
    </div>
  );
}

// ---------------------------------------------------------- AI 助手
interface Preset {
  label: string;
  system: string;
  prompt: string;
}
const PRESETS: Preset[] = [
  { label: "文本摘要", system: "你是专业的中文编辑，擅长提炼要点。", prompt: "请阅读我提供的文本，输出 3-5 条要点摘要：\n\n" },
  { label: "中英互译", system: "你是资深译者，译文忠实、通顺、地道。", prompt: "请把下面的内容翻译成英文（若已是英文则翻译成中文）：\n\n" },
  { label: "润色改写", system: "你是文字润色专家，保持原意，提升表达。", prompt: "请润色下面这段文字，使其更清晰专业：\n\n" },
  { label: "代码解释", system: "你是资深工程师，逐行解释代码意图与注意点。", prompt: "请解释下面这段代码做了什么，有哪些潜在问题：\n\n```python\n\n```" },
  { label: "起标题", system: "你是爆款标题写手。", prompt: "根据以下内容，给出 5 个吸引人的中文标题：\n\n" },
];

function Assistant() {
  const [messages, setMessages] = useState<ChatMsg[]>([]);
  const [input, setInput] = useState("");
  const [system, setSystem] = useState("你是一个乐于助人的中文 AI 助手，回答准确、简洁、可执行。");
  const [temperature, setTemperature] = useState(0.7);
  const [streaming, setStreaming] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  const send = (raw?: string) => {
    const content = (raw ?? input).trim();
    if (!content || streaming) return;
    const history: ChatMsg[] = [...messages, { role: "user", content }];
    setMessages([...history, { role: "assistant", content: "" }]);
    setInput("");
    setStreaming(true);
    const ctrl = new AbortController();
    abortRef.current = ctrl;
    llmApi
      .chat(
        { messages: history, system, temperature },
        {
          onEvent: (ev, data) => {
            if (ev === "delta") {
              setMessages((prev) => {
                const cp = [...prev];
                const last = cp[cp.length - 1];
                cp[cp.length - 1] = { ...last, content: last.content + (data.text || "") };
                return cp;
              });
            }
          },
          onError: (m) => toast.error(m || "请求失败"),
        },
        ctrl.signal
      )
      .catch((e: any) => {
        // 主动停止会抛 AbortError，属正常流程；其余网络错误在此兜底提示
        if (e?.name !== "AbortError") toast.error(e?.message || "请求失败");
      })
      .finally(() => {
        setStreaming(false);
        // 收尾时若最后一条助手气泡仍为空（出错/未产出即中断），移除占位气泡
        setMessages((prev) => {
          const last = prev[prev.length - 1];
          if (last && last.role === "assistant" && !last.content) return prev.slice(0, -1);
          return prev;
        });
      });
  };

  const stop = () => {
    abortRef.current?.abort();
    setStreaming(false);
    toast.info("已停止生成");
  };

  const reset = () => {
    abortRef.current?.abort();
    setMessages([]);
    setStreaming(false);
  };

  const runPreset = (p: Preset) => {
    setSystem(p.system);
    setInput(p.prompt);
  };

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_260px]">
      <div className="card flex h-[62vh] flex-col overflow-hidden">
        <div className="flex items-center gap-2 border-b border-slate-200/80 px-4 py-2.5 dark:border-slate-800">
          <Bot size={16} className="text-brand-500" />
          <span className="text-sm font-medium text-ink dark:text-slate-100">对话</span>
          <span className="ml-auto text-xs text-slate-400">Temperature {temperature}</span>
          <button onClick={reset} className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800" aria-label="清空">
            <Trash2 size={15} />
          </button>
        </div>
        <div ref={scrollRef} className="flex-1 space-y-4 overflow-y-auto p-4">
          {messages.length === 0 && (
            <div className="flex h-full flex-col items-center justify-center text-center text-sm text-slate-400">
              <Bot size={36} className="mb-3 opacity-40" />
              开始一段对话，或在右侧选择一个快捷能力。
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={cn("flex gap-3", m.role === "user" ? "flex-row-reverse" : "")}>
              <div
                className={cn(
                  "flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-xs font-semibold",
                  m.role === "user" ? "bg-ink text-white dark:bg-slate-50 dark:text-slate-900" : "bg-brand-500/15 text-brand-700 dark:text-brand-300"
                )}
              >
                {m.role === "user" ? "我" : "AI"}
              </div>
              <div
                className={cn(
                  "max-w-[80%] rounded-2xl px-4 py-2.5 text-sm",
                  m.role === "user"
                    ? "bg-brand-500/10 text-ink dark:bg-brand-500/15 dark:text-slate-100"
                    : "bg-slate-50 text-slate-700 dark:bg-slate-800/60 dark:text-slate-200"
                )}
              >
                {m.role === "assistant" ? (
                  m.content ? (
                    <MarkdownView content={m.content} />
                  ) : (
                    <span className="inline-flex items-center gap-2 text-slate-400">
                      <Spinner size={14} /> 思考中…
                    </span>
                  )
                ) : (
                  <span className="whitespace-pre-wrap">{m.content}</span>
                )}
              </div>
            </div>
          ))}
        </div>
        <div className="border-t border-slate-200/80 p-3 dark:border-slate-800">
          <TextArea
            rows={2}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) send();
            }}
            placeholder="输入消息，Ctrl/⌘ + Enter 发送"
            className="mb-2"
          />
          <div className="flex items-center gap-2">
            <input
              type="range"
              min="0"
              max="2"
              step="0.1"
              value={temperature}
              onChange={(e) => setTemperature(Number(e.target.value))}
              className="w-28 accent-brand-500"
              aria-label="temperature"
            />
            <span className="text-xs text-slate-400">创意度</span>
            <div className="ml-auto flex gap-2">
              {streaming ? (
                <Button variant="secondary" onClick={stop}>
                  <Square size={14} /> 停止
                </Button>
              ) : (
                <Button onClick={() => send()} disabled={!input.trim()}>
                  <Send size={15} /> 发送
                </Button>
              )}
            </div>
          </div>
        </div>
      </div>

      <div className="space-y-4">
        <div className="card p-4">
          <div className="mb-2 flex items-center gap-1.5 text-sm font-semibold text-ink dark:text-slate-50">
            <Zap size={15} className="text-brand-500" /> 快捷能力
          </div>
          <div className="flex flex-wrap gap-2">
            {PRESETS.map((p) => (
              <button
                key={p.label}
                onClick={() => runPreset(p)}
                className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs text-slate-600 transition hover:border-brand-300 hover:bg-brand-500/5 hover:text-brand-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:text-brand-300"
              >
                {p.label}
              </button>
            ))}
          </div>
          <p className="mt-2 text-xs text-slate-400">点击后把提示词填入输入框，补上内容再发送。</p>
        </div>
        <div className="card p-4">
          <Field label="系统提示词 (System)">
            <TextArea rows={4} value={system} onChange={(e) => setSystem(e.target.value)} />
          </Field>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------- 开发者工具
const TOOLS: { id: string; name: string; desc: string; Icon: any; Comp: () => JSX.Element }[] = [
  { id: "json", name: "JSON 格式化", desc: "美化 / 压缩 / 校验", Icon: Braces, Comp: JsonTool },
  { id: "base64", name: "Base64", desc: "编解码（UTF-8 安全）", Icon: Binary, Comp: Base64Tool },
  { id: "url", name: "URL 编解码", desc: "encodeURIComponent", Icon: Link2, Comp: UrlTool },
  { id: "time", name: "时间戳", desc: "Unix ↔ 日期", Icon: Clock, Comp: TimeTool },
  { id: "hash", name: "哈希", desc: "SHA-1/256/384/512", Icon: Hash, Comp: HashTool },
  { id: "uuid", name: "UUID", desc: "批量生成 v4", Icon: Fingerprint, Comp: UuidTool },
  { id: "regex", name: "正则测试", desc: "匹配高亮与分组", Icon: RegexIcon, Comp: RegexTool },
  { id: "color", name: "颜色转换", desc: "HEX / RGB / HSL", Icon: Palette, Comp: ColorTool },
  { id: "case", name: "命名转换", desc: "camel / snake / kebab", Icon: CaseSensitive, Comp: CaseTool },
  { id: "text", name: "文本统计", desc: "字数 / 行 / 字节", Icon: Type, Comp: TextStatsTool },
];

function DevTools() {
  const [active, setActive] = useState("json");
  const cur = TOOLS.find((t) => t.id === active)!;
  const Comp = cur.Comp;
  return (
    <div className="grid gap-4 lg:grid-cols-[220px_1fr]">
      <div className="card space-y-1 p-2">
        {TOOLS.map((t) => (
          <button
            key={t.id}
            onClick={() => setActive(t.id)}
            className={cn(
              "flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm transition",
              active === t.id ? "bg-brand-500/10 font-medium text-brand-800 dark:bg-brand-500/15 dark:text-brand-200" : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
            )}
          >
            <t.Icon size={16} className="shrink-0" />
            <span className="min-w-0">
              <span className="block truncate">{t.name}</span>
              <span className="block truncate text-[11px] text-slate-400">{t.desc}</span>
            </span>
          </button>
        ))}
      </div>
      <div className="card p-5">
        <div className="mb-4 flex items-center gap-2">
          <cur.Icon size={18} className="text-brand-500" />
          <h2 className="font-display text-base font-semibold text-ink dark:text-slate-50">{cur.name}</h2>
          <span className="text-xs text-slate-400">· {cur.desc}</span>
        </div>
        <Comp />
      </div>
    </div>
  );
}

function JsonTool() {
  const [src, setSrc] = useState('{\n  "hello": "world",\n  "n": 42\n}');
  const [out, setOut] = useState("");
  const run = (mode: "pretty" | "min") => {
    try {
      const obj = JSON.parse(src);
      setOut(mode === "pretty" ? JSON.stringify(obj, null, 2) : JSON.stringify(obj));
      toast.success(mode === "pretty" ? "已格式化" : "已压缩");
    } catch (e: any) {
      setOut("");
      toast.error(`JSON 无效：${e.message}`);
    }
  };
  return (
    <div className="space-y-3">
      <TextArea rows={8} value={src} onChange={(e) => setSrc(e.target.value)} className="font-mono text-xs" />
      <div className="flex gap-2">
        <Button size="sm" onClick={() => run("pretty")}>格式化</Button>
        <Button size="sm" variant="secondary" onClick={() => run("min")}>压缩</Button>
        <Button size="sm" variant="ghost" onClick={() => { setSrc(""); setOut(""); }}><RotateCcw size={14} /> 清空</Button>
      </div>
      {out && (
        <div className="space-y-1">
          <div className="flex items-center justify-between"><span className="text-xs text-slate-400">结果</span><CopyButton text={out} /></div>
          <pre className="max-h-72 overflow-auto rounded-xl bg-slate-50 p-3 font-mono text-xs text-slate-700 dark:bg-slate-900 dark:text-slate-200">{out}</pre>
        </div>
      )}
    </div>
  );
}

function b64encode(s: string) {
  const bytes = new TextEncoder().encode(s);
  let bin = "";
  bytes.forEach((b) => (bin += String.fromCharCode(b)));
  return btoa(bin);
}
function b64decode(s: string) {
  const bin = atob(s.trim());
  const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0));
  return new TextDecoder().decode(bytes);
}

function Base64Tool() {
  const [src, setSrc] = useState("");
  const [mode, setMode] = useState<"enc" | "dec">("enc");
  let out = "";
  let err = "";
  try {
    out = mode === "enc" ? b64encode(src) : src ? b64decode(src) : "";
  } catch (e: any) {
    err = e.message;
  }
  return (
    <div className="space-y-3">
      <div className="flex gap-2">
        <Button size="sm" variant={mode === "enc" ? "primary" : "secondary"} onClick={() => setMode("enc")}>编码</Button>
        <Button size="sm" variant={mode === "dec" ? "primary" : "secondary"} onClick={() => setMode("dec")}>解码</Button>
      </div>
      <TextArea rows={5} value={src} onChange={(e) => setSrc(e.target.value)} placeholder={mode === "enc" ? "输入要编码的文本" : "输入要解码的 Base64"} className="font-mono text-xs" />
      {err ? (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-600 dark:border-red-800 dark:bg-red-950/40 dark:text-red-300">解码失败：{err}</div>
      ) : (
        <div className="space-y-1">
          <div className="flex items-center justify-between"><span className="text-xs text-slate-400">结果</span><CopyButton text={out} /></div>
          <pre className="min-h-[60px] whitespace-pre-wrap break-all rounded-xl bg-slate-50 p-3 font-mono text-xs text-slate-700 dark:bg-slate-900 dark:text-slate-200">{out || "—"}</pre>
        </div>
      )}
    </div>
  );
}

function UrlTool() {
  const [src, setSrc] = useState("");
  const enc = () => encodeURIComponent(src);
  const dec = () => {
    try {
      return decodeURIComponent(src);
    } catch {
      return "（解码失败：非法转义序列）";
    }
  };
  return (
    <div className="space-y-3">
      <TextArea rows={4} value={src} onChange={(e) => setSrc(e.target.value)} placeholder="输入文本或 URL" className="font-mono text-xs" />
      <OutBlock label="encodeURIComponent" value={enc()} />
      <OutBlock label="decodeURIComponent" value={src ? dec() : ""} />
    </div>
  );
}

function OutBlock({ label, value }: { label: string; value: string }) {
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between"><span className="text-xs text-slate-400">{label}</span><CopyButton text={value} /></div>
      <pre className="min-h-[44px] whitespace-pre-wrap break-all rounded-xl bg-slate-50 p-3 font-mono text-xs text-slate-700 dark:bg-slate-900 dark:text-slate-200">{value || "—"}</pre>
    </div>
  );
}

function TimeTool() {
  const [now, setNow] = useState(Math.floor(Date.now() / 1000));
  const [tsInput, setTsInput] = useState(String(now));
  const [dateInput, setDateInput] = useState("");
  useEffect(() => {
    const id = setInterval(() => setNow(Math.floor(Date.now() / 1000)), 1000);
    return () => clearInterval(id);
  }, []);
  const tsToDate = (raw: string) => {
    const n = Number(raw.trim());
    if (!raw.trim() || Number.isNaN(n)) return "";
    const ms = raw.trim().length > 10 ? n : n * 1000;
    return new Date(ms).toLocaleString("zh-CN", { hour12: false });
  };
  const dateToTs = dateInput ? String(Math.floor(new Date(dateInput).getTime() / 1000)) : "";
  return (
    <div className="space-y-4">
      <div className="rounded-xl bg-slate-50 p-4 dark:bg-slate-900">
        <div className="text-xs text-slate-400">当前 Unix 时间戳（秒）</div>
        <div className="mt-1 flex items-center gap-3">
          <span className="font-mono text-2xl font-semibold text-ink dark:text-slate-100">{now}</span>
          <CopyButton text={String(now)} />
        </div>
      </div>
      <Field label="时间戳 → 日期">
        <TextInput value={tsInput} onChange={(e) => setTsInput(e.target.value)} placeholder="1700000000" className="font-mono" />
        <div className="mt-1.5 text-sm text-brand-700 dark:text-brand-300">{tsToDate(tsInput) || "—"}</div>
      </Field>
      <Field label="日期 → 时间戳">
        <TextInput type="datetime-local" value={dateInput} onChange={(e) => setDateInput(e.target.value)} />
        {dateToTs && (
          <div className="mt-1.5 flex items-center gap-2 text-sm text-brand-700 dark:text-brand-300">
            <span className="font-mono">{dateToTs}</span>
            <CopyButton text={dateToTs} />
          </div>
        )}
      </Field>
    </div>
  );
}

async function digest(algo: string, text: string) {
  const buf = await crypto.subtle.digest(algo, new TextEncoder().encode(text));
  return Array.from(new Uint8Array(buf)).map((b) => b.toString(16).padStart(2, "0")).join("");
}

function HashTool() {
  const [src, setSrc] = useState("hello world");
  const [hashes, setHashes] = useState<Record<string, string>>({});
  const algos = ["SHA-1", "SHA-256", "SHA-384", "SHA-512"];
  const calc = async () => {
    const res: Record<string, string> = {};
    for (const a of algos) {
      try {
        res[a] = await digest(a, src);
      } catch {
        res[a] = "（不支持）";
      }
    }
    setHashes(res);
  };
  useEffect(() => {
    calc();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  return (
    <div className="space-y-3">
      <TextArea rows={4} value={src} onChange={(e) => setSrc(e.target.value)} placeholder="输入文本" className="font-mono text-xs" />
      <Button size="sm" onClick={calc}>计算哈希</Button>
      <div className="space-y-2">
        {algos.map((a) => (
          <div key={a} className="flex items-center gap-2">
            <span className="w-16 shrink-0 font-mono text-xs text-slate-400">{a}</span>
            <code className="flex-1 truncate rounded-lg bg-slate-50 px-2 py-1 font-mono text-xs text-slate-600 dark:bg-slate-900 dark:text-slate-300">{hashes[a] || "—"}</code>
            {hashes[a] && <CopyButton text={hashes[a]} />}
          </div>
        ))}
      </div>
    </div>
  );
}

function UuidTool() {
  const [list, setList] = useState<string[]>([]);
  const gen = (n: number) => setList(Array.from({ length: n }, () => crypto.randomUUID()));
  useEffect(() => gen(5), []);
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        <Button size="sm" onClick={() => gen(1)}>生成 1 个</Button>
        <Button size="sm" variant="secondary" onClick={() => gen(10)}>生成 10 个</Button>
        <Button size="sm" variant="ghost" onClick={() => setList([])}><RotateCcw size={14} /> 清空</Button>
      </div>
      <div className="space-y-1.5">
        {list.map((u, i) => (
          <div key={i} className="flex items-center gap-2">
            <code className="flex-1 rounded-lg bg-slate-50 px-2 py-1 font-mono text-xs text-slate-600 dark:bg-slate-900 dark:text-slate-300">{u}</code>
            <CopyButton text={u} />
          </div>
        ))}
      </div>
    </div>
  );
}

function RegexTool() {
  const [pattern, setPattern] = useState("\\d+");
  const [flags, setFlags] = useState("g");
  const [text, setText] = useState("订单 1001 与 2002，编号 A-330");
  let matches: string[] = [];
  let error = "";
  try {
    if (pattern) {
      const re = new RegExp(pattern, flags.includes("g") ? flags : flags + "g");
      matches = Array.from(text.matchAll(re), (m) => m[0]).slice(0, 200);
    }
  } catch (e: any) {
    error = e.message;
  }
  return (
    <div className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-[1fr_100px]">
        <Field label="正则表达式">
          <TextInput value={pattern} onChange={(e) => setPattern(e.target.value)} placeholder="\\d+" className="font-mono" />
        </Field>
        <Field label="Flags">
          <TextInput value={flags} onChange={(e) => setFlags(e.target.value)} placeholder="gim" className="font-mono" />
        </Field>
      </div>
      <Field label="测试文本">
        <TextArea rows={3} value={text} onChange={(e) => setText(e.target.value)} className="font-mono text-xs" />
      </Field>
      {error ? (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-600 dark:border-red-800 dark:bg-red-950/40 dark:text-red-300">正则错误：{error}</div>
      ) : (
        <div className="text-sm">
          <span className="text-slate-400">匹配 </span>
          <b className="text-brand-700 dark:text-brand-300">{matches.length}</b>
          <span className="text-slate-400"> 处</span>
          {matches.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {matches.map((m, i) => (
                <span key={i} className="rounded-md bg-brand-500/10 px-2 py-0.5 font-mono text-xs text-brand-700 dark:text-brand-300">{m}</span>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function hexToRgb(hex: string): [number, number, number] | null {
  const m = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex.trim());
  return m ? [parseInt(m[1], 16), parseInt(m[2], 16), parseInt(m[3], 16)] : null;
}
function rgbToHex(r: number, g: number, b: number) {
  return "#" + [r, g, b].map((x) => Math.max(0, Math.min(255, x)).toString(16).padStart(2, "0")).join("");
}
function rgbToHsl(r: number, g: number, b: number) {
  r /= 255; g /= 255; b /= 255;
  const max = Math.max(r, g, b), min = Math.min(r, g, b);
  let h = 0, s = 0;
  const l = (max + min) / 2;
  if (max !== min) {
    const d = max - min;
    s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
    if (max === r) h = (g - b) / d + (g < b ? 6 : 0);
    else if (max === g) h = (b - r) / d + 2;
    else h = (r - g) / d + 4;
    h /= 6;
  }
  return [Math.round(h * 360), Math.round(s * 100), Math.round(l * 100)] as [number, number, number];
}

function ColorTool() {
  const [hex, setHex] = useState("#f59e0b");
  const rgb = hexToRgb(hex);
  const hsl = rgb ? rgbToHsl(...rgb) : null;
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-4">
        <input type="color" value={rgb ? hex : "#000000"} onChange={(e) => setHex(e.target.value)} className="h-16 w-16 cursor-pointer rounded-xl border border-slate-200 bg-white dark:border-slate-700" />
        <div className="flex-1 space-y-2">
          <Field label="HEX">
            <TextInput value={hex} onChange={(e) => setHex(e.target.value)} className="font-mono" />
          </Field>
        </div>
      </div>
      {rgb && hsl ? (
        <div className="space-y-2">
          <OutBlock label="RGB" value={`rgb(${rgb[0]}, ${rgb[1]}, ${rgb[2]})`} />
          <OutBlock label="HSL" value={`hsl(${hsl[0]}, ${hsl[1]}%, ${hsl[2]}%)`} />
        </div>
      ) : (
        <div className="text-sm text-red-500">无效的颜色值，请输入形如 #f59e0b 的 HEX。</div>
      )}
    </div>
  );
}

function toWords(s: string): string[] {
  return s
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .replace(/[_\-\s.]+/g, " ")
    .trim()
    .toLowerCase()
    .split(" ")
    .filter(Boolean);
}
function CaseTool() {
  const [src, setSrc] = useState("user access token count");
  const w = toWords(src);
  const cap = (x: string) => x.charAt(0).toUpperCase() + x.slice(1);
  const variants: [string, string][] = [
    ["camelCase", w.map((x, i) => (i ? cap(x) : x)).join("")],
    ["PascalCase", w.map(cap).join("")],
    ["snake_case", w.join("_")],
    ["kebab-case", w.join("-")],
    ["CONSTANT_CASE", w.join("_").toUpperCase()],
  ];
  return (
    <div className="space-y-3">
      <Field label="输入">
        <TextInput value={src} onChange={(e) => setSrc(e.target.value)} placeholder="任意命名" className="font-mono" />
      </Field>
      <div className="space-y-2">
        {variants.map(([name, val]) => (
          <div key={name} className="flex items-center gap-2">
            <span className="w-28 shrink-0 font-mono text-xs text-slate-400">{name}</span>
            <code className="flex-1 truncate rounded-lg bg-slate-50 px-2 py-1 font-mono text-xs text-slate-700 dark:bg-slate-900 dark:text-slate-200">{val || "—"}</code>
            {val && <CopyButton text={val} />}
          </div>
        ))}
      </div>
    </div>
  );
}

function TextStatsTool() {
  const [src, setSrc] = useState("");
  const chars = src.length;
  const charsNoSpace = src.replace(/\s/g, "").length;
  const words = (src.match(/[\u4e00-\u9fa5]|[a-zA-Z0-9]+/g) || []).length;
  const lines = src ? src.split("\n").length : 0;
  const bytes = new TextEncoder().encode(src).length;
  const stats: [string, number][] = [
    ["字符数", chars],
    ["不含空白", charsNoSpace],
    ["词 / 字", words],
    ["行数", lines],
    ["字节(UTF-8)", bytes],
  ];
  return (
    <div className="space-y-3">
      <TextArea rows={6} value={src} onChange={(e) => setSrc(e.target.value)} placeholder="粘贴要统计的文本…" />
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        {stats.map(([k, v]) => (
          <div key={k} className="rounded-xl bg-slate-50 p-3 dark:bg-slate-900">
            <div className="font-display text-xl font-bold text-ink dark:text-slate-100">{v}</div>
            <div className="text-xs text-slate-400">{k}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
