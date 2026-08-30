import { useState } from "react";
import CodeMirror from "@uiw/react-codemirror";
import { python } from "@codemirror/lang-python";
import { Play, Plus, Trash2, ArrowUp, ArrowDown, RotateCw, Square, Terminal, Loader2 } from "lucide-react";
import type { Cell, ExecuteResult, Notebook, Output } from "@/api/types";
import { notebooksApi } from "@/api/notebooks";
import { toast } from "@/store/toastStore";
import { MarkdownView } from "./markdown";
import { Button } from "./ui";

// ----------------------------------------------------------------- 富输出渲染
function RenderOutput({ output }: { output: Output }) {
  if (output.output_type === "stream") {
    const isErr = output.name === "stderr";
    return (
      <pre
        className={`whitespace-pre-wrap break-words rounded-md p-2 text-xs ${
          isErr ? "bg-red-50 text-red-600 dark:bg-red-950/40 dark:text-red-300" : "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200"
        }`}
      >
        {output.text}
      </pre>
    );
  }
  if (output.output_type === "error") {
    return (
      <pre className="whitespace-pre-wrap break-words rounded-md bg-red-50 p-2 text-xs text-red-600 dark:bg-red-950/40 dark:text-red-300">
        {output.traceback?.join("\n") || `${output.ename}: ${output.evalue}`}
      </pre>
    );
  }
  // execute_result / display_data
  const data = output.data || {};
  if (data["image/png"]) {
    return <img src={`data:image/png;base64,${data["image/png"]}`} alt="output" className="my-1 max-w-full rounded" />;
  }
  if (data["image/svg+xml"]) {
    return (
      <iframe
        sandbox="allow-scripts"
        title="svg-output"
        className="my-1 h-64 w-full rounded border-0 bg-white"
        srcDoc={`<html><body style="margin:0">${data["image/svg+xml"]}</body></html>`}
      />
    );
  }
  if (data["text/html"]) {
    return (
      <iframe
        sandbox="allow-scripts"
        title="html-output"
        className="my-1 h-64 w-full rounded border-0 bg-white"
        srcDoc={String(data["text/html"])}
      />
    );
  }
  if (data["text/markdown"]) {
    return <MarkdownView content={String(data["text/markdown"])} />;
  }
  if (data["text/plain"]) {
    return (
      <pre className="whitespace-pre-wrap break-words rounded-md bg-slate-100 p-2 text-xs text-slate-700 dark:bg-slate-800 dark:text-slate-200">
        {data["text/plain"]}
      </pre>
    );
  }
  return null;
}

function OutputArea({ outputs }: { outputs?: Output[] }) {
  if (!outputs || outputs.length === 0) return null;
  return (
    <div className="mt-2 space-y-2 border-t border-slate-200 pt-2 dark:border-slate-700">
      {outputs.map((o, i) => (
        <RenderOutput key={i} output={o} />
      ))}
    </div>
  );
}

// ----------------------------------------------------------------- 内嵌只读视图（文章页）
export function NotebookView({
  notebook,
  allowExec,
  isAdmin,
}: {
  notebook: Notebook;
  allowExec: boolean;
  isAdmin: boolean;
}) {
  const [streams, setStreams] = useState<Record<number, Output[]>>({});
  const [running, setRunning] = useState<number | null>(null);
  const canRun = allowExec || isAdmin;

  const run = async (index: number, source: string) => {
    setRunning(index);
    setStreams((s) => ({ ...s, [index]: [] }));
    try {
      await notebooksApi.executeStream(
        notebook.id,
        { index, source },
        {
          onEvent: (ev: any, data: any) => {
            if (ev === "output") {
              setStreams((s) => ({ ...s, [index]: [...(s[index] || []), data] }));
            }
            if (ev === "error") toast.error(data?.message || "执行失败");
          },
          onError: (msg: string) => toast.error(msg || "执行失败，请检查内核或稍后重试"),
        }
      );
    } finally {
      setRunning(null);
    }
  };

  const cells = notebook.content.cells || [];
  return (
    <div className="my-6 overflow-hidden rounded-2xl border border-slate-200 dark:border-slate-700">
      <div className="flex items-center gap-2 border-b border-slate-200 bg-slate-50 px-4 py-2 text-sm font-medium text-slate-600 dark:border-slate-700 dark:bg-slate-800/50 dark:text-slate-300">
        <Terminal size={15} /> {notebook.title}
      </div>
      <div className="divide-y divide-slate-100 dark:divide-slate-800">
        {cells.map((cell, idx) =>
          cell.cell_type === "markdown" ? (
            <div key={idx} className="px-4 py-3">
              <MarkdownView content={cell.source} />
            </div>
          ) : (
            <div key={idx} className="px-4 py-3">
              <div className="mb-1 flex items-center justify-between">
                <span className="text-xs text-slate-400">[{cell.execution_count ?? "·"}]</span>
                {canRun && (
                  <Button variant="secondary" className="px-2 py-1 text-xs" onClick={() => run(idx, cell.source)} disabled={running === idx}>
                    {running === idx ? <Loader2 size={13} className="animate-spin" /> : <Play size={13} />} 运行
                  </Button>
                )}
              </div>
              <pre className="overflow-x-auto rounded-md bg-slate-900 p-3 text-xs text-slate-100 dark:bg-black/50">
                {cell.source}
              </pre>
              <OutputArea outputs={streams[idx] && streams[idx].length ? streams[idx] : cell.outputs} />
            </div>
          )
        )}
      </div>
    </div>
  );
}

// ----------------------------------------------------------------- 后台编辑器
export function NotebookEditor({ notebook, onChange }: { notebook: Notebook; onChange: () => void }) {
  const [kernelState, setKernelState] = useState("none");
  const [running, setRunning] = useState<number | null>(null);
  const [variableText, setVariableText] = useState("");

  const refreshKernel = async () => {
    try {
      const s = await notebooksApi.kernelStatus(notebook.id);
      setKernelState(s.state);
    } catch {
      /* ignore */
    }
  };
  const save = async (updater: (c: any) => any) => {
    const content = updater(notebook.content);
    await notebooksApi.update(notebook.id, { content });
    onChange();
  };

  const runCell = async (index: number) => {
    setRunning(index);
    try {
      await notebooksApi.executeStream(
        notebook.id,
        { index, source: notebook.content.cells[index].source },
        {
          onEvent: (ev: any, data: any) => {
            if (ev === "done") save((c) => applyResult(c, index, data));
            if (ev === "error") toast.error(data?.message || "执行失败");
          },
          onError: (msg: string) => toast.error(msg || "执行失败，请检查内核或稍后重试"),
        }
      );
      refreshKernel();
    } finally {
      setRunning(null);
    }
  };
  const runAll = async () => {
    setRunning(-1);
    try {
      await notebooksApi.executeAllStream(notebook.id, {
        onEvent: (ev: any, data: any) => {
          if (ev === "done") save((c) => applyResult(c, data.index, data));
          if (ev === "all_done") onChange();
          if (ev === "error") toast.error(data?.message || "执行失败");
        },
        onError: (msg: string) => toast.error(msg || "执行失败，请检查内核或稍后重试"),
      });
      refreshKernel();
    } finally {
      setRunning(null);
    }
  };

  const showVars = async () => {
    try {
      const vars = await notebooksApi.variables(notebook.id);
      setVariableText(vars.map((v) => `${v.name}: ${v.type} = ${v.repr}`).join("\n"));
    } catch {
      /* ignore */
    }
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
        <span className="flex items-center gap-1 text-xs text-slate-500">
          <span className={`h-2 w-2 rounded-full ${kernelState === "idle" ? "bg-green-500" : kernelState === "busy" ? "bg-amber-500" : "bg-slate-300"}`} />
          内核：{kernelState}
        </span>
        <div className="flex-1" />
        <Button variant="secondary" className="px-2 py-1 text-xs" onClick={runAll} disabled={running !== null}>
          运行全部
        </Button>
        <Button variant="secondary" className="px-2 py-1 text-xs" onClick={() => notebooksApi.restart(notebook.id).then(refreshKernel)}>
          <RotateCw size={13} /> 重启
        </Button>
        <Button variant="secondary" className="px-2 py-1 text-xs" onClick={() => notebooksApi.interrupt(notebook.id)}>
          <Square size={13} /> 中断
        </Button>
        <Button variant="ghost" className="px-2 py-1 text-xs" onClick={showVars}>
          变量
        </Button>
      </div>

      {variableText && (
        <pre className="rounded-xl bg-slate-900 p-3 text-xs text-slate-100">{variableText}</pre>
      )}

      {notebook.content.cells.map((cell, idx) => (
        <CellBlock
          key={idx}
          index={idx}
          cell={cell}
          running={running === idx}
          onRun={() => runCell(idx)}
          onSource={(source) => save((c) => setCellSource(c, idx, source))}
          onAdd={(type) => save((c) => addCell(c, idx + 1, type))}
          onDelete={() => save((c) => deleteCell(c, idx))}
          onMove={(dir) => save((c) => moveCell(c, idx, dir))}
        />
      ))}

      <Button variant="secondary" onClick={() => save((c) => addCell(c, c.cells.length, "code"))}>
        <Plus size={15} /> 添加单元格
      </Button>
    </div>
  );
}

function CellBlock({
  index,
  cell,
  running,
  onRun,
  onSource,
  onAdd,
  onDelete,
  onMove,
}: {
  index: number;
  cell: Cell;
  running: boolean;
  onRun: () => void;
  onSource: (s: string) => void;
  onAdd: (t: "code" | "markdown") => void;
  onDelete: () => void;
  onMove: (d: "up" | "down") => void;
}) {
  const dark = document.documentElement.classList.contains("dark");
  return (
    <div className="rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
      <div className="flex items-center gap-1 border-b border-slate-100 px-2 py-1 dark:border-slate-800">
        <span className="mr-1 text-xs font-medium text-slate-400">
          {cell.cell_type === "code" ? `[ ] In[${cell.execution_count ?? "·"}]` : "Markdown"}
        </span>
        <div className="flex-1" />
        <button className="rounded p-1 hover:bg-slate-100 dark:hover:bg-slate-800" title="上移" onClick={() => onMove("up")}>
          <ArrowUp size={14} />
        </button>
        <button className="rounded p-1 hover:bg-slate-100 dark:hover:bg-slate-800" title="下移" onClick={() => onMove("down")}>
          <ArrowDown size={14} />
        </button>
        <button
          className="rounded p-1 hover:bg-slate-100 dark:hover:bg-slate-800"
          title="加单元格"
          onClick={() => onAdd(cell.cell_type)}
        >
          <Plus size={14} />
        </button>
        <button className="rounded p-1 text-red-500 hover:bg-red-50 dark:hover:bg-red-950/40" title="删除" onClick={onDelete}>
          <Trash2 size={14} />
        </button>
        {cell.cell_type === "code" && (
          <button
            className="ml-1 flex items-center gap-1 rounded bg-brand-600 px-2 py-1 text-xs text-white hover:bg-brand-700"
            onClick={onRun}
            disabled={running}
          >
            {running ? <Loader2 size={13} className="animate-spin" /> : <Play size={13} />} 运行
          </button>
        )}
      </div>
      <div className="p-2">
        <CodeMirror
          value={cell.source}
          height="auto"
          theme={dark ? "dark" : "light"}
          extensions={cell.cell_type === "code" ? [python()] : []}
          onChange={(v) => onSource(v)}
          basicSetup={{ lineNumbers: cell.cell_type === "code", foldGutter: false }}
        />
      </div>
      <OutputArea outputs={cell.outputs} />
    </div>
  );
}

// ----------------------------------------------------------------- 内容操作（纯函数，返回新内容）
function setCellSource(content: any, index: number, source: string): any {
  const cells = content.cells.map((c: any, i: number) => (i === index ? { ...c, source } : c));
  return { ...content, cells };
}
function addCell(content: any, index: number, type: "code" | "markdown"): any {
  const cell = type === "code" ? { cell_type: "code", metadata: {}, source: "", execution_count: null, outputs: [] } : { cell_type: "markdown", metadata: {}, source: "" };
  const cells = [...content.cells];
  cells.splice(index, 0, cell);
  return { ...content, cells };
}
function deleteCell(content: any, index: number): any {
  return { ...content, cells: content.cells.filter((_: any, i: number) => i !== index) };
}
function moveCell(content: any, index: number, dir: "up" | "down"): any {
  const cells = [...content.cells];
  const target = dir === "up" ? index - 1 : index + 1;
  if (target < 0 || target >= cells.length) return content;
  [cells[index], cells[target]] = [cells[target], cells[index]];
  return { ...content, cells };
}
function applyResult(content: any, index: number, result: ExecuteResult): any {
  const cells = content.cells.map((c: any, i: number) =>
    i === index ? { ...c, outputs: result.outputs, execution_count: result.execution_count } : c
  );
  return { ...content, cells };
}
