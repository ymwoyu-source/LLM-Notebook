import { useRef } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeSlug from "rehype-slug";
import rehypeHighlight from "rehype-highlight";
import { toast } from "@/store/toastStore";
import { Copy } from "lucide-react";

// 注：react-markdown 默认不会渲染原始 HTML（未引入 rehype-raw），因此天然避免 XSS；
// 这里不启用 rehype-sanitize，以保留 rehype-highlight 的 class 高亮样式。
function PreBlock({ children }: { children?: React.ReactNode } & Record<string, any>) {
  const ref = useRef<HTMLPreElement>(null);
  const copy = () => {
    const text = ref.current?.innerText || "";
    navigator.clipboard?.writeText(text.trim());
    toast.success("代码已复制到剪贴板");
  };
  return (
    <div className="group relative">
      <button
        onClick={copy}
        className="absolute right-3 top-3 z-10 hidden rounded-md bg-slate-700/80 p-1.5 text-xs text-white group-hover:block hover:bg-slate-600"
        title="复制代码"
      >
        <Copy size={14} />
      </button>
      <pre ref={ref}>{children}</pre>
    </div>
  );
}

export function MarkdownView({ content }: { content: string }) {
  return (
    <div className="prose-content">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[rehypeSlug, [rehypeHighlight, { detect: true, ignoreMissing: true }]]}
        components={{
          pre: ((props: any) => <PreBlock {...props}>{props.children}</PreBlock>) as any,
          a: ((props: any) => (
            <a href={props.href} target="_blank" rel="noopener noreferrer">
              {props.children}
            </a>
          )) as any,
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
