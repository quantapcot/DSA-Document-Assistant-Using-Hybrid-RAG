import { QueryClient, QueryClientProvider, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "@/auth/context";
import type { AuthStore } from "@/auth/store";
import { clearDraftFallback } from "@/components/practice/workspace/practiceDraft";
import { AccountPage, ForgotPasswordPage, LoginPage, RegisterPage, ResetPasswordPage, VerifyEmailPage } from "@/auth/pages";
import { AppShell } from "@/components/shared/AppShell";
import { ChatPage } from "@/pages/ChatPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { DocumentsPage } from "@/pages/DocumentsPage";
import { OverviewPage } from "@/pages/OverviewPage";
import { PracticeBankPage } from "@/pages/PracticeBankPage";
import { PracticeProblemPage } from "@/pages/PracticeProblemPage";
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

function PracticeAuthCacheSync() {
  const queryClient = useQueryClient();
  const { auth, user } = useAuth();
  const prevUserIdRef = useRef<string | null>(null);

  useEffect(() => {
    const nextUserId = user?.id ?? null;
    if (prevUserIdRef.current !== null && prevUserIdRef.current !== nextUserId) {
      queryClient.removeQueries({ queryKey: ["practice"] });
    }
    prevUserIdRef.current = nextUserId;
  }, [queryClient, user?.id]);

  useEffect(() => {
    let previousAccount = auth.getSnapshot().user?.id;
    return auth.subscribe(() => {
      const account = auth.getSnapshot().user?.id;
      if (previousAccount && previousAccount !== account) clearDraftFallback(previousAccount);
      previousAccount = account;
    });
  }, [auth]);

  return null;
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<OverviewPage />} />
      <Route path="/dashboard" element={<DashboardPage />} />
      <Route path="/documents" element={<DocumentsPage />} />
      <Route path="/chat" element={<ChatPage />} />
      <Route path="/quiz" element={<QuizPage />} />
      <Route path="/study-topics" element={<StudyTopicsPage />} />
      <Route path="/practice" element={<PracticeBankPage />} />
      <Route path="/practice/:slug" element={<PracticeProblemPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/verify-email" element={<VerifyEmailPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/account" element={<AccountPage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export function AppProviders({
  queryClient,
  authStore,
}: {
  queryClient?: QueryClient;
  authStore?: AuthStore;
}) {
  const client = queryClient ?? makeQueryClient();
  return (
    <ThemeProvider>
      <ToastProvider>
        <QueryClientProvider client={client}>
          <AuthProvider store={authStore}>
            <PracticeAuthCacheSync />
            <SessionProvider>
              <StudyWorkspaceStoreProvider>
                <AppShell>
                  <AppRoutes />
                </AppShell>
              </StudyWorkspaceStoreProvider>
            </SessionProvider>
          </AuthProvider>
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
