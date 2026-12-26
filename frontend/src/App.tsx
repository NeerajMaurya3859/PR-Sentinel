import { Navigate, Route, Routes } from "react-router-dom";
import { ApiError } from "@/api/client";
import { useMe } from "@/api/hooks";
import { AppShell } from "@/components/layout";
import { ErrorState } from "@/components/states";
import { Skeleton } from "@/components/ui/skeleton";
import Analysis from "@/pages/Analysis";
import AdminAnalytics from "@/pages/AdminAnalytics";
import Login from "@/pages/Login";
import NotFound from "@/pages/NotFound";
import Overview from "@/pages/Overview";
import PullRequests from "@/pages/PullRequests";
import Repositories from "@/pages/Repositories";
import RunDetail from "@/pages/RunDetail";
import Settings from "@/pages/Settings";

function RequireAuth() {
  const me = useMe();
  if (me.isLoading) return <div className="p-8"><Skeleton className="h-8 w-48" /></div>;
  if (me.error instanceof ApiError && me.error.status === 401) return <Navigate to="/login" replace />;
  if (me.error) return <div className="pt-16"><ErrorState error={me.error} retry={() => me.refetch()} /></div>;
  return <AppShell />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<RequireAuth />}>
        <Route index element={<Overview />} />
        <Route path="analysis" element={<Analysis />} />
        <Route path="runs/:id" element={<RunDetail />} />
        <Route path="pull-requests" element={<PullRequests />} />
        <Route path="repositories" element={<Repositories />} />
        <Route path="settings" element={<Settings />} />
        <Route path="admin" element={<AdminAnalytics />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
