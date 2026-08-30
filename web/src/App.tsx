import { Navigate, Route, Routes } from "react-router-dom";
import { useAuthStore } from "@/store/authStore";
import { Spinner, ToastContainer } from "@/components/ui";
import {
  HomePage,
  PostPage,
  ArchivePage,
  TagPage,
  SearchPage,
  AboutPage,
} from "@/pages/public";
import {
  LoginPage,
  DashboardPage,
  PostsAdminPage,
  EditorPage,
  IdeaStudioPage,
  NotebookListPage,
  NotebookPage,
  SettingsPage,
} from "@/pages/admin";
import { AiWorkbenchPage } from "@/pages/ai-workbench";
import { AdminLayout } from "@/components/layout";

function RequireAdmin({ children }: { children: React.ReactNode }) {
  const { user, ready } = useAuthStore();
  if (!ready) return <div className="flex min-h-screen items-center justify-center"><Spinner /></div>;
  if (!user) return <Navigate to="/admin/login" replace />;
  return <>{children}</>;
}

export default function App() {
  return (
    <>
      <Routes>
        {/* 前台 */}
        <Route path="/" element={<HomePage />} />
        <Route path="/posts/:slug" element={<PostPage />} />
        <Route path="/archive" element={<ArchivePage />} />
        <Route path="/tags" element={<TagPage />} />
        <Route path="/tags/:slug" element={<TagPage />} />
        <Route path="/search" element={<SearchPage />} />
        <Route path="/about" element={<AboutPage />} />

        {/* 后台登录 */}
        <Route path="/admin/login" element={<LoginPage />} />

        {/* 后台（需鉴权） */}
        <Route
          path="/admin"
          element={
            <RequireAdmin>
              <AdminLayout />
            </RequireAdmin>
          }
        >
          <Route index element={<DashboardPage />} />
          <Route path="posts" element={<PostsAdminPage />} />
          <Route path="posts/new" element={<EditorPage />} />
          <Route path="posts/:id" element={<EditorPage />} />
          <Route path="ideas" element={<IdeaStudioPage />} />
          <Route path="ai" element={<AiWorkbenchPage />} />
          <Route path="notebooks" element={<NotebookListPage />} />
          <Route path="notebooks/:id" element={<NotebookPage />} />
          <Route path="settings" element={<SettingsPage />} />
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      <ToastContainer />
    </>
  );
}
