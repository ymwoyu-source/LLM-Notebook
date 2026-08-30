import { type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";
import { createPortal } from "react-dom";
import { X, Inbox, Check, AlertTriangle, Info, XCircle } from "lucide-react";
import { useToastStore, type ToastType } from "@/store/toastStore";

// ------------------------------------------------ 按钮
type Variant = "primary" | "secondary" | "ghost" | "danger";
type Size = "sm" | "md" | "lg";

const VARIANTS: Record<Variant, string> = {
  primary: "bg-ink text-white hover:bg-ink-soft shadow-sm dark:bg-slate-50 dark:text-slate-900 dark:hover:bg-white",
  secondary: "border border-slate-200 bg-white text-slate-700 hover:border-slate-300 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800",
  ghost: "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800",
  danger: "bg-red-600 text-white hover:bg-red-700 shadow-sm",
};
const SIZES: Record<Size, string> = {
  sm: "px-3 py-1.5 text-xs",
  md: "px-4 py-2 text-sm",
  lg: "px-5 py-2.5 text-[15px]",
};

export function Button({
  variant = "primary",
  size = "md",
  loading,
  className = "",
  children,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: Size; loading?: boolean }) {
  return (
    <button
      {...props}
      disabled={props.disabled || loading}
      className={`inline-flex items-center justify-center gap-1.5 rounded-xl font-medium transition-all active:scale-[.98] disabled:cursor-not-allowed disabled:opacity-50 ${VARIANTS[variant]} ${SIZES[size]} ${className}`}
    >
      {loading && <Spinner size={14} />}
      {children}
    </button>
  );
}

// ------------------------------------------------ 表单控件
const inputBase =
  "w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm text-slate-900 placeholder:text-slate-400 transition focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-500/20 disabled:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:placeholder:text-slate-500";

export function TextInput(props: InputHTMLAttributes<HTMLInputElement>) {
  const { className = "", ...rest } = props;
  return <input {...rest} className={`${inputBase} ${className}`} />;
}

export function TextArea(props: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const { className = "", ...rest } = props;
  return <textarea {...rest} className={`${inputBase} min-h-[80px] resize-y leading-relaxed ${className}`} />;
}

export function Select(props: SelectHTMLAttributes<HTMLSelectElement>) {
  const { className = "", children, ...rest } = props;
  return (
    <select {...rest} className={`${inputBase} cursor-pointer appearance-none bg-[length:12px] pr-8 ${className}`}>
      {children}
    </select>
  );
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="block">
      <div className="mb-1.5 text-sm font-medium text-slate-700 dark:text-slate-200">{label}</div>
      {children}
      {hint && <div className="mt-1 text-xs text-slate-400">{hint}</div>}
    </label>
  );
}

export function Switch({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label?: string }) {
  return (
    <button
      type="button"
      onClick={() => onChange(!checked)}
      className={`inline-flex items-center gap-2 text-sm ${label ? "" : "w-full"}`}
    >
      <span className={`relative h-6 w-11 rounded-full transition-colors ${checked ? "bg-brand-500" : "bg-slate-300 dark:bg-slate-700"}`}>
        <span className={`absolute left-0.5 top-0.5 h-5 w-5 rounded-full bg-white shadow transition-transform ${checked ? "translate-x-5" : ""}`} />
      </span>
      {label && <span className="text-slate-600 dark:text-slate-300">{label}</span>}
    </button>
  );
}

// ------------------------------------------------ 反馈
const BADGE: Record<string, string> = {
  default: "bg-slate-100 text-slate-600 ring-slate-200/60 dark:bg-slate-800 dark:text-slate-300 dark:ring-slate-700",
  success: "bg-emerald-50 text-emerald-700 ring-emerald-600/20 dark:bg-emerald-950/50 dark:text-emerald-400 dark:ring-emerald-500/20",
  warning: "bg-amber-50 text-amber-700 ring-amber-600/20 dark:bg-amber-950/40 dark:text-amber-400 dark:ring-amber-500/20",
  danger: "bg-red-50 text-red-700 ring-red-600/20 dark:bg-red-950/50 dark:text-red-400 dark:ring-red-500/20",
};

export function Badge({ children, variant = "default" }: { children: ReactNode; variant?: "default" | "success" | "warning" | "danger" }) {
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${BADGE[variant]}`}>
      {variant === "success" && <Check size={11} strokeWidth={3} />}
      {children}
    </span>
  );
}

export function Spinner({ size = 20 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" className="animate-spin">
      <circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="3" className="opacity-20" />
      <path d="M12 2a10 10 0 0 1 10 10" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

export function EmptyState({ icon: Icon = Inbox, title, hint, action }: { icon?: any; title: string; hint?: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-200 py-16 text-center dark:border-slate-800">
      <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-slate-100 text-slate-400 dark:bg-slate-800 dark:text-slate-500">
        <Icon size={22} />
      </div>
      <div className="font-display text-base font-semibold text-slate-700 dark:text-slate-200">{title}</div>
      {hint && <div className="mt-1 max-w-sm text-sm text-slate-400">{hint}</div>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

// ------------------------------------------------ 模态框
export function Modal({
  open,
  onClose,
  title,
  children,
  footer,
  wide,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
  footer?: ReactNode;
  wide?: boolean;
}) {
  if (!open) return null;
  return createPortal(
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-ink/40 backdrop-blur-sm dark:bg-black/60" onClick={onClose} />
      <div className={`relative w-full ${wide ? "max-w-3xl" : "max-w-lg"} animate-fade-up rounded-2xl border border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-slate-900`}>
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4 dark:border-slate-800">
          <h3 className="font-display text-base font-semibold text-ink dark:text-slate-50">{title}</h3>
          <button onClick={onClose} className="rounded-lg p-1 text-slate-400 transition hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800">
            <X size={18} />
          </button>
        </div>
        <div className="max-h-[70vh] overflow-y-auto px-5 py-4">{children}</div>
        {footer && <div className="flex justify-end gap-2 border-t border-slate-100 px-5 py-4 dark:border-slate-800">{footer}</div>}
      </div>
    </div>,
    document.body
  );
}

// ------------------------------------------------ Toast 容器
const TOAST_ICON: Record<ToastType, any> = {
  success: Check,
  error: XCircle,
  info: Info,
  warning: AlertTriangle,
};
const TOAST_STYLE: Record<ToastType, string> = {
  success: "border-emerald-200 text-emerald-700 dark:border-emerald-800 dark:text-emerald-400",
  error: "border-red-200 text-red-700 dark:border-red-800 dark:text-red-400",
  info: "border-slate-200 text-slate-700 dark:border-slate-700 dark:text-slate-200",
  warning: "border-amber-200 text-amber-700 dark:border-amber-800 dark:text-amber-400",
};

export function ToastContainer() {
  const { toasts, dismiss } = useToastStore();
  return createPortal(
    <div className="pointer-events-none fixed bottom-5 right-5 z-[60] flex w-80 flex-col gap-2">
      {toasts.map((t) => {
        const Icon = TOAST_ICON[t.type] || Info;
        return (
          <div
            key={t.id}
            className={`pointer-events-auto flex animate-fade-up items-start gap-2.5 rounded-xl border bg-white px-4 py-3 text-sm shadow-card dark:bg-slate-900 ${TOAST_STYLE[t.type]}`}
          >
            <Icon size={16} className="mt-0.5 shrink-0" />
            <div className="flex-1 text-slate-700 dark:text-slate-200">{t.message}</div>
            <button onClick={() => dismiss(t.id)} className="text-slate-400 transition hover:text-slate-600">
              <X size={14} />
            </button>
          </div>
        );
      })}
    </div>,
    document.body
  );
}
