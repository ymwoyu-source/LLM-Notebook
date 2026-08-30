export interface Tag {
  id: number;
  name: string;
  slug: string;
  color?: string;
  count?: number;
}
export interface Category {
  id: number;
  name: string;
  slug: string;
  description?: string;
  count?: number;
}
export type PostStatus = "draft" | "published" | "archived";
export interface Post {
  id: number;
  title: string;
  slug: string;
  summary: string;
  cover_url: string;
  status: PostStatus;
  is_pinned: boolean;
  view_count: number;
  word_count: number;
  reading_minutes: number;
  published_at: string | null;
  created_at: string | null;
  updated_at: string | null;
  category_id: number | null;
  notebook_id: number | null;
  tags: Tag[];
  author_name: string;
  content_md?: string;
  category?: Category | null;
  prev_post?: { title: string; slug: string } | null;
  next_post?: { title: string; slug: string } | null;
}
export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}
export interface Notebook {
  id: number;
  title: string;
  kernel_name: string;
  content: NotebookContent;
  created_at: string | null;
  updated_at: string | null;
}
export interface NotebookContent {
  cells: Cell[];
  metadata?: any;
  nbformat?: number;
  nbformat_minor?: number;
}
export interface Cell {
  cell_type: "code" | "markdown";
  metadata?: any;
  source: string;
  execution_count?: number | null;
  outputs?: Output[];
}
export interface Output {
  output_type: "stream" | "execute_result" | "display_data" | "error";
  name?: string;
  text?: string;
  data?: Record<string, any>;
  metadata?: Record<string, any>;
  ename?: string;
  evalue?: string;
  traceback?: string[];
  execution_count?: number | null;
}
export interface ExecuteResult {
  index: number;
  status: string;
  execution_count: number | null;
  outputs: Output[];
  duration_ms: number;
  error: string;
  truncated: boolean;
}
export interface IdeaRun {
  id: number;
  idea: string;
  params: any;
  status: string;
  title: string;
  summary: string;
  tags: string[];
  result_md: string;
  model: string;
  latency_ms: number;
  error: string;
  post_id: number | null;
  created_at: string | null;
}
export interface SiteSettings {
  site_title: string;
  site_description: string;
  author_name: string;
  author_bio: string;
  author_avatar: string;
  allow_guest_exec: boolean;
}
export interface LlmSettings {
  provider: string;
  base_url: string;
  api_key: string;
  model: string;
  temperature: number;
  max_tokens: number;
  timeout: number;
}
export interface KernelSettings {
  kernel_name: string;
  max_concurrent: number;
  idle_timeout: number;
  exec_timeout: number;
  safe_mode: boolean;
  max_output_chars: number;
}
export interface Settings {
  site: SiteSettings;
  llm: LlmSettings;
  kernel: KernelSettings;
  llm_configured: boolean;
}
export interface PublicSiteInfo {
  site_title: string;
  site_description: string;
  author_name: string;
  author_bio: string;
  author_avatar: string;
  allow_guest_exec: boolean;
  is_admin: boolean;
}
export interface OverviewStats {
  total_posts: number;
  published: number;
  drafts: number;
  archived: number;
  total_words: number;
  total_views: number;
  total_tags: number;
  total_notebooks: number;
  recent_posts: Post[];
  monthly: { month: string; count: number }[];
}
