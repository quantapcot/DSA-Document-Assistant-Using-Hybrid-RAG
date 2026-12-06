import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/shared/AppShell";
import { ChatPage } from "@/pages/ChatPage";
import { DocumentsPage } from "@/pages/DocumentsPage";
import { OverviewPage } from "@/pages/OverviewPage";
import { QuizPage } from "@/pages/QuizPage";
import { StudyTopicsPage } from "@/pages/StudyTopicsPage";
import { SessionProvider } from "@/session/SessionContext";
import { StudyWorkspaceStoreProvider } from "@/session/StudyWorkspaceStore";
import { ThemeProvider } from "@/session/ThemeContext";
import { ToastProvider } from "@/session/ToastContext";

function makeQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        refetchOnWindowFocus: false,
        staleTime: 30_000,
      },
    },
  });
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<OverviewPage />} />
      <Route path="/documents" element={<DocumentsPage />} />
      <Route path="/chat" element={<ChatPage />} />
      <Route path="/quiz" element={<QuizPage />} />
      <Route path="/study-topics" element={<StudyTopicsPage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export function AppProviders({ queryClient }: { queryClient?: QueryClient }) {
  const client = queryClient ?? makeQueryClient();
  return (
    <ThemeProvider>
      <ToastProvider>
        <QueryClientProvider client={client}>
          <SessionProvider>
            <StudyWorkspaceStoreProvider>
              <AppShell>
                <AppRoutes />
              </AppShell>
            </StudyWorkspaceStoreProvider>
          </SessionProvider>
        </QueryClientProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <AppProviders />
    </BrowserRouter>
  );
}

export default App;
