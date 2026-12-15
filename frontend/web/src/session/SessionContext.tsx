import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/api/client";
import { ApiClientError } from "@/api/errors";
import { useAuth } from "@/auth/context";
import { useToast } from "@/session/ToastContext";
import type { SessionResponse } from "@/types/api";

export type SessionStatus = "initializing" | "active" | "deleted" | "error";
export type WorkspaceMode = "guest" | "account";

export interface SessionNotice {
  variant: "info" | "success" | "warning" | "error";
  text: string;
}

interface SessionContextValue {
  session: SessionResponse | null;
  status: SessionStatus;
  workspaceMode: WorkspaceMode;
  sessionEpoch: number;
  notice: SessionNotice | null;
  errorMessage: string | null;
  isBusy: boolean;
  clearNotice: () => void;
  isEpochCurrent: (epoch: number, workspaceId?: string) => boolean;
  startNewSession: (reason?: "manual" | "expired" | "retry") => Promise<SessionResponse | null>;
  deleteCurrentSession: () => Promise<boolean>;
  markSessionExpiredAndRecover: () => Promise<void>;
  switchToAccountWorkspace: () => Promise<boolean>;
  switchToGuestWorkspace: () => Promise<void>;
}

const SessionContext = createContext<SessionContextValue | null>(null);
const SESSION_STORAGE_KEY = "dsa_active_study_session";
const ACCOUNT_WORKSPACE_USER_KEY = "dsa_account_workspace_user";

function loadPreferredAccountUserId(): string | null {
  try {
    return window.sessionStorage.getItem(ACCOUNT_WORKSPACE_USER_KEY);
  } catch {
    return null;
  }
}

function savePreferredAccountUserId(userId: string | null): void {
  try {
    if (userId) {
      window.sessionStorage.setItem(ACCOUNT_WORKSPACE_USER_KEY, userId);
    } else {
      window.sessionStorage.removeItem(ACCOUNT_WORKSPACE_USER_KEY);
    }
  } catch {
    // Ignore storage errors
  }
}

interface BootstrapOutcome {
  session: SessionResponse | null;
  status: SessionStatus;
  notice: SessionNotice | null;
  errorMessage: string | null;
  toast?: { variant: "warning" | "error"; title: string; description?: string };
}

// Single-flight bootstrap promise prevents React StrictMode double-mount from firing two POST /api/sessions calls.
let activeBootstrapPromise: Promise<BootstrapOutcome> | null = null;

function loadStoredSession(): SessionResponse | null {
  try {
    const raw = window.sessionStorage.getItem(SESSION_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<SessionResponse>;
    if (
      typeof parsed.token === "string" &&
      typeof parsed.workspace_id === "string" &&
      typeof parsed.corpus_id === "string" &&
      typeof parsed.expires_at === "number"
    ) {
      return parsed as SessionResponse;
    }
  } catch {
    // Ignore invalid storage
  }
  return null;
}

function saveStoredSession(session: SessionResponse | null): void {
  try {
    if (session) {
      window.sessionStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(session));
    } else {
      window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
    }
  } catch {
    // Ignore storage errors
  }
}

export function isSessionExpired(session: SessionResponse | null, nowSeconds = Date.now() / 1000): boolean {
  if (!session) return true;
  return session.expires_at <= nowSeconds;
}

async function runSingleFlightBootstrap(): Promise<BootstrapOutcome> {
  if (activeBootstrapPromise) {
    return activeBootstrapPromise;
  }

  activeBootstrapPromise = (async (): Promise<BootstrapOutcome> => {
    let hadStored = false;
    const stored = loadStoredSession();
    if (stored) {
      hadStored = true;
      if (!isSessionExpired(stored)) {
        try {
          await apiClient.listDocuments(stored.token);
          return {
            session: stored,
            status: "active",
            notice: null,
            errorMessage: null,
          };
        } catch {
          saveStoredSession(null);
        }
      } else {
        saveStoredSession(null);
      }
    }

    try {
      const created = await apiClient.createSession();
      saveStoredSession(created);
      const expiredNotice: SessionNotice | null = hadStored
        ? {
            variant: "warning",
            text: "Phiên học trước đã hết hạn. Đã tạo phiên học mới và làm mới toàn bộ dữ liệu.",
          }
        : null;
      return {
        session: created,
        status: "active",
        notice: expiredNotice,
        errorMessage: null,
        toast: hadStored
          ? {
              variant: "warning",
              title: "Phiên học đã hết hạn",
              description: "Hệ thống đã tự động khởi tạo phiên học mới.",
            }
          : undefined,
      };
    } catch (err) {
      const msg =
        err instanceof ApiClientError
          ? err.message
          : "Không thể kết nối tới máy chủ để khởi tạo phiên học.";
      return {
        session: null,
        status: "error",
        notice: null,
        errorMessage: msg,
        toast: {
          variant: "error",
          title: "Không thể tạo phiên học",
          description: msg,
        },
      };
    }
  })().finally(() => {
    activeBootstrapPromise = null;
  });

  return activeBootstrapPromise;
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const { pushToast } = useToast();
  const { status: authStatus, user, auth } = useAuth();

  const [session, setSession] = useState<SessionResponse | null>(null);
  const [status, setStatus] = useState<SessionStatus>("initializing");
  const [workspaceMode, setWorkspaceMode] = useState<WorkspaceMode>("guest");
  const [sessionEpoch, setSessionEpoch] = useState(0);
  const [notice, setNotice] = useState<SessionNotice | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isBusy, setIsBusy] = useState(false);

  const epochRef = useRef(0);
  const workspaceRef = useRef<string | null>(null);
  const workspaceModeRef = useRef<WorkspaceMode>("guest");
  const prevAuthUserIdRef = useRef<string | null>(null);
  const recoveringRef = useRef<Promise<void> | null>(null);
  const bootstrappingRef = useRef(false);

  const clearSessionCaches = useCallback(() => {
    queryClient.removeQueries({ queryKey: ["documents"] });
    queryClient.removeQueries({ queryKey: ["study-topics"] });
    queryClient.removeQueries({ queryKey: ["roadmap"] });
    queryClient.removeQueries({ queryKey: ["learning"] });
  }, [queryClient]);

  const applySession = useCallback(
    (
      next: SessionResponse | null,
      nextStatus: SessionStatus,
      nextNotice: SessionNotice | null,
      mode: WorkspaceMode = "guest",
    ) => {
      epochRef.current += 1;
      workspaceRef.current = next?.workspace_id ?? null;
      workspaceModeRef.current = mode;
      apiClient.setWorkspaceScope(mode);
      setWorkspaceMode(mode);
      setSessionEpoch(epochRef.current);
      setSession(next);
      setStatus(nextStatus);
      setNotice(nextNotice);
      setErrorMessage(null);
      if (mode === "guest") {
        saveStoredSession(next);
      }
      clearSessionCaches();
    },
    [clearSessionCaches],
  );

  const isEpochCurrent = useCallback((epoch: number, workspaceId?: string) => {
    if (epoch !== epochRef.current) return false;
    if (workspaceId && workspaceId !== workspaceRef.current) return false;
    return true;
  }, []);

  const startNewSession = useCallback(
    async (reason: "manual" | "expired" | "retry" = "manual") => {
      setIsBusy(true);
      setErrorMessage(null);
      try {
        const created = await apiClient.createSession();
        const nextNotice: SessionNotice | null =
          reason === "expired"
            ? {
                variant: "warning",
                text: "Phiên học trước đã hết hạn. Đã tạo phiên học mới và làm mới toàn bộ dữ liệu.",
              }
            : reason === "manual"
              ? {
                  variant: "success",
                  text: "Đã mở phiên học mới. Tài liệu, hội thoại và kết quả trắc nghiệm đã được làm mới.",
                }
              : null;

        applySession(created, "active", nextNotice);
        if (reason === "manual") {
          pushToast({
            variant: "success",
            title: "Đã tạo phiên học mới",
            description: `Workspace ${created.workspace_id.slice(0, 16)}… sẵn sàng.`,
          });
        } else if (reason === "expired") {
          pushToast({
            variant: "warning",
            title: "Phiên học đã hết hạn",
            description: "Hệ thống đã tự động khởi tạo phiên học mới.",
          });
        }
        return created;
      } catch (err) {
        const msg =
          err instanceof ApiClientError
            ? err.message
            : "Không thể kết nối tới máy chủ để khởi tạo phiên học.";
        setErrorMessage(msg);
        if (!session) {
          setStatus("error");
        }
        pushToast({
          variant: "error",
          title: "Không thể tạo phiên học",
          description: msg,
        });
        return null;
      } finally {
        setIsBusy(false);
      }
    },
    [applySession, pushToast, session],
  );

  const switchToAccountWorkspace = useCallback(async (): Promise<boolean> => {
    if (authStatus !== "authenticated" || !user) return false;
    setIsBusy(true);
    setErrorMessage(null);
    try {
      const result = await auth.requestWithAccess(async (accessToken) => {
        const ws = await apiClient.getAccountWorkspace(accessToken);
        return { accessToken, ws };
      });
      const acctSession: SessionResponse = {
        token: result.accessToken,
        workspace_id: result.ws.workspace_id,
        corpus_id: result.ws.corpus_id,
        expires_at: Date.now() / 1000 + 3600,
      };
      applySession(
        acctSession,
        "active",
        {
          variant: "success",
          text: `Đang học trong không gian tài khoản (${user.email}). Dữ liệu được lưu bền vững sau khi đăng xuất.`,
        },
        "account",
      );
      savePreferredAccountUserId(user.id);
      return true;
    } catch (err) {
      const msg =
        err instanceof ApiClientError
          ? err.message
          : "Không thể kích hoạt không gian học tập tài khoản.";
      setErrorMessage(msg);
      pushToast({ variant: "error", title: "Không gian tài khoản chưa sẵn sàng", description: msg });
      return false;
    } finally {
      setIsBusy(false);
    }
  }, [applySession, auth, authStatus, pushToast, user]);

  const switchToGuestWorkspace = useCallback(async (): Promise<void> => {
    savePreferredAccountUserId(null);
    const stored = loadStoredSession();
    if (stored && !isSessionExpired(stored)) {
      applySession(
        stored,
        "active",
        { variant: "info", text: "Đã chuyển sang phiên học ẩn danh tạm thời (dữ liệu tài khoản vẫn được bảo toàn)." },
        "guest",
      );
      return;
    }
    await startNewSession("manual");
  }, [applySession, startNewSession]);

  const markSessionExpiredAndRecover = useCallback(async () => {
    if (bootstrappingRef.current) {
      return;
    }
    if (recoveringRef.current) {
      return recoveringRef.current;
    }
    recoveringRef.current = (async () => {
      if (workspaceModeRef.current === "account") {
        const refreshedOk = await switchToAccountWorkspace();
        if (!refreshedOk) {
          await switchToGuestWorkspace();
        }
        return;
      }
      saveStoredSession(null);
      await startNewSession("expired");
    })().finally(() => {
      recoveringRef.current = null;
    });
    return recoveringRef.current;
  }, [startNewSession, switchToAccountWorkspace, switchToGuestWorkspace]);

  const deleteCurrentSession = useCallback(async () => {
    if (!session) return false;
    setIsBusy(true);
    const activeToken = session.token;
    try {
      const result = await apiClient.deleteCurrentSession(activeToken);
      const nextNotice: SessionNotice = result.pending
        ? {
            variant: "info",
            text: "Đã thu hồi phiên học hiện tại (HTTP 202). Máy chủ đang tiếp tục dọn dẹp trong nền.",
          }
        : {
            variant: "success",
            text: "Đã xóa phiên học hiện tại và toàn bộ dữ liệu tài liệu trong phiên.",
          };

      applySession(null, "deleted", nextNotice);
      pushToast({
        variant: result.pending ? "info" : "success",
        title: result.pending ? "Phiên đã kết thúc, đang dọn trong nền" : "Đã xóa phiên học",
        description: nextNotice.text,
      });
      return true;
    } catch (err) {
      if (err instanceof ApiClientError && err.requiresSessionReset) {
        return false;
      }
      const msg =
        err instanceof ApiClientError ? err.message : "Không thể xóa phiên học hiện tại.";
      pushToast({
        variant: "error",
        title: "Xóa phiên thất bại",
        description: msg,
      });
      return false;
    } finally {
      setIsBusy(false);
    }
  }, [applySession, pushToast, session]);

  useEffect(() => {
    apiClient.setUnauthorizedHandler(() => {
      void markSessionExpiredAndRecover();
    });
    return () => apiClient.setUnauthorizedHandler(undefined);
  }, [markSessionExpiredAndRecover]);

  // Initial session bootstrap (StrictMode-safe single-flight)
  useEffect(() => {
    let active = true;
    bootstrappingRef.current = true;
    void runSingleFlightBootstrap().then((outcome) => {
      bootstrappingRef.current = false;
      if (!active) return;
      if (outcome.session) {
        applySession(outcome.session, outcome.status, outcome.notice);
      } else {
        setStatus(outcome.status);
        setErrorMessage(outcome.errorMessage);
      }
      if (outcome.toast) {
        pushToast(outcome.toast);
      }
    });
    return () => {
      active = false;
    };
    // Run once per mount
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // C63: Reset caches and drop account scope immediately on logout or account switch.
  useEffect(() => {
    const nextUserId = user?.id ?? null;
    if (prevAuthUserIdRef.current !== null && prevAuthUserIdRef.current !== nextUserId) {
      savePreferredAccountUserId(null);
      clearSessionCaches();
      if (workspaceModeRef.current === "account") {
        void switchToGuestWorkspace();
      }
    }
    prevAuthUserIdRef.current = nextUserId;
  }, [clearSessionCaches, switchToGuestWorkspace, user?.id]);

  // Restore Account Workspace automatically across page reload for the exact same authenticated user.
  const restoredAccountRef = useRef(false);
  useEffect(() => {
    if (restoredAccountRef.current) return;
    if (authStatus !== "authenticated" || !user || status !== "active" || workspaceMode !== "guest") return;
    const preferredUserId = loadPreferredAccountUserId();
    if (preferredUserId && preferredUserId === user.id) {
      restoredAccountRef.current = true;
      void switchToAccountWorkspace();
    }
  }, [authStatus, status, switchToAccountWorkspace, user, workspaceMode]);

  // Periodic expiration watch every 15 seconds (guest sessions only)
  useEffect(() => {
    if (!session || status !== "active" || workspaceMode === "account") return;
    const timer = window.setInterval(() => {
      if (isSessionExpired(session)) {
        void markSessionExpiredAndRecover();
      }
    }, 15_000);
    return () => window.clearInterval(timer);
  }, [markSessionExpiredAndRecover, session, status, workspaceMode]);

  return (
    <SessionContext.Provider
      value={{
        session,
        status,
        workspaceMode,
        sessionEpoch,
        notice,
        errorMessage,
        isBusy,
        clearNotice: () => setNotice(null),
        isEpochCurrent,
        startNewSession,
        deleteCurrentSession,
        markSessionExpiredAndRecover,
        switchToAccountWorkspace,
        switchToGuestWorkspace,
      }}
    >
      {children}
    </SessionContext.Provider>
  );
}

export function useSession(): SessionContextValue {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error("useSession must be used within SessionProvider");
  return ctx;
}
