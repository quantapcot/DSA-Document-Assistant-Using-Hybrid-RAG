import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "@/auth/context";
import { AccountPage, ForgotPasswordPage, LoginPage, RegisterPage, ResetPasswordPage, VerifyEmailPage } from "@/auth/pages";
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

export function AppProviders({ queryClient }: { queryClient?: QueryClient }) {
  const client = queryClient ?? makeQueryClient();
  return (
    <ThemeProvider>
      <ToastProvider>
        <QueryClientProvider client={client}>
          <AuthProvider>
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
