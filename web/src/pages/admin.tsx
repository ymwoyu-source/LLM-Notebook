import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams, Link } from "react-router-dom";
import {
  LogIn,
  Plus,
  Trash2,
  Edit3,
  FileText,
  Sparkles,
  BarChart3,
  Download,
  Upload,
  Send,
  Save,
  Square,
  BookOpen,
  Copy,
} from "lucide-react";
import { postsApi } from "@/api/posts";
import { ideasApi, GenerateBody } from "@/api/ideas";
import { notebooksApi } from "@/api/notebooks";
import { settingsApi } from "@/api/settings";
import { getToken } from "@/api/client";
import { useAuthStore } from "@/store/authStore";
import { toast } from "@/store/toastStore";
import { useAsync, useDebounce } from "@/hooks/useAsync";
import { Button, Field, TextInput, TextArea, Select, Switch, Modal, Badge, EmptyState, Spinner } from "@/components/ui";
import { Pagination } from "@/components/layout";
import { MarkdownView } from "@/components/markdown";
import { NotebookEditor } from "@/components/notebook";
import type { Post, IdeaRun, Settings } from "@/api/types";

// ---------------------------------------------------------------- 登录
export function LoginPage() {
  const { login, user } = useAuthStore();
  const navigate = useNavigate();
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (user) navigate("/admin");
  }, [user, navigate]);

  const submit = async () => {
    setLoading(true);
    try {
      await login(username, password);
      toast.success("登录成功");
      navigate("/admin");
    } catch (e: any) {
      toast.error(e.message || "登录失败");
    } finally {
      setLoading(false);
    }
  };
  return (
    <div className="flex min-h-screen items-center justify-center bg-paper px-4 [background-image:radial-gradient(circle_at_1px_1px,rgb(203_213_225/.5)_1px,transparent_0)] [background-size:22px_22px] dark:bg-paper-dark dark:[background-image:radial-gradient(circle_at_1px_1px,rgb(51_65_85/.35)_1px,transparent_0)]">
      <div className="card w-full max-w-sm animate-fade-up p-8">
        <div className="mb-6 flex flex-col items-center text-center">
          <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-ink font-mono text-base font-semibold text-brand-400 dark:bg-slate-50 dark:text-brand-600">▸_</span>
          <h1 className="mt-4 font-display text-lg font-bold text-ink dark:text-slate-50">LLM Notebook 后台</h1>
          <div className="eyebrow mt-1">Sign in to continue</div>
        </div>
        <div className="space-y-4">
          <Field label="用户名">
            <TextInput value={username} onChange={(e) => setUsername(e.target.value)} />
          </Field>
          <Field label="密码">
            <TextInput type="password" value={password} onChange={(e) => setPassword(e.target.value)} onKeyDown={(e) => e.key === "Enter" && submit()} />
          </Field>
          <Button className="w-full" size="lg" onClick={submit} disabled={loading}>
            {loading ? <Spinner /> : <LogIn size={16} />} 登录
          </Button>
          <p className="text-center font-mono text-xs text-slate-400">默认账号 admin / admin12345</p>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- 仪表盘
export function DashboardPage() {
  const { data, loading } = useAsync(() => postsApi.overview(), []);
  if (loading || !data) return <div className="py-20 text-center"><Spinner /></div>;
  const cards = [
    ["文章总数", data.total_posts],
    ["已发布", data.published],
    ["草稿", data.drafts],
    ["总浏览", data.total_views],
    ["总字数", data.total_words.toLocaleString()],
    ["笔记本", data.total_notebooks],
  ];
  const max = Math.max(1, ...data.monthly.map((m: any) => m.count));
  return (
    <div className="space-y-7">
      <div>
        <div className="eyebrow">Dashboard</div>
        <h1 className="mt-2 font-display text-2xl font-bold text-ink dark:text-slate-50">仪表盘</h1>
      </div>
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
        {cards.map(([label, value]) => (
          <div key={label} className="card p-4">
            <div className="font-display text-2xl font-bold text-ink dark:text-slate-50">{value}</div>
            <div className="mt-1 font-mono text-[11px] uppercase tracking-wide text-slate-400">{label}</div>
          </div>
        ))}
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="card p-5">
          <h3 className="mb-5 flex items-center gap-2 font-display text-sm font-semibold text-ink dark:text-slate-100"><BarChart3 size={16} className="text-brand-500" /> 近 12 月发布</h3>
          <div className="flex h-40 items-end gap-2">
            {data.monthly.map((m: any) => (
              <div key={m.month} className="group flex flex-1 flex-col items-center gap-1.5">
                <div className="w-full rounded-t-md bg-gradient-to-t from-brand-500 to-brand-400 transition-all hover:from-brand-600 dark:to-brand-300" style={{ height: `${(m.count / max) * 100}%` }} title={`${m.count} 篇`} />
                <span className="font-mono text-[10px] text-slate-400">{m.month.slice(2)}</span>
              </div>
            ))}
          </div>
        </div>
        <div className="card p-5">
          <h3 className="mb-4 flex items-center gap-2 font-display text-sm font-semibold text-ink dark:text-slate-100"><FileText size={16} className="text-brand-500" /> 最近编辑</h3>
          <ul className="divide-y divide-slate-100 dark:divide-slate-800">
            {data.recent_posts.map((p: Post) => (
              <li key={p.id} className="flex items-center justify-between py-2.5 text-sm">
                <Link to={`/admin/posts/${p.id}`} className="truncate pr-3 text-slate-600 transition-colors hover:text-brand-700 dark:text-slate-300 dark:hover:text-brand-300">{p.title}</Link>
                <Badge variant={p.status === "published" ? "success" : "default"}>{p.status === "published" ? "已发布" : "草稿"}</Badge>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- 文章管理
export function PostsAdminPage() {
  const [page, setPage] = useState(1);
  const [keyword, setKeyword] = useState("");
  const [status, setStatus] = useState("");
  const navigate = useNavigate();
  const debouncedKeyword = useDebounce(keyword, 300);
  const { data, loading, reload } = useAsync(
    () => postsApi.adminList({ page, page_size: 10, q: debouncedKeyword || undefined, status: status || undefined }),
    [page, debouncedKeyword, status]
  );
  const [selected, setSelected] = useState<number[]>([]);

  const del = async (id: number) => {
    if (!confirm("确认删除该文章？")) return;
    await postsApi.remove(id);
    toast.success("已删除");
    reload();
  };
  const batch = async (action: string) => {
    if (!selected.length) return;
    await postsApi.batch(selected, action);
    toast.success("操作成功");
    setSelected([]);
    reload();
  };
  const toggle = (id: number) =>
    setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));

  const importMd = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      await postsApi.importMarkdown(file);
      toast.success("导入成功");
      reload();
    } catch (err: any) {
      toast.error(err.message);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-xl font-bold">文章管理</h1>
        <div className="flex-1" />
        <label className="cursor-pointer rounded-lg border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800">
          <Upload size={14} className="mr-1 inline" /> 导入 MD
          <input type="file" accept=".md,.markdown,.txt" className="hidden" onChange={importMd} />
        </label>
        <a href={`/api/export/site.zip?token=${encodeURIComponent(getToken() || "")}`} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800">
          <Download size={14} className="mr-1 inline" /> 导出站点
        </a>
        <Button onClick={() => navigate("/admin/posts/new")}>
          <Plus size={16} /> 新建
        </Button>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <TextInput placeholder="搜索标题…" value={keyword} onChange={(e) => { setKeyword(e.target.value); setPage(1); }} className="w-56" />
        <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} className="w-32">
          <option value="">全部状态</option>
          <option value="published">已发布</option>
          <option value="draft">草稿</option>
          <option value="archived">已归档</option>
        </Select>
        {selected.length > 0 && (
          <div className="flex items-center gap-2">
            <span className="text-sm text-slate-400">已选 {selected.length}</span>
            <Button variant="secondary" className="px-2 py-1 text-xs" onClick={() => batch("publish")}>发布</Button>
            <Button variant="secondary" className="px-2 py-1 text-xs" onClick={() => batch("archive")}>归档</Button>
            <Button variant="danger" className="px-2 py-1 text-xs" onClick={() => batch("delete")}>删除</Button>
          </div>
        )}
      </div>

      <div className="overflow-x-auto rounded-2xl border border-slate-200 dark:border-slate-800">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-left text-slate-500 dark:bg-slate-800/50">
            <tr>
              <th className="p-3"><input type="checkbox" onChange={(e) => setSelected(e.target.checked ? (data?.items || []).map((p: Post) => p.id) : [])} /></th>
              <th className="p-3">标题</th>
              <th className="p-3">状态</th>
              <th className="p-3">标签</th>
              <th className="p-3">浏览</th>
              <th className="p-3">更新时间</th>
              <th className="p-3">操作</th>
            </tr>
          </thead>
          <tbody>
            {(data?.items || []).map((p: Post) => (
              <tr key={p.id} className="border-t border-slate-100 dark:border-slate-800">
                <td className="p-3"><input type="checkbox" checked={selected.includes(p.id)} onChange={() => toggle(p.id)} /></td>
                <td className="p-3"><Link to={`/admin/posts/${p.id}`} className="font-medium text-slate-700 hover:text-brand-600 dark:text-slate-200">{p.title}</Link></td>
                <td className="p-3"><Badge>{p.status}</Badge></td>
                <td className="p-3 max-w-[200px] truncate text-slate-500">{p.tags.map((t) => t.name).join(", ")}</td>
                <td className="p-3">{p.view_count}</td>
                <td className="p-3 text-slate-400">{new Date(p.updated_at || "").toLocaleDateString()}</td>
                <td className="p-3 whitespace-nowrap">
                  <button className="mr-2 text-brand-600 hover:underline" onClick={() => navigate(`/admin/posts/${p.id}`)}><Edit3 size={15} /></button>
                  <button className="text-red-500 hover:underline" onClick={() => del(p.id)}><Trash2 size={15} /></button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!loading && data && data.items.length === 0 && <EmptyState title="没有文章" />}
      {data && data.total > 10 && (
        <Pagination page={page} pageSize={10} total={data.total} onChange={setPage} />
      )}
    </div>
  );
}

// ---------------------------------------------------------------- 文章编辑器
export function EditorPage() {
  const { id } = useParams();
  const isNew = id === "new" || !id;
  const navigate = useNavigate();
  const { data: post, loading } = useAsync(() => (isNew ? Promise.resolve(null) : postsApi.adminGet(Number(id))), [id]);
  const { data: categories } = useAsync(() => postsApi.categories(), []);
  const { data: notebooks } = useAsync(() => notebooksApi.list(1), []);

  const [form, setForm] = useState<any>(null);
  const [preview, setPreview] = useState("");

  useEffect(() => {
    if (isNew) {
      setForm({ title: "", slug: "", summary: "", content_md: "", status: "draft", tag_names: [], category_id: null, notebook_id: null });
      setPreview("");
    } else if (post) {
      setForm({ ...post, tag_names: post.tags.map((t) => t.name) });
      setPreview(post.content_md || "");
    }
  }, [post, isNew]);

  // 自动保存（已有文章）
  // 注意：useRef / useEffect 必须位于任何提前 return 之前，否则数据加载后 hook 数量变化会触发
  // React「Rendered more hooks than during the previous render」导致编辑页白屏崩溃。
  const timer = useRef<number>();
  useEffect(() => {
    if (isNew || !form) return;
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(async () => {
      try {
        await postsApi.update(Number(id), {
          title: form.title, summary: form.summary, content_md: form.content_md,
          tag_names: form.tag_names, category_id: form.category_id, notebook_id: form.notebook_id, status: form.status,
        });
        toast.info("已自动保存草稿");
      } catch { /* ignore */ }
    }, 3000);
    return () => window.clearTimeout(timer.current);
  }, [isNew, id, form?.title, form?.summary, form?.content_md, form?.tag_names, form?.category_id, form?.notebook_id, form?.status]);

  if (loading) return <Spinner />;
  if (!form) return null;

  const set = (k: string, v: any) => setForm((f: any) => ({ ...f, [k]: v }));

  const save = async (publish: boolean) => {
    const payload = {
      title: form.title, slug: form.slug || undefined, summary: form.summary,
      content_md: form.content_md, tag_names: form.tag_names, category_id: form.category_id,
      notebook_id: form.notebook_id || null, status: publish ? "published" : form.status,
    };
    try {
      if (isNew) {
        const created = await postsApi.create(payload);
        toast.success("已创建");
        navigate(`/admin/posts/${created.id}`, { replace: true });
      } else {
        await postsApi.update(Number(id), payload);
        toast.success("已保存");
      }
    } catch (e: any) {
      toast.error(e.message);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <TextInput className="flex-1 text-lg font-bold" value={form.title} onChange={(e) => set("title", e.target.value)} placeholder="文章标题" />
        <Button variant="secondary" onClick={() => save(false)}><Save size={15} /> 保存</Button>
        <Button onClick={() => save(true)}>{form.status === "published" ? "更新并发布" : "发布"}</Button>
      </div>

      <div className="grid gap-4 lg:grid-cols-[1fr_300px]">
        <div className="space-y-3">
          <TextArea className="min-h-[60vh] font-mono text-sm" value={form.content_md} onChange={(e) => { set("content_md", e.target.value); setPreview(e.target.value); }} placeholder="在此撰写 Markdown…（支持 :::notebook{id=1} 嵌入笔记本）" />
        </div>
        <div className="space-y-3">
          <Field label="URL Slug（可空，自动生成）">
            <TextInput value={form.slug} onChange={(e) => set("slug", e.target.value)} placeholder="auto" />
          </Field>
          <Field label="摘要">
            <TextArea rows={3} value={form.summary} onChange={(e) => set("summary", e.target.value)} />
          </Field>
          <Field label="标签（逗号分隔）">
            <TextInput value={(form.tag_names || []).join(", ")} onChange={(e) => set("tag_names", e.target.value.split(/[,，]/).map((s: string) => s.trim()).filter(Boolean))} />
          </Field>
          <Field label="分类">
            <Select value={form.category_id || ""} onChange={(e) => set("category_id", e.target.value ? Number(e.target.value) : null)}>
              <option value="">无</option>
              {(categories || []).map((c: any) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </Select>
          </Field>
          <Field label="关联笔记本">
            <Select value={form.notebook_id || ""} onChange={(e) => set("notebook_id", e.target.value ? Number(e.target.value) : null)}>
              <option value="">无</option>
              {(notebooks?.items || []).map((n: any) => <option key={n.id} value={n.id}>{n.title}</option>)}
            </Select>
          </Field>
          <Field label="状态">
            <Select value={form.status} onChange={(e) => set("status", e.target.value)}>
              <option value="draft">草稿</option>
              <option value="published">已发布</option>
              <option value="archived">已归档</option>
            </Select>
          </Field>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
        <h3 className="mb-2 text-sm font-semibold">预览</h3>
        <MarkdownView content={preview} />
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- 灵感工坊
export function IdeaStudioPage() {
  const [idea, setIdea] = useState("");
  const [style, setStyle] = useState("tech");
  const [length, setLength] = useState("standard");
  const [language, setLanguage] = useState("zh");
  const [withCode, setWithCode] = useState(true);
  const [codeTopic, setCodeTopic] = useState("");
  const [running, setRunning] = useState(false);
  const [content, setContent] = useState("");
  const [meta, setMeta] = useState<any>({});
  const [runId, setRunId] = useState<number | null>(null);
  const [abort, setAbort] = useState<AbortController | null>(null);
  // 生成阶段：idle 空闲 / thinking 流式生成中（原始输出折叠） / done 已完成（展示完整文章）
  const [phase, setPhase] = useState<"idle" | "thinking" | "done">("idle");
  const [thinking, setThinking] = useState("");

  const [refineAction, setRefineAction] = useState("polish");
  const [refineInstruction, setRefineInstruction] = useState("");

  const generate = () => {
    if (!idea.trim() || running) return;
    setRunning(true);
    setPhase("thinking");
    setContent("");
    setThinking("");
    setMeta({});
    const ctrl = new AbortController();
    setAbort(ctrl);
    const body: GenerateBody = { idea, style, length, language, with_code: withCode, code_topic: codeTopic };
    ideasApi.generate(body, {
      onEvent: (ev: string, data: any) => {
        if (ev === "meta") setMeta(data);
        if (ev === "delta") setThinking((c) => c + data.text);
        if (ev === "done") {
          setMeta((m: any) => ({ ...m, ...data }));
          setContent(data.content_md || "");
          setRunId(data.run_id);
          setRunning(false);
          setPhase("done");
        }
        if (ev === "error") { toast.error(data.message || "生成失败"); setRunning(false); setPhase("idle"); }
      },
      onError: (msg: string) => { toast.error(msg || "生成失败"); setRunning(false); setPhase("idle"); },
    }, ctrl.signal);
  };

  const abortGen = () => { abort?.abort(); setRunning(false); toast.info("已中断生成"); };

  const refine = () => {
    if (runId == null || !content) return;
    const ctrl = new AbortController();
    ideasApi.refine(runId, { content_md: content, action: refineAction, instruction: refineInstruction, language }, {
      onEvent: (ev: string, data: any) => {
        if (ev === "delta") setContent((c) => c + data.text);
        if (ev === "done") {
          if (["polish", "expand", "shorten", "continue", "translate"].includes(refineAction)) setContent(data.text);
          else { setMeta((m: any) => ({ ...m, title: data.text, summary: data.text, tags: data.text.split(",") })); }
          toast.success("改写完成");
        }
        if (ev === "error") toast.error(data.message);
      },
      onError: (msg: string) => toast.error(msg || "改写失败"),
    }, ctrl.signal);
  };

  const [saveOpen, setSaveOpen] = useState(false);
  const [saveStatus, setSaveStatus] = useState("draft");
  const save = async () => {
    if (runId == null) return;
    try {
      await ideasApi.save(runId, {
        title: meta.title || "未命名文章",
        summary: meta.summary || "",
        content_md: content,
        tags: meta.tags || [],
        status: saveStatus,
      });
      toast.success("已保存为文章");
      setSaveOpen(false);
    } catch (e: any) { toast.error(e.message); }
  };

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold">灵感工坊</h1>
      <div className="grid gap-4 lg:grid-cols-[360px_1fr]">
        <div className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <Field label="你的灵感 / Idea">
            <TextArea rows={4} value={idea} onChange={(e) => setIdea(e.target.value)} placeholder="例如：用布朗运动类比解释扩散模型的前向过程" />
          </Field>
          <div className="grid grid-cols-2 gap-2">
            <Field label="文风">
              <Select value={style} onChange={(e) => setStyle(e.target.value)}>
                <option value="tech">技术深度</option>
                <option value="popular">通俗科普</option>
                <option value="tutorial">教程实战</option>
                <option value="essay">随笔</option>
              </Select>
            </Field>
            <Field label="篇幅">
              <Select value={length} onChange={(e) => setLength(e.target.value)}>
                <option value="short">短文</option>
                <option value="standard">标准</option>
                <option value="long">长文</option>
              </Select>
            </Field>
            <Field label="语言">
              <Select value={language} onChange={(e) => setLanguage(e.target.value)}>
                <option value="zh">中文</option>
                <option value="en">英文</option>
              </Select>
            </Field>
            <Field label="包含代码">
              <div className="flex h-[38px] items-center gap-2">
                <Switch checked={withCode} onChange={setWithCode} />
                <span className="text-sm text-slate-500">{withCode ? "是" : "否"}</span>
              </div>
            </Field>
          </div>
          {withCode && (
            <Field label="代码主题">
              <TextInput value={codeTopic} onChange={(e) => setCodeTopic(e.target.value)} placeholder="如：数据处理 / 可视化" />
            </Field>
          )}
          {running ? (
            <Button variant="danger" className="w-full" onClick={abortGen}><Square size={15} /> 中断</Button>
          ) : (
            <Button className="w-full" onClick={generate}><Sparkles size={15} /> 生成文章</Button>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-semibold">{meta.title || "生成结果"}</h3>
            <div className="flex gap-2">
              <Button variant="secondary" className="px-2 py-1 text-xs" onClick={() => setSaveOpen(true)} disabled={!runId}><Save size={13} /> 保存为文章</Button>
            </div>
          </div>
          {meta.summary && <p className="mb-2 rounded-lg bg-slate-50 p-2 text-sm text-slate-500 dark:bg-slate-800/50">{meta.summary}</p>}
          {meta.tags && meta.tags.length > 0 && (
            <div className="mb-3 flex flex-wrap gap-2">{meta.tags.map((t: string, i: number) => <Badge key={i}>{t}</Badge>)}</div>
          )}
          {phase === "thinking" ? (
            <div className="space-y-3">
              <div className="flex items-center gap-2 text-sm text-slate-500 dark:text-slate-400">
                <Spinner size={14} /> 正在生成文章，原始输出已折叠，完成后可查看排版好的全文…
              </div>
              <details className="rounded-xl border border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-900/60">
                <summary className="cursor-pointer select-none px-3 py-2 text-sm font-medium text-slate-500 dark:text-slate-400">
                  🧠 思考中…（点击展开查看实时输出）
                </summary>
                <pre className="max-h-80 overflow-auto whitespace-pre-wrap break-words px-3 py-2 font-mono text-xs text-slate-500 dark:text-slate-400">
                  {thinking || "…"}
                </pre>
              </details>
            </div>
          ) : content ? (
            <div>
              <div className="prose-content"><MarkdownView content={content} /></div>
              {thinking && (
                <details className="mt-4 rounded-xl border border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-900/60">
                  <summary className="cursor-pointer select-none px-3 py-2 text-sm text-slate-500 dark:text-slate-400">
                    查看生成过程（原始输出）
                  </summary>
                  <pre className="max-h-80 overflow-auto whitespace-pre-wrap break-words px-3 py-2 font-mono text-xs text-slate-500 dark:text-slate-400">
                    {thinking}
                  </pre>
                </details>
              )}
            </div>
          ) : (
            <p className="text-sm text-slate-400">在左侧输入 Idea 并点击生成，完成后将在此展示排版好的完整文章。</p>
          )}

          {runId != null && (
            <div className="mt-4 border-t pt-3 dark:border-slate-800">
              <div className="flex flex-wrap items-center gap-2">
                <Select value={refineAction} onChange={(e) => setRefineAction(e.target.value)} className="w-36">
                  <option value="polish">润色</option>
                  <option value="expand">扩写</option>
                  <option value="shorten">精简</option>
                  <option value="continue">续写结尾</option>
                  <option value="retitle">重写标题</option>
                  <option value="summary">生成摘要</option>
                  <option value="tags">生成标签</option>
                  <option value="translate">翻译</option>
                </Select>
                <TextInput className="flex-1" value={refineInstruction} onChange={(e) => setRefineInstruction(e.target.value)} placeholder="可选补充指令" />
                <Button variant="secondary" onClick={refine}><Send size={14} /> 应用改写</Button>
              </div>
            </div>
          )}
        </div>
      </div>

      <Modal open={saveOpen} title="保存为文章" onClose={() => setSaveOpen(false)} footer={
        <>
          <Button variant="secondary" onClick={() => setSaveOpen(false)}>取消</Button>
          <Button onClick={save}>保存</Button>
        </>
      }>
        <div className="space-y-3">
          <Field label="标题"><TextInput value={meta.title || ""} onChange={(e) => setMeta((m: any) => ({ ...m, title: e.target.value }))} /></Field>
          <Field label="摘要"><TextArea rows={2} value={meta.summary || ""} onChange={(e) => setMeta((m: any) => ({ ...m, summary: e.target.value }))} /></Field>
          <Field label="标签（逗号分隔）"><TextInput value={(meta.tags || []).join(", ")} onChange={(e) => setMeta((m: any) => ({ ...m, tags: e.target.value.split(/[,，]/).map((s: string) => s.trim()).filter(Boolean) }))} /></Field>
          <Field label="状态"><Select value={saveStatus} onChange={(e) => setSaveStatus(e.target.value)}><option value="draft">草稿</option><option value="published">直接发布</option></Select></Field>
        </div>
      </Modal>
    </div>
  );
}

// ---------------------------------------------------------------- Notebook 列表
export function NotebookListPage() {
  const { data, reload } = useAsync(() => notebooksApi.list(1), []);
  const navigate = useNavigate();
  const create = async () => {
    const nb = await notebooksApi.create("未命名笔记本");
    navigate(`/admin/notebooks/${nb.id}`);
  };
  const del = async (id: number) => {
    if (!confirm("确认删除该笔记本？已发布文章中的引用将无法运行。")) return;
    await notebooksApi.remove(id);
    reload();
  };
  const toPost = async (id: number) => {
    try {
      await notebooksApi.toPost(id);
      toast.success("已转为草稿文章");
    } catch (e: any) { toast.error(e.message); }
  };
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <h1 className="text-xl font-bold">Notebook 管理</h1>
        <div className="flex-1" />
        <Button onClick={create}><Plus size={16} /> 新建</Button>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {(data?.items || []).map((n: any) => (
          <div key={n.id} className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <div className="flex items-center gap-2 text-brand-600 dark:text-brand-400"><BookOpen size={16} /> <span className="font-medium">{n.title}</span></div>
            <p className="mt-2 text-xs text-slate-400">{n.cell_count} 个单元格 · 更新于 {new Date(n.updated_at).toLocaleDateString()}</p>
            <div className="mt-3 flex gap-2">
              <Button variant="secondary" className="px-2 py-1 text-xs" onClick={() => navigate(`/admin/notebooks/${n.id}`)}><Edit3 size={13} /> 编辑</Button>
              <a href={notebooksApi.exportIpynb(n.id)} className="inline-flex items-center rounded-lg bg-slate-100 px-2 py-1 text-xs dark:bg-slate-800"><Download size={13} /> 导出</a>
              <Button variant="ghost" className="px-2 py-1 text-xs" onClick={() => toPost(n.id)}><Copy size={13} /> 转文章</Button>
              <Button variant="ghost" className="px-2 py-1 text-xs text-red-500" onClick={() => del(n.id)}><Trash2 size={13} /></Button>
            </div>
          </div>
        ))}
      </div>
      {(!data || data.items.length === 0) && <EmptyState title="还没有 Notebook" hint="在灵感工坊生成的文章或编辑器里都能用到" />}
    </div>
  );
}

// ---------------------------------------------------------------- Notebook 编辑
export function NotebookPage() {
  const { id } = useParams();
  const nbId = Number(id);
  const { data: notebook, loading, reload } = useAsync(() => notebooksApi.get(nbId), [nbId]);
  if (loading) return <Spinner />;
  if (!notebook) return <EmptyState title="笔记本不存在" />;
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold">{notebook.title}</h1>
      <NotebookEditor notebook={notebook} onChange={reload} />
    </div>
  );
}

// ---------------------------------------------------------------- 设置
export function SettingsPage() {
  const { data, loading, reload } = useAsync(() => settingsApi.get(), []);
  const [form, setForm] = useState<Settings | null>(null);
  const [testResult, setTestResult] = useState<string>("");
  const [testing, setTesting] = useState(false);

  useEffect(() => { if (data) setForm(data); }, [data]);
  if (loading || !form) return <Spinner />;

  const set = (section: "site" | "llm" | "kernel", k: string, v: any) =>
    setForm((f: any) => ({ ...f, [section]: { ...f[section], [k]: v } }));

  const save = async () => {
    try {
      // 掩码值（含 *）表示用户未改动 Key：不发送 api_key，避免后端把已存的真实 Key 覆盖清空
      const llmPayload: any = { ...form.llm };
      if (!llmPayload.api_key || llmPayload.api_key.includes("*")) {
        delete llmPayload.api_key;
      }
      await settingsApi.update({
        site: form.site,
        llm: llmPayload,
        kernel: form.kernel,
      });
      toast.success("设置已保存");
      reload();
    } catch (e: any) { toast.error(e.message); }
  };

  const testLlm = async () => {
    setTesting(true);
    setTestResult("");
    try {
      const r: any = await settingsApi.testLlm({
        provider: form.llm.provider, base_url: form.llm.base_url, api_key: form.llm.api_key.includes("*") ? "" : form.llm.api_key, model: form.llm.model,
      });
      setTestResult(r.success ? `✅ 成功（${r.latency_ms}ms）：${r.message}` : `❌ ${r.message}`);
    } catch (e: any) { setTestResult(`❌ ${e.message}`); }
    finally { setTesting(false); }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <h1 className="text-xl font-bold">设置</h1>
        <div className="flex-1" />
        <Button onClick={save}>保存设置</Button>
      </div>

      <section className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="font-semibold">站点信息</h2>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="站点标题"><TextInput value={form.site.site_title} onChange={(e) => set("site", "site_title", e.target.value)} /></Field>
          <Field label="作者名称"><TextInput value={form.site.author_name} onChange={(e) => set("site", "author_name", e.target.value)} /></Field>
        </div>
        <Field label="站点描述"><TextInput value={form.site.site_description} onChange={(e) => set("site", "site_description", e.target.value)} /></Field>
        <Field label="作者简介"><TextArea rows={3} value={form.site.author_bio} onChange={(e) => set("site", "author_bio", e.target.value)} /></Field>
        <div className="flex items-center gap-2">
          <span className="text-sm text-slate-500">允许访客执行代码</span>
          <Switch checked={form.site.allow_guest_exec} onChange={(v) => set("site", "allow_guest_exec", v)} />
        </div>
      </section>

      <section className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="font-semibold">LLM 配置</h2>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="提供商">
            <Select value={form.llm.provider} onChange={(e) => set("llm", "provider", e.target.value)}>
              <option value="mock">Mock（本地模板，无需 Key）</option>
              <option value="openai">OpenAI 兼容</option>
            </Select>
          </Field>
          <Field label="模型"><TextInput value={form.llm.model} onChange={(e) => set("llm", "model", e.target.value)} placeholder="gpt-4o-mini" /></Field>
          <Field label="Base URL"><TextInput value={form.llm.base_url} onChange={(e) => set("llm", "base_url", e.target.value)} placeholder="https://api.openai.com/v1" /></Field>
          <Field label="API Key"><TextInput type="password" value={form.llm.api_key} onChange={(e) => set("llm", "api_key", e.target.value)} placeholder="sk-...（留空则使用已保存）" /></Field>
          <Field label="温度"><TextInput type="number" step="0.1" value={form.llm.temperature} onChange={(e) => set("llm", "temperature", Number(e.target.value))} /></Field>
          <Field label="最大 Token"><TextInput type="number" value={form.llm.max_tokens} onChange={(e) => set("llm", "max_tokens", Number(e.target.value))} /></Field>
        </div>
        <div className="flex items-center gap-3">
          <Button variant="secondary" onClick={testLlm} disabled={testing}>{testing ? <Spinner /> : "连接测试"}</Button>
          {testResult && <span className="text-sm">{testResult}</span>}
        </div>
      </section>

      <section className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="font-semibold">Jupyter 内核</h2>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="内核名"><TextInput value={form.kernel.kernel_name} onChange={(e) => set("kernel", "kernel_name", e.target.value)} /></Field>
          <Field label="最大并发"><TextInput type="number" value={form.kernel.max_concurrent} onChange={(e) => set("kernel", "max_concurrent", Number(e.target.value))} /></Field>
          <Field label="执行超时(秒)"><TextInput type="number" value={form.kernel.exec_timeout} onChange={(e) => set("kernel", "exec_timeout", Number(e.target.value))} /></Field>
          <Field label="空闲回收(秒)"><TextInput type="number" value={form.kernel.idle_timeout} onChange={(e) => set("kernel", "idle_timeout", Number(e.target.value))} /></Field>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-sm text-slate-500">安全模式（禁用危险操作）</span>
          <Switch checked={form.kernel.safe_mode} onChange={(v) => set("kernel", "safe_mode", v)} />
        </div>
      </section>
    </div>
  );
}
