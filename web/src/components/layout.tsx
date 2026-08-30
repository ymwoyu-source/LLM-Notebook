import { useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  Moon,
  Sun,
  Monitor,
  LogOut,
  PenLine,
  Sparkles,
  BookOpen,
  Settings as SettingsIcon,
  Home,
  LayoutDashboard,
  Menu,
  X,
  LogIn,
  ChevronLeft,
  ChevronRight,
  Bot,
} from "lucide-react";
import { useThemeStore } from "@/store/themeStore";
import { useAuthStore } from "@/store/authStore";

// 分段式主题切换：亮 / 暗 / 跟随系统 —— 当前态一目了然，直接点选（优于循环按钮）
const THEME_OPTS: Array<{ value: "light" | "dark" | "system"; Icon: any; label: string }> = [
  { value: "light", Icon: Sun, label: "亮色" },
  { value: "dark", Icon: Moon, label: "暗色" },
  { value: "system", Icon: Monitor, label: "跟随系统" },
];

function ThemeToggle({ compact = false }: { compact?: boolean }) {
  const { theme, setTheme } = useThemeStore();
  return (
    <div
      role="group"
      aria-label="主题切换"
      className={`flex items-center gap-0.5 rounded-xl border border-slate-200/80 bg-white/70 p-0.5 backdrop-blur dark:border-slate-700/70 dark:bg-slate-800/50 ${
        compact ? "" : ""
      }`}
    >
      {THEME_OPTS.map(({ value, Icon, label }) => {
        const active = theme === value;
        return (
          <button
            key={value}
            onClick={() => setTheme(value)}
            aria-pressed={active}
            title={label}
            className={`rounded-[9px] p-1.5 transition-all ${
              active
                ? "bg-brand-500/15 text-brand-700 shadow-sm dark:bg-brand-500/20 dark:text-brand-300"
                : "text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
            }`}
          >
            <Icon size={15} />
          </button>
        );
      })}
    </div>
  );
}

// 品牌字标：等宽提示符 + 显示字体
function Wordmark({ title }: { title: string }) {
  return (
    <Link to="/" className="group flex items-center gap-2.5">
      <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-ink font-mono text-sm font-semibold text-brand-400 shadow-sm dark:bg-slate-50 dark:text-brand-600">
        ▸_
      </span>
      <span className="font-display text-[17px] font-bold tracking-tight text-ink dark:text-slate-50">{title}</span>
    </Link>
  );
}

const NAV = [
  ["/", "首页"],
  ["/archive", "归档"],
  ["/tags", "标签"],
  ["/search", "搜索"],
  ["/about", "关于"],
];

export function SiteHeader() {
  const { user, siteInfo } = useAuthStore();
  const title = siteInfo?.site_title || "LLM Notebook";
  const [open, setOpen] = useState(false);

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200/70 bg-paper/80 backdrop-blur-md dark:border-slate-800/80 dark:bg-paper-dark/80">
      <div className="container-page flex h-16 items-center justify-between">
        <Wordmark title={title} />

        <nav className="hidden items-center gap-7 md:flex">
          {NAV.map(([to, label]) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `relative py-1 text-sm font-medium transition-colors ${
                  isActive ? "text-ink dark:text-slate-50" : "text-slate-500 hover:text-ink dark:text-slate-400 dark:hover:text-slate-100"
                }`
              }
            >
              {({ isActive }) => (
                <>
                  {label}
                  <span
                    className={`absolute -bottom-0.5 left-0 h-0.5 rounded-full bg-brand-500 transition-all duration-300 ${
                      isActive ? "w-full" : "w-0"
                    }`}
                  />
                </>
              )}
            </NavLink>
          ))}
        </nav>

        <div className="flex items-center gap-2">
          <ThemeToggle />
          <Link
            to={user ? "/admin" : "/admin/login"}
            className="hidden items-center gap-1.5 rounded-xl bg-ink px-3.5 py-2 text-sm font-medium text-white transition hover:bg-ink-soft sm:inline-flex dark:bg-slate-50 dark:text-slate-900 dark:hover:bg-white"
          >
            {user ? <LayoutDashboard size={15} /> : <LogIn size={15} />}
            {user ? "后台" : "登录"}
          </Link>
          <button
            onClick={() => setOpen((v) => !v)}
            aria-label="菜单"
            aria-expanded={open}
            className="rounded-xl border border-slate-200/80 bg-white/70 p-2 text-slate-600 md:hidden dark:border-slate-700/70 dark:bg-slate-800/50 dark:text-slate-300"
          >
            {open ? <X size={18} /> : <Menu size={18} />}
          </button>
        </div>
      </div>

      {/* 移动端菜单 */}
      {open && (
        <div className="animate-slide-down border-t border-slate-200/70 bg-paper px-5 pb-4 pt-2 md:hidden dark:border-slate-800 dark:bg-paper-dark">
          <nav className="flex flex-col">
            {NAV.map(([to, label]) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                onClick={() => setOpen(false)}
                className={({ isActive }) =>
                  `rounded-lg px-3 py-2.5 text-sm font-medium ${
                    isActive ? "bg-brand-500/10 text-brand-700 dark:text-brand-300" : "text-slate-600 dark:text-slate-300"
                  }`
                }
              >
                {label}
              </NavLink>
            ))}
            <Link
              to={user ? "/admin" : "/admin/login"}
              onClick={() => setOpen(false)}
              className="mt-2 inline-flex items-center justify-center gap-1.5 rounded-xl bg-ink px-3.5 py-2.5 text-sm font-medium text-white dark:bg-slate-50 dark:text-slate-900"
            >
              {user ? "进入后台" : "登录"}
            </Link>
          </nav>
        </div>
      )}
    </header>
  );
}

export function SiteFooter() {
  const { siteInfo } = useAuthStore();
  const author = siteInfo?.author_name || "博主";
  return (
    <footer className="mt-20 border-t border-slate-200/80 py-10 dark:border-slate-800">
      <div className="container-page flex flex-col items-center justify-between gap-3 text-sm text-slate-400 sm:flex-row">
        <span className="flex items-center gap-2">
          <span className="font-mono text-brand-500">▸_</span>© {new Date().getFullYear()} {author}
        </span>
        <span className="font-mono text-xs">FastAPI · Jupyter · React</span>
      </div>
    </footer>
  );
}

// ------------------------------------------------ 后台布局
const adminNav: [string, string, any][] = [
  ["/admin", "仪表盘", Home],
  ["/admin/posts", "文章管理", PenLine],
  ["/admin/ideas", "灵感工坊", Sparkles],
  ["/admin/ai", "AI 工作台", Bot],
  ["/admin/notebooks", "Notebook", BookOpen],
  ["/admin/settings", "设置", SettingsIcon],
];

export function AdminLayout() {
  const { user, logout } = useAuthStore();
  const navigate = useNavigate();

  const onLogout = () => {
    logout();
    navigate("/admin/login");
  };

  return (
    <div className="flex min-h-screen bg-paper dark:bg-paper-dark">
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-slate-200/80 bg-white/60 p-4 backdrop-blur dark:border-slate-800 dark:bg-slate-900/40 md:flex">
        <Link to="/" className="mb-7 flex items-center gap-2.5 px-1">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-ink font-mono text-sm font-semibold text-brand-400 dark:bg-slate-50 dark:text-brand-600">▸_</span>
          <span className="font-display text-[15px] font-bold text-ink dark:text-slate-50">管理后台</span>
        </Link>
        <nav className="space-y-1">
          {adminNav.map(([to, label, Icon]) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/admin"}
              className={({ isActive }) =>
                `relative flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm font-medium transition ${
                  isActive
                    ? "bg-brand-500/10 text-brand-800 dark:bg-brand-500/15 dark:text-brand-200"
                    : "text-slate-500 hover:bg-slate-100 hover:text-ink dark:text-slate-400 dark:hover:bg-slate-800/60 dark:hover:text-slate-100"
                }`
              }
            >
              {({ isActive }) => (
                <>
                  {isActive && <span className="absolute left-0 top-1/2 h-5 w-1 -translate-y-1/2 rounded-r-full bg-brand-500" />}
                  <Icon size={16} />
                  {label}
                </>
              )}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto space-y-2 border-t border-slate-200/80 pt-4 dark:border-slate-800">
          <ThemeToggle compact />
          <div className="px-1 text-xs text-slate-400">
            当前登录：<span className="font-medium text-slate-600 dark:text-slate-300">{user?.display_name || user?.username}</span>
          </div>
          <button
            onClick={onLogout}
            className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-slate-500 transition hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/40 dark:hover:text-red-400"
          >
            <LogOut size={16} /> 退出登录
          </button>
        </div>
      </aside>
      <main className="flex-1 overflow-x-hidden">
        <div className="container-page max-w-5xl py-6">
          {/* 移动端顶部导航 */}
          <div className="mb-5 flex items-center gap-2">
            <div className="flex flex-1 gap-2 overflow-x-auto no-scrollbar md:hidden">
              {adminNav.map(([to, label]) => (
                <NavLink
                  key={to}
                  to={to}
                  end={to === "/admin"}
                  className={({ isActive }) =>
                    `whitespace-nowrap rounded-full px-3.5 py-1.5 text-xs font-medium ${
                      isActive ? "bg-ink text-white dark:bg-slate-50 dark:text-slate-900" : "bg-white text-slate-500 dark:bg-slate-800 dark:text-slate-300"
                    }`
                  }
                >
                  {label}
                </NavLink>
              ))}
            </div>
            <button onClick={onLogout} className="ml-auto rounded-lg p-2 text-slate-400 md:hidden" aria-label="退出登录">
              <LogOut size={16} />
            </button>
          </div>
          <Outlet />
        </div>
      </main>
    </div>
  );
}

// ------------------------------------------------ 分页
export function Pagination({
  page,
  pageSize,
  total,
  onChange,
}: {
  page: number;
  pageSize: number;
  total: number;
  onChange: (p: number) => void;
}) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  if (totalPages <= 1) return null;
  const btn =
    "inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-3.5 py-1.5 text-sm font-medium text-slate-600 transition hover:border-brand-300 hover:text-ink disabled:cursor-not-allowed disabled:opacity-40 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:border-brand-700";
  return (
    <div className="mt-10 flex items-center justify-center gap-3">
      <button disabled={page <= 1} onClick={() => onChange(page - 1)} className={btn}>
        <ChevronLeft size={15} /> 上一页
      </button>
      <span className="font-mono text-sm text-slate-400">
        {page} <span className="text-slate-300 dark:text-slate-600">/</span> {totalPages}
      </span>
      <button disabled={page >= totalPages} onClick={() => onChange(page + 1)} className={btn}>
        下一页 <ChevronRight size={15} />
      </button>
    </div>
  );
}
