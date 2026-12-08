import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./hooks/useAuth";
import { AppShell } from "./layouts/AppShell";
import { AssistantPage } from "./pages/AssistantPage";
import { DiscoverPage } from "./pages/DiscoverPage";
import { EvaluationPage } from "./pages/EvaluationPage";
import { PreferencesMemoryPage } from "./pages/PreferencesMemoryPage";
import { ProfilePage } from "./pages/ProfilePage";
import { ApplicationsPage, SavedJobsPage } from "./pages/SavedAndAppsPage";
import { SearchPlaygroundPage } from "./pages/SearchPlaygroundPage";
import { SystemStatusPage } from "./pages/SystemStatusPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      retry: 1,
    },
  },
});

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <AppShell>
            <Routes>
              <Route path="/" element={<DiscoverPage />} />
              <Route path="/assistant" element={<AssistantPage />} />
              <Route path="/saved" element={<SavedJobsPage />} />
              <Route path="/applications" element={<ApplicationsPage />} />
              <Route path="/profile" element={<ProfilePage />} />
              <Route path="/preferences" element={<PreferencesMemoryPage />} />
              <Route path="/playground" element={<SearchPlaygroundPage />} />
              <Route path="/evaluation" element={<EvaluationPage />} />
              <Route path="/status" element={<SystemStatusPage />} />
            </Routes>
          </AppShell>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}
