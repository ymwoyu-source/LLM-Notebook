import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Clock } from "lucide-react";
import { type Post, type Tag } from "@/api/types";
import { Badge } from "./ui";

function fmtDate(iso?: string | null) {
  if (!iso) return "";
  return new Date(iso).toLocaleDateString("zh-CN", { year: "numeric", month: "short", day: "numeric" });
}

// 文章卡片：单元格式，等宽元信息 + 显示体标题 + hover 琥珀
export function PostCard({ post }: { post: Post }) {
  return (
    <article className="card card-hover group overflow-hidden">
      {post.cover_url && (
        <Link to={`/posts/${post.slug}`} className="block aspect-[16/9] overflow-hidden bg-slate-100 dark:bg-slate-800">
          <img src={post.cover_url} alt="" loading="lazy" className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-[1.04]" />
        </Link>
      )}
      <div className="p-5">
        <div className="mb-2.5 flex items-center gap-2 font-mono text-xs text-slate-400">
          <time>{fmtDate(post.published_at || post.created_at)}</time>
          <span className="text-slate-300 dark:text-slate-600">·</span>
          <span className="inline-flex items-center gap-1"><Clock size={12} />{post.reading_minutes} 分钟</span>
          {post.status === "draft" && <Badge variant="warning">草稿</Badge>}
        </div>
        <h3 className="font-display text-lg font-semibold leading-snug">
          <Link to={`/posts/${post.slug}`} className="text-ink transition-colors group-hover:text-brand-700 dark:text-slate-50 dark:group-hover:text-brand-300">
            {post.title}
          </Link>
        </h3>
        {post.summary && <p className="mt-2 line-clamp-2 text-sm leading-relaxed text-slate-500 dark:text-slate-400">{post.summary}</p>}
        {post.tags && post.tags.length > 0 && (
          <div className="mt-3.5 flex flex-wrap gap-1.5">
            {post.tags.map((t) => (
              <Link
                key={t.id}
                to={`/tags?tag=${encodeURIComponent(t.name)}`}
                className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-500 transition hover:bg-brand-500/10 hover:text-brand-700 dark:bg-slate-800 dark:text-slate-400 dark:hover:text-brand-300"
              >
                #{t.name}
              </Link>
            ))}
          </div>
        )}
      </div>
    </article>
  );
}

// 侧栏：关于 + 统计 + 热门 + 标签云
export function Sidebar({
  about,
  popular,
  tags,
  stats,
}: {
  about?: { title: string; content: string };
  popular?: Post[];
  tags?: Tag[];
  stats?: { posts: number; views: number };
}) {
  return (
    <aside className="space-y-5">
      {about && (
        <div className="card p-5">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-ink font-display text-lg font-bold text-brand-400 dark:bg-slate-50 dark:text-brand-600">
              {about.title.slice(0, 1)}
            </div>
            <div>
              <div className="font-display font-semibold text-ink dark:text-slate-50">{about.title}</div>
              {stats && (
                <div className="mt-0.5 flex gap-3 font-mono text-xs text-slate-400">
                  <span>{stats.posts} 篇</span>
                  <span>{stats.views} 阅读</span>
                </div>
              )}
            </div>
          </div>
          <p className="mt-3 line-clamp-4 text-sm leading-relaxed text-slate-500 dark:text-slate-400">{about.content}</p>
        </div>
      )}
      {popular && popular.length > 0 && (
        <div className="card p-5">
          <div className="eyebrow mb-3.5">热门文章</div>
          <ol className="space-y-3">
            {popular.map((p, i) => (
              <li key={p.id} className="flex gap-3">
                <span className="font-mono text-sm font-semibold text-brand-500/70">{String(i + 1).padStart(2, "0")}</span>
                <Link to={`/posts/${p.slug}`} className="line-clamp-2 flex-1 text-sm text-slate-600 transition-colors hover:text-brand-700 dark:text-slate-300 dark:hover:text-brand-300">
                  {p.title}
                </Link>
              </li>
            ))}
          </ol>
        </div>
      )}
      {tags && tags.length > 0 && <TagCloud tags={tags} />}
    </aside>
  );
}

export function TagCloud({ tags }: { tags: Tag[] }) {
  return (
    <div className="card p-5">
      <div className="eyebrow mb-3.5">标签</div>
      <div className="flex flex-wrap gap-2">
        {tags.map((t) => (
          <Link
            key={t.id}
            to={`/tags?tag=${encodeURIComponent(t.name)}`}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1 text-sm text-slate-600 transition hover:border-brand-300 hover:bg-brand-500/5 hover:text-brand-700 dark:border-slate-700 dark:text-slate-300 dark:hover:border-brand-700 dark:hover:text-brand-300"
          >
            #{t.name}
            <span className="font-mono text-xs text-slate-400">{t.count}</span>
          </Link>
        ))}
      </div>
    </div>
  );
}

// 文章目录（TOC）
export function Toc({ markdown }: { markdown: string }) {
  const [headings, setHeadings] = useState<{ id: string; text: string; level: number }[]>([]);
  const [active, setActive] = useState("");

  useEffect(() => {
    const hs: { id: string; text: string; level: number }[] = [];
    let inCode = false;
    markdown.split("\n").forEach((line) => {
      if (/^```/.test(line)) inCode = !inCode;
      if (inCode) return;
      const m = /^(#{2,3})\s+(.*)$/.exec(line);
      if (m) {
        const text = m[2].replace(/[*_`]/g, "").trim();
        const id = text.toLowerCase().replace(/[^\w\u4e00-\u9fa5]+/g, "-").replace(/^-|-$/g, "") || `h-${hs.length}`;
        hs.push({ id, text, level: m[1].length });
      }
    });
    setHeadings(hs);
  }, [markdown]);

  useEffect(() => {
    if (headings.length === 0) return;
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (e.isIntersecting) setActive(e.target.id);
        });
      },
      { rootMargin: "-80px 0px -70% 0px" }
    );
    headings.forEach((h) => {
      const el = document.getElementById(h.id);
      if (el) observer.observe(el);
    });
    return () => observer.disconnect();
  }, [headings]);

  if (headings.length < 2) return null;

  return (
    <nav className="text-sm">
      <div className="eyebrow mb-3">目录</div>
      <ul className="space-y-1 border-l border-slate-200 dark:border-slate-800">
        {headings.map((h) => (
          <li key={h.id}>
            <a
              href={`#${h.id}`}
              onClick={(e) => {
                e.preventDefault();
                document.getElementById(h.id)?.scrollIntoView({ behavior: "smooth" });
              }}
              className={`-ml-px block border-l-2 py-1 transition-colors ${
                h.level === 3 ? "pl-6" : "pl-4"
              } ${
                active === h.id
                  ? "border-brand-500 font-medium text-brand-700 dark:text-brand-300"
                  : "border-transparent text-slate-500 hover:text-ink dark:text-slate-400 dark:hover:text-slate-200"
              }`}
            >
              {h.text}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}

// 阅读进度条
export function ReadingProgress() {
  const [pct, setPct] = useState(0);
  useEffect(() => {
    const onScroll = () => {
      const h = document.documentElement;
      const total = h.scrollHeight - h.clientHeight;
      setPct(total > 0 ? (h.scrollTop / total) * 100 : 0);
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
    return () => window.removeEventListener("scroll", onScroll);
  }, []);
  return <div className="reading-progress" style={{ width: `${pct}%` }} />;
}
