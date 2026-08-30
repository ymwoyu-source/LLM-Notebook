// 把文章正文切分为 Markdown 片段与 Notebook 占位片段。
export interface ContentSegment {
  type: "markdown" | "notebook";
  value: string; // markdown 文本 或 notebook id
}

// 与后端 utils/markdown.py 保持一致：闭合的 ::: 为可选
const PLACEHOLDER = /:::notebook\{id=(\d+)\}(?:\s*:::)?/g;

export function splitContent(content: string): ContentSegment[] {
  const segments: ContentSegment[] = [];
  if (!content) return segments;
  let pos = 0;
  let match: RegExpExecArray | null;
  PLACEHOLDER.lastIndex = 0;
  while ((match = PLACEHOLDER.exec(content)) !== null) {
    if (match.index > pos) {
      segments.push({ type: "markdown", value: content.slice(pos, match.index) });
    }
    segments.push({ type: "notebook", value: match[1] });
    pos = match.index + match[0].length;
  }
  if (pos < content.length) {
    segments.push({ type: "markdown", value: content.slice(pos) });
  }
  return segments;
}
