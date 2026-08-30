import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { ChevronRight, ChevronLeft, ArrowRight, Eye, Calendar, Notebook as NotebookIcon, Search as SearchIcon, Clock } from "lucide-react";
import { postsApi } from "@/api/posts";
import { notebooksApi } from "@/api/notebooks";
import { type Post, type Tag, type Page } from "@/api/types";
import { useAsync, useDebounce } from "@/hooks/useAsync";
import { useAuthStore } from "@/store/authStore";
import { SiteHeader, SiteFooter, Pagination } from "@/components/layout";
import { PostCard, Sidebar, Toc, ReadingProgress } from "@/components/blog";
import { NotebookView } from "@/components/notebook";
import { MarkdownView } from "@/components/markdown";
import { Button, EmptyState, Spinner } from "@/components/ui";
import { splitContent } from "@/lib/content";
import { cn } from "@/lib/utils";

const PAGE_SIZE = 10;

function fmtDate(iso?: string | null) {
  if (!iso) return "";
  return new Date(iso).toLocaleDateString("zh-CN", { year: "numeric", month: "short", day: "numeric" });
}

function Shell({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col">
      <SiteHeader />
      <div className="flex-1">{children}</div>
      <SiteFooter />
    </div>
  );
}

// 搜索结果关键词高亮
function Highlight({ text, term }: { text: string; term: string }) {
  if (!term) return <>{text}</>;
  const safe = term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const parts = text.split(new RegExp(`(${safe})`, "ig"));
  return (
    <>
      {parts.map((part, i) =>
        part.toLowerCase() === term.toLowerCase() ? (
          <mark key={i} className="rounded bg-brand-200 px-0.5 text-ink dark:bg-brand-500/30 dark:text-slate-50">{part}</mark>
        ) : (
          <span key={i}>{part}</span>
        )
      )}
    </>
  );
}

// 签名首屏：一个"会跑的笔记本单元格"
function Hero() {
  const { siteInfo } = useAuthStore();
  const title = siteInfo?.site_title || "把 Jupyter 当作服务的 AI 博客";
  const desc = siteInfo?.site_description || "从一句灵感出发，流式生成结构化文章；正文里内嵌的代码，读者能在浏览器中直接运行并查看输出。";
  return (
    <section className="relative overflow-hidden border-b border-slate-200/70 [background-image:radial-gradient(circle_at_1px_1px,rgb(203_213_225/.5)_1px,transparent_0)] [background-size:22px_22px] dark:border-slate-800 dark:[background-image:radial-gradient(circle_at_1px_1px,rgb(51_65_85/.35)_1px,transparent_0)]">
      <div className="container-page grid items-center gap-12 py-16 md:grid-cols-[1.05fr_1fr] md:py-24">
        <div className="animate-fade-up">
          <div className="eyebrow">自托管 · AI 写作 · 可执行笔记本</div>
          <h1 className="mt-5 font-display text-4xl font-bold leading-[1.12] tracking-tightest text-ink sm:text-[3.25rem] dark:text-slate-50">
            {title}
          </h1>
          <p className="mt-5 max-w-md text-[17px] leading-relaxed text-slate-500 dark:text-slate-400">{desc}</p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link to="/archive">
              <Button size="lg">开始阅读 <ChevronRight size={16} /></Button>
            </Link>
            <Link to="/admin">
              <Button size="lg" variant="secondary">进入后台</Button>
            </Link>
          </div>
        </div>

        {/* 右侧：live notebook cell */}
        <div className="card animate-fade-up overflow-hidden font-mono text-[13px]" style={{ animationDelay: "120ms" }}>
          <div className="flex items-center gap-2 border-b border-slate-200/80 bg-slate-50 px-4 py-2.5 dark:border-slate-800 dark:bg-slate-800/50">
            <span className="flex gap-1.5">
              <span className="kernel-dot bg-red-400" />
              <span className="kernel-dot bg-amber-400" />
              <span className="kernel-dot bg-emerald-400" />
            </span>
            <span className="ml-2 text-xs text-slate-400">welcome.ipynb</span>
            <span className="ml-auto inline-flex items-center gap-1.5 text-xs text-emerald-600 dark:text-emerald-400">
              <span className="kernel-dot animate-pulse bg-emerald-500" /> idle
            </span>
          </div>
          <div className="space-y-3 p-4">
            <div>
              <div className="text-brand-600 dark:text-brand-400">In&nbsp;[1]:</div>
              <div className="mt-0.5 text-slate-700 dark:text-slate-200">idea = <span className="text-emerald-600 dark:text-emerald-400">"用一节课讲清注意力机制"</span></div>
            </div>
            <div>
              <div className="text-brand-600 dark:text-brand-400">In&nbsp;[2]:</div>
              <div className="mt-0.5 text-slate-700 dark:text-slate-200">post = llm.<span className="text-sky-600 dark:text-sky-400">write</span>(idea, cells=<span className="text-purple-600 dark:text-purple-400">True</span>)<span className="stream-cursor" /></div>
            </div>
            <div className="rounded-xl border border-slate-200/80 bg-slate-50/80 p-3 dark:border-slate-800 dark:bg-slate-900/60">
              <div className="text-slate-400">Out&nbsp;[2]:</div>
              <div className="mt-1.5 font-sans">
                <div className="font-display text-sm font-semibold text-ink dark:text-slate-100">注意力机制，一次讲清</div>
                <div className="mt-1 flex items-center gap-2 text-[11px] text-slate-400">
                  <span>#Transformer</span><span>#LLM</span>
                </div>
                <div className="mt-2.5 flex items-end gap-1" aria-hidden>
                  {[38, 62, 45, 80, 55, 92, 70].map((h, i) => (
                    <span key={i} className="w-3 rounded-t bg-brand-400/70 dark:bg-brand-500/60" style={{ height: `${h * 0.4}px` }} />
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

// 热门推荐：借用笔记本执行序号（In[01]）作排名，配「阅读热度条」呼应首屏 kernel 信号柱
function HotSection({ posts }: { posts: Post[] }) {
  if (posts.length === 0) return null;
  const top = posts.slice(0, 6);
  const max = top[0]?.view_count || 1;
  return (
    <section className="border-b border-slate-200/70 bg-brand-50/40 dark:border-slate-800 dark:bg-slate-900/40">
      <div className="container-page py-12">
        <div className="mb-7 flex items-end justify-between gap-4">
          <div>
            <div className="eyebrow">热门推荐</div>
            <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">读者最常打开的几篇 —— 按阅读量排序</p>
          </div>
          <Link
            to="/archive"
            className="group/all inline-flex shrink-0 items-center gap-1 text-sm font-medium text-brand-700 transition-colors hover:text-brand-800 dark:text-brand-400 dark:hover:text-brand-300"
          >
            全部文章 <ChevronRight size={15} className="transition-transform group-hover/all:translate-x-0.5" />
          </Link>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {top.map((p, i) => {
            const heat = Math.max(10, Math.round((p.view_count / max) * 100));
            return (
              <Link key={p.id} to={`/posts/${p.slug}`} className="card card-hover group flex flex-col gap-3 p-4">
                <div className="flex items-center justify-between">
                  <span
                    className={cn(
                      "font-mono text-xs font-semibold tabular-nums",
                      i < 3 ? "text-brand-600 dark:text-brand-400" : "text-slate-400 dark:text-slate-500"
                    )}
                  >
                    In[{String(i + 1).padStart(2, "0")}]
                  </span>
                  <span className="inline-flex items-center gap-1 font-mono text-xs tabular-nums text-slate-400">
                    <Eye size={12} /> {p.view_count.toLocaleString()}
                  </span>
                </div>
                <div className="line-clamp-2 font-display text-[15px] font-semibold leading-snug text-ink transition-colors group-hover:text-brand-700 dark:text-slate-100 dark:group-hover:text-brand-300">
                  {p.title}
                </div>
                <div className="mt-auto h-1 overflow-hidden rounded-full bg-slate-200/70 dark:bg-slate-800" aria-hidden>
                  <div className="h-full rounded-full bg-gradient-to-r from-brand-500 to-brand-400" style={{ width: `${heat}%` }} />
                </div>
              </Link>
            );
          })}
        </div>
      </div>
    </section>
  );
}

export function HomePage() {
  const { siteInfo } = useAuthStore();
  const [page, setPage] = useState(1);
  const { data, loading } = useAsync(() => postsApi.list({ page, page_size: PAGE_SIZE }), [page]);
  const { data: tags } = useAsync(() => postsApi.tags(), []);
  // 热门推荐：按浏览量降序取前 6，供首页「热门推荐」栏目与侧栏共用（后端 sort 仅接受 view_count）
  const { data: popular } = useAsync(() => postsApi.list({ page: 1, page_size: 6, sort: "view_count" }), []);
  const { data: about } = useAsync(async () => {
    try {
      return await postsApi.get("about");
    } catch {
      return null;
    }
  }, []);

  return (
    <Shell>
      <Hero />
      <HotSection posts={popular?.items || []} />
      <div className="container-page grid gap-10 py-14 lg:grid-cols-[1fr_300px]">
        <div>
          <div className="eyebrow mb-6">最新文章</div>
          {loading && (
            <div className="grid gap-5 sm:grid-cols-2">
              {Array.from({ length: 4 }).map((_, i) => (
                <div key={i} className="card h-52 p-5">
                  <div className="skeleton h-3 w-24" />
                  <div className="skeleton mt-4 h-5 w-3/4" />
                  <div className="skeleton mt-2 h-3 w-full" />
                  <div className="skeleton mt-2 h-3 w-2/3" />
                </div>
              ))}
            </div>
          )}
          {!loading && data && data.items.length === 0 && (
            <EmptyState title="还没有文章" hint="登录后台，用「灵感工坊」把一句话变成第一篇文章。" action={<Link to="/admin"><Button size="sm">去创建</Button></Link>} />
          )}
          {!loading && data && data.items.length > 0 && (
            <>
              <div className="grid gap-5 sm:grid-cols-2">
                {data.items.map((p) => (
                  <PostCard key={p.id} post={p} />
                ))}
              </div>
              <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onChange={setPage} />
            </>
          )}
        </div>
        <div className="lg:sticky lg:top-20 lg:self-start">
          <Sidebar
            about={about ? { title: siteInfo?.author_name || "博主", content: about.content_md || "" } : undefined}
            popular={popular?.items.slice(0, 5)}
            tags={tags?.slice(0, 14)}
          />
        </div>
      </div>
    </Shell>
  );
}

export function PostPage() {
  const { slug = "" } = useParams();
  const navigate = useNavigate();
  const { siteInfo } = useAuthStore();
  const { data: post, loading } = useAsync(() => postsApi.get(slug), [slug]);

  const segments = useMemo(() => splitContent(post?.content_md || ""), [post]);
  const nbIds = useMemo(() => segments.filter((s) => s.type === "notebook").map((s) => Number(s.value)), [segments]);
  const { data: notebooks } = useAsync(async () => {
    if (nbIds.length === 0) return {} as Record<number, any>;
    const list = await Promise.all(nbIds.map((id) => notebooksApi.get(id).catch(() => null)));
    const map: Record<number, any> = {};
    list.forEach((nb) => nb && (map[nb.id] = nb));
    return map;
  }, [nbIds.join(",")]);

  if (loading) return <Shell><div className="flex h-[50vh] justify-center pt-20"><Spinner size={28} /></div></Shell>;
  if (!post) return <Shell><div className="container-page py-20"><EmptyState title="文章不存在" action={<Button size="sm" variant="secondary" onClick={() => navigate("/")}>回首页</Button>} /></div></Shell>;

  const isAdmin = !!siteInfo?.is_admin;
  const allowExec = !!siteInfo?.allow_guest_exec;

  return (
    <Shell>
      <ReadingProgress />
      <article className="container-page py-10">
        <div className="mx-auto max-w-prose">
          <div className="flex items-center gap-2 font-mono text-xs text-slate-400">
            <time>{fmtDate(post.published_at || post.created_at)}</time>
            {post.category && <><span>·</span><span>{post.category.name}</span></>}
          </div>
          <h1 className="mt-3 font-display text-3xl font-bold leading-tight tracking-tight text-ink sm:text-[2.5rem] sm:leading-[1.15] dark:text-slate-50">{post.title}</h1>
          {post.summary && <p className="mt-4 text-lg leading-relaxed text-slate-500 dark:text-slate-400">{post.summary}</p>}
          <div className="mt-5 flex flex-wrap items-center gap-3 border-b border-slate-200/80 pb-5 text-sm text-slate-400 dark:border-slate-800">
            <span className="inline-flex items-center gap-1.5"><Eye size={15} />{post.view_count}</span>
            <span className="inline-flex items-center gap-1.5"><Calendar size={15} />{fmtDate(post.published_at || post.created_at)}</span>
            <span className="inline-flex items-center gap-1.5"><Clock size={15} />{post.reading_minutes} 分钟读完</span>
            {post.status === "draft" && <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-700 dark:bg-amber-950/50 dark:text-amber-400">草稿</span>}
            {post.tags?.map((t) => (
              <Link key={t.id} to={`/tags?tag=${encodeURIComponent(t.name)}`} className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-500 transition hover:bg-brand-500/10 hover:text-brand-700 dark:bg-slate-800 dark:text-slate-400 dark:hover:text-brand-300">#{t.name}</Link>
            ))}
            {isAdmin && (
              <button onClick={() => navigate(`/admin/posts/${post.id}/edit`)} className="ml-auto inline-flex items-center gap-1 text-brand-700 hover:underline dark:text-brand-400">编辑 <ArrowRight size={13} /></button>
            )}
          </div>
        </div>

        <div className="mt-10 grid gap-10 lg:grid-cols-[1fr_220px]">
          <div className="mx-auto min-w-0 max-w-prose w-full">
            {segments.map((seg, i) => {
              const nb = notebooks ? notebooks[Number(seg.value)] : undefined;
              return seg.type === "markdown" ? (
                <MarkdownView key={`m${i}`} content={seg.value} />
              ) : nb ? (
                <NotebookView key={`nb${i}`} notebook={nb} allowExec={allowExec} isAdmin={isAdmin} />
              ) : (
                <div key={`nb${i}`} className="my-6 rounded-xl border border-dashed border-slate-300 p-4 text-sm text-slate-400 dark:border-slate-700">
                  <NotebookIcon size={16} className="mr-1 inline" /> 笔记本 #{seg.value} 不可用
                </div>
              );
            })}

            {/* 上一篇 / 下一篇 */}
            {(post.prev_post || post.next_post) && (
              <nav className="mt-14 grid gap-4 border-t border-slate-200/80 pt-8 sm:grid-cols-2 dark:border-slate-800">
                {post.prev_post ? (
                  <Link to={`/posts/${post.prev_post.slug}`} className="card card-hover group flex items-center gap-3 p-4">
                    <ChevronLeft size={18} className="shrink-0 text-slate-400 transition group-hover:text-brand-500" />
                    <div className="min-w-0">
                      <div className="font-mono text-[11px] uppercase tracking-wide text-slate-400">上一篇</div>
                      <div className="truncate text-sm font-medium text-ink dark:text-slate-100">{post.prev_post.title}</div>
                    </div>
                  </Link>
                ) : <span />}
                {post.next_post && (
                  <Link to={`/posts/${post.next_post.slug}`} className="card card-hover group flex items-center justify-end gap-3 p-4 text-right">
                    <div className="min-w-0">
                      <div className="font-mono text-[11px] uppercase tracking-wide text-slate-400">下一篇</div>
                      <div className="truncate text-sm font-medium text-ink dark:text-slate-100">{post.next_post.title}</div>
                    </div>
                    <ChevronRight size={18} className="shrink-0 text-slate-400 transition group-hover:text-brand-500" />
                  </Link>
                )}
              </nav>
            )}
          </div>
          <div className="hidden lg:block">
            <div className="sticky top-20">
              <Toc markdown={post.content_md || ""} />
            </div>
          </div>
        </div>
      </article>
    </Shell>
  );
}

export function ArchivePage() {
  // 归档需聚合全部已发布文章：后端单页上限 100，这里分页拉全量。
  // 显式 status=published，避免管理员登录态把草稿/归档文章混入公开归档。
  const { data, loading } = useAsync(async () => {
    const first = await postsApi.list({ page: 1, page_size: 100, status: "published" });
    let items = first.items;
    let page = 2;
    while (items.length < first.total && page <= 50) {
      const next = await postsApi.list({ page, page_size: 100, status: "published" });
      if (!next.items.length) break;
      items = items.concat(next.items);
      page += 1;
    }
    return { items, total: first.total };
  }, []);

  const groups = useMemo(() => {
    const map = new Map<string, Post[]>();
    (data?.items || []).forEach((p) => {
      const d = new Date(p.published_at || p.created_at || "");
      const key = `${d.getFullYear()}`;
      if (!map.has(key)) map.set(key, []);
      map.get(key)!.push(p);
    });
    return Array.from(map.entries()).sort((a, b) => +b[0] - +a[0]);
  }, [data]);

  return (
    <Shell>
      <div className="container-page max-w-3xl py-14">
        <div className="eyebrow">归档</div>
        <h1 className="mt-3 font-display text-3xl font-bold text-ink dark:text-slate-50">全部文章 <span className="font-mono text-base font-normal text-slate-400">/ {data?.total ?? 0}</span></h1>
        {loading && <div className="mt-10 flex justify-center"><Spinner /></div>}
        <div className="mt-10 space-y-12">
          {groups.map(([year, items]) => (
            <div key={year}>
              <div className="mb-4 flex items-center gap-3">
                <span className="font-mono text-sm font-semibold text-brand-600 dark:text-brand-400">{year}</span>
                <span className="h-px flex-1 bg-slate-200 dark:bg-slate-800" />
                <span className="font-mono text-xs text-slate-400">{items.length} 篇</span>
              </div>
              <ul className="space-y-1">
                {items.map((p) => (
                  <li key={p.id}>
                    <Link to={`/posts/${p.slug}`} className="group flex items-baseline gap-4 rounded-lg px-2 py-2.5 transition hover:bg-slate-50 dark:hover:bg-slate-800/50">
                      <span className="w-14 shrink-0 font-mono text-xs text-slate-400">
                        {new Date(p.published_at || p.created_at || "").toLocaleDateString("zh-CN", { month: "2-digit", day: "2-digit" })}
                      </span>
                      <span className="kernel-dot shrink-0 translate-y-[-1px] rounded-full bg-brand-400 transition-transform group-hover:scale-150" />
                      <span className="font-medium text-slate-700 transition-colors group-hover:text-brand-700 dark:text-slate-200 dark:group-hover:text-brand-300">{p.title}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
        {data && data.items.length === 0 && !loading && <EmptyState title="还没有文章" />}
      </div>
    </Shell>
  );
}

export function TagPage() {
  const [params] = useSearchParams();
  const active = params.get("tag");
  const { data: tags } = useAsync(() => postsApi.tags(), []);
  const [page, setPage] = useState(1);
  const { data: posts, loading: postsLoading } = useAsync(
    () => (active ? postsApi.list({ page, page_size: PAGE_SIZE, tag: active, status: "published" }) : Promise.resolve({ items: [], total: 0, page: 1, page_size: PAGE_SIZE } as Page<Post>)),
    [active, page]
  );

  return (
    <Shell>
      <div className="container-page grid gap-10 py-14 lg:grid-cols-[260px_1fr]">
        <div>
          <div className="eyebrow mb-4">标签</div>
          <div className="no-scrollbar flex flex-wrap gap-2 lg:flex-col lg:items-start">
            {(tags || []).map((t) => (
              <Link
                key={t.id}
                to={`/tags?tag=${encodeURIComponent(t.name)}`}
                className={cn(
                  "inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm transition",
                  active === t.name
                    ? "bg-ink font-medium text-white dark:bg-slate-50 dark:text-slate-900"
                    : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                )}
              >
                #{t.name}
                <span className={cn("font-mono text-xs", active === t.name ? "text-white/60 dark:text-slate-500" : "text-slate-400")}>{t.count}</span>
              </Link>
            ))}
          </div>
        </div>
        <div>
          {!active && <EmptyState title="选择一个标签" hint="从左侧标签查看相关文章。" />}
          {active && <div className="eyebrow mb-6">#{active}</div>}
          {active && postsLoading && (
            <div className="flex justify-center py-16"><Spinner size={26} /></div>
          )}
          {active && !postsLoading && posts && posts.items.length === 0 && (
            <EmptyState title="该标签下暂无文章" hint="换个标签看看，或在后台为文章添加此标签。" />
          )}
          {active && !postsLoading && (
            <div className="grid gap-5 sm:grid-cols-2">
              {posts?.items.map((p) => <PostCard key={p.id} post={p} />)}
            </div>
          )}
          {active && posts && posts.items.length > 0 && (
            <Pagination page={page} pageSize={PAGE_SIZE} total={posts.total} onChange={setPage} />
          )}
        </div>
      </div>
    </Shell>
  );
}

export function SearchPage() {
  const [params] = useSearchParams();
  const initial = params.get("q") || "";
  const [keyword, setKeyword] = useState(initial);
  const debounced = useDebounce(keyword, 300);
  const [page, setPage] = useState(1);
  useEffect(() => setPage(1), [debounced]);
  const { data, loading } = useAsync(
    () => (debounced ? postsApi.search(debounced, page) : Promise.resolve(null as Page<Post> | null)),
    [debounced, page]
  );
  // 未输入关键词时，默认展示最热门的 Top10
  const { data: hot } = useAsync(
    () => (debounced ? Promise.resolve(null as Page<Post> | null) : postsApi.list({ page: 1, page_size: 10, sort: "view_count" })),
    [debounced]
  );

  return (
    <Shell>
      <div className="container-page max-w-3xl py-14">
        <div className="eyebrow">搜索</div>
        <h1 className="mt-3 font-display text-3xl font-bold text-ink dark:text-slate-50">查找文章</h1>
        <div className="relative mt-6">
          <SearchIcon size={18} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-slate-400" />
          <input
            autoFocus
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            placeholder="输入关键词，输入即搜索…"
            className="w-full rounded-xl border border-slate-200 bg-white py-3 pl-11 pr-4 text-sm shadow-sm transition focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
          />
        </div>
        {loading && <div className="mt-10 flex justify-center"><Spinner /></div>}
        {!loading && debounced && (
          <div className="mt-8">
            <div className="mb-4 font-mono text-sm text-slate-400">找到 {data?.total ?? 0} 篇「{debounced}」</div>
            {(data?.items.length ?? 0) === 0 ? (
              <EmptyState title="没有找到匹配的文章" hint="试试其他关键词，或浏览归档与标签" />
            ) : (
              <div className="space-y-3">
                {(data?.items || []).map((p) => (
                  <Link key={p.id} to={`/posts/${p.slug}`} className="card card-hover block p-5">
                    <h3 className="font-display text-base font-semibold text-ink dark:text-slate-100"><Highlight text={p.title} term={debounced} /></h3>
                    <p className="mt-1.5 line-clamp-2 text-sm text-slate-500 dark:text-slate-400"><Highlight text={p.summary || ""} term={debounced} /></p>
                  </Link>
                ))}
              </div>
            )}
            {data && <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onChange={setPage} />}
          </div>
        )}
        {!loading && !debounced && (
          <div className="mt-8">
            <div className="eyebrow mb-4">热门文章 Top 10</div>
            <ol className="space-y-2.5">
              {(hot?.items || []).map((p, i) => {
                const max = hot?.items[0]?.view_count || 1;
                const heat = Math.max(10, Math.round((p.view_count / max) * 100));
                return (
                  <li key={p.id}>
                    <Link to={`/posts/${p.slug}`} className="card card-hover group flex items-center gap-4 p-4">
                      <span
                        className={cn(
                          "w-14 shrink-0 font-mono text-xs font-semibold tabular-nums",
                          i < 3 ? "text-brand-600 dark:text-brand-400" : "text-slate-400 dark:text-slate-500"
                        )}
                      >
                        In[{String(i + 1).padStart(2, "0")}]
                      </span>
                      <div className="min-w-0 flex-1">
                        <h3 className="truncate font-display text-base font-semibold text-ink transition-colors group-hover:text-brand-700 dark:text-slate-100 dark:group-hover:text-brand-300">{p.title}</h3>
                        <p className="mt-0.5 line-clamp-1 text-sm text-slate-500 dark:text-slate-400">{p.summary}</p>
                      </div>
                      <div className="hidden w-24 shrink-0 sm:block" aria-hidden>
                        <div className="h-1 overflow-hidden rounded-full bg-slate-200/70 dark:bg-slate-800">
                          <div className="h-full rounded-full bg-gradient-to-r from-brand-500 to-brand-400" style={{ width: `${heat}%` }} />
                        </div>
                      </div>
                      <span className="inline-flex w-16 shrink-0 items-center justify-end gap-1 font-mono text-xs tabular-nums text-slate-400">
                        <Eye size={12} /> {p.view_count.toLocaleString()}
                      </span>
                    </Link>
                  </li>
                );
              })}
            </ol>
          </div>
        )}
      </div>
    </Shell>
  );
}

export function AboutPage() {
  const { siteInfo } = useAuthStore();
  const { data: post, loading } = useAsync(async () => {
    try {
      return await postsApi.get("about");
    } catch {
      return null;
    }
  }, []);
  const { data: counts } = useAsync(async () => {
    const [list, tags] = await Promise.all([postsApi.list({ page: 1, page_size: 1 }), postsApi.tags()]);
    return { posts: list.total, tags: tags.length };
  }, []);

  return (
    <Shell>
      <div className="container-page max-w-prose py-16">
        {loading && <div className="flex justify-center pt-10"><Spinner /></div>}
        <div className="flex flex-col items-center text-center">
          <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-ink font-display text-2xl font-bold text-brand-400 dark:bg-slate-50 dark:text-brand-600">
            {(siteInfo?.author_name || "博").slice(0, 1)}
          </div>
          <h1 className="mt-5 font-display text-3xl font-bold text-ink dark:text-slate-50">{siteInfo?.author_name || "关于"}</h1>
          {siteInfo?.author_bio && <p className="mt-2 max-w-md text-slate-500 dark:text-slate-400">{siteInfo.author_bio}</p>}
          {counts && (
            <div className="mt-5 flex gap-8 font-mono text-sm text-slate-400">
              <span><b className="mr-1 font-display text-lg text-ink dark:text-slate-100">{counts.posts}</b>文章</span>
              <span><b className="mr-1 font-display text-lg text-ink dark:text-slate-100">{counts.tags}</b>标签</span>
            </div>
          )}
        </div>
        <div className="mt-10">
          {post ? <MarkdownView content={post.content_md || ""} /> : <p className="text-center text-slate-400">后台创建一篇 slug 为 <code className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-sm dark:bg-slate-800">about</code> 的文章，内容将展示在这里。</p>}
        </div>
      </div>
    </Shell>
  );
}
