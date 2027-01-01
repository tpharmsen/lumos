import { useQuery } from "@tanstack/react-query";
import { Route, Routes } from "react-router";
import { api } from "./api/client";
import { Layout } from "./components/Layout";
import { ErrorMessage, Loading } from "./components/Status";
import { GradientsPage } from "./pages/GradientsPage";
import { LampsPage } from "./pages/LampsPage";
import { LoginPage } from "./pages/LoginPage";
import { ScenesPage } from "./pages/ScenesPage";
import { SchedulesPage } from "./pages/SchedulesPage";
import { SetupPage } from "./pages/SetupPage";

export function App() {
  const session = useQuery({ queryKey: ["session"], queryFn: api.session, staleTime: Infinity });
  if (session.isPending) return <Loading />;
  if (session.isError) return <ErrorMessage error={session.error} onRetry={() => void session.refetch()} />;
  if (!session.data.authenticated) return <LoginPage />;

  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<LampsPage />} />
        <Route path="/scenes" element={<ScenesPage />} />
        <Route path="/gradients" element={<GradientsPage />} />
        <Route path="/schedules" element={<SchedulesPage />} />
        <Route path="/setup" element={<SetupPage />} />
        <Route path="*" element={<p className="empty">This page does not exist.</p>} />
      </Route>
    </Routes>
  );
}
