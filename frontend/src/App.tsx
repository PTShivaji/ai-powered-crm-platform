import { lazy, Suspense } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Spinner } from "./components/ui/Feedback";
import { useAuth } from "./hooks/useAuth";
import { AppLayout } from "./layouts/AppLayout";
import LoginPage from "./pages/LoginPage";

// Route-level code splitting keeps the initial bundle small (charts load only with the dashboard).
const DashboardPage = lazy(() => import("./pages/DashboardPage"));
const CustomersPage = lazy(() => import("./pages/CustomersPage"));
const CustomerDetailPage = lazy(() => import("./pages/CustomerDetailPage"));
const LeadsPage = lazy(() => import("./pages/LeadsPage"));
const PipelinePage = lazy(() => import("./pages/PipelinePage"));
const ActivitiesPage = lazy(() => import("./pages/ActivitiesPage"));
const AIAssistantPage = lazy(() => import("./pages/AIAssistantPage"));
const SettingsPage = lazy(() => import("./pages/SettingsPage"));
const NotFoundPage = lazy(() => import("./pages/NotFoundPage"));

function RequireAuth({ children }: { children: React.ReactNode }) {
  const { user, initializing } = useAuth();
  const location = useLocation();
  if (initializing) return <Spinner label="Loading session..." />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  return <>{children}</>;
}

const page = (el: React.ReactNode) => <Suspense fallback={<Spinner />}>{el}</Suspense>;

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        element={
          <RequireAuth>
            <AppLayout />
          </RequireAuth>
        }
      >
        <Route index element={page(<DashboardPage />)} />
        <Route path="customers" element={page(<CustomersPage />)} />
        <Route path="customers/:id" element={page(<CustomerDetailPage />)} />
        <Route path="leads" element={page(<LeadsPage />)} />
        <Route path="pipeline" element={page(<PipelinePage />)} />
        <Route path="activities" element={page(<ActivitiesPage />)} />
        <Route path="assistant" element={page(<AIAssistantPage />)} />
        <Route path="settings" element={page(<SettingsPage />)} />
        <Route path="*" element={page(<NotFoundPage />)} />
      </Route>
    </Routes>
  );
}
