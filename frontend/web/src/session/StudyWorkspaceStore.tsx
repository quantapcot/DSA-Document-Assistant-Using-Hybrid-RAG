import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { useSession } from "@/session/SessionContext";
import type {
  Citation,
  GenerationErrorCode,
  GenerationMode,
  QuizApiResult,
  QuizAttemptResponse,
  QuizGenerationMode,
  QuizMode,
  RoadmapResponse,
} from "@/types/api";

export const ACTIVE_QUIZ_ATTEMPT_STORAGE_KEY = "dsa_active_quiz_attempt_v1";

export interface StoredActiveAttemptRef {
  attemptId: string;
  workspaceId: string;
  mode: QuizMode;
}

export function saveActiveAttemptRef(ref: StoredActiveAttemptRef | null): void {
  try {
    if (typeof window === "undefined" || !window.sessionStorage) return;
    if (!ref) {
      window.sessionStorage.removeItem(ACTIVE_QUIZ_ATTEMPT_STORAGE_KEY);
    } else {
      window.sessionStorage.setItem(ACTIVE_QUIZ_ATTEMPT_STORAGE_KEY, JSON.stringify(ref));
    }
  } catch {
    // Ignore storage unavailability
  }
}

export function loadActiveAttemptRef(): StoredActiveAttemptRef | null {
  try {
    if (typeof window === "undefined" || !window.sessionStorage) return null;
    const raw = window.sessionStorage.getItem(ACTIVE_QUIZ_ATTEMPT_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<StoredActiveAttemptRef>;
    if (
      typeof parsed?.attemptId === "string" &&
      parsed.attemptId &&
      typeof parsed?.workspaceId === "string" &&
      parsed.workspaceId &&
      (parsed.mode === "exam" || parsed.mode === "practice")
    ) {
      return {
        attemptId: parsed.attemptId,
        workspaceId: parsed.workspaceId,
        mode: parsed.mode,
      };
    }
    return null;
  } catch {
    return null;
  }
}

export interface ChatMessageItem {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
  confidence_score?: number;
  is_safe?: boolean;
  generation_mode?: GenerationMode | null;
  generation_error?: GenerationErrorCode | null;
  resolved_query?: string | null;
  query_type?: string | null;
  evidence_reused?: boolean;
  process_time_ms?: string | null;
  error?: boolean;
  createdAt: number;
}

function createChatThreadId(): string {
  return `thread_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 10)}`;
}

export interface QuizSessionState {
  topicInput: string;
  requestedCount: number;
  quizMode: QuizMode;
  quizGenerationMode: QuizGenerationMode;
  serverAttempt: QuizAttemptResponse | null;
  quiz: QuizApiResult | null;
  selectedAnswers: Record<number, number>;
  submittedAnswers: Record<number, number> | null;
  practiceRevealed: Record<number, boolean>;
  recentGuestStemsByTopic: Record<string, string[]>;
  currentIndex: number;
  error: string | null;
}

export interface StudyTopicsViewState {
  topicFilter: string;
  includeMentionedOnly: boolean;
  roadmapTopic: string;
  roadmapResult: RoadmapResponse | null;
  roadmapError: string | null;
}

const DEFAULT_QUIZ_STATE: QuizSessionState = {
  topicInput: "",
  requestedCount: 5,
  quizMode: "exam",
  quizGenerationMode: "topic_based",
  serverAttempt: null,
  quiz: null,
  selectedAnswers: {},
  submittedAnswers: null,
  practiceRevealed: {},
  recentGuestStemsByTopic: {},
  currentIndex: 0,
  error: null,
};

const DEFAULT_TOPICS_STATE: StudyTopicsViewState = {
  topicFilter: "",
  includeMentionedOnly: true,
  roadmapTopic: "",
  roadmapResult: null,
  roadmapError: null,
};

interface WorkspaceStoreValue {
  chatMessages: ChatMessageItem[];
  setChatMessages: React.Dispatch<React.SetStateAction<ChatMessageItem[]>>;
  chatThreadId: string;
  clearChat: () => void;
  chatDraft: string;
  setChatDraft: (draft: string) => void;
  quizState: QuizSessionState;
  setQuizState: React.Dispatch<React.SetStateAction<QuizSessionState>>;
  resetQuizAttempt: () => void;
  studyTopicsState: StudyTopicsViewState;
  setStudyTopicsState: React.Dispatch<React.SetStateAction<StudyTopicsViewState>>;
}

const WorkspaceStoreContext = createContext<WorkspaceStoreValue | null>(null);

export function StudyWorkspaceStoreProvider({ children }: { children: ReactNode }) {
  const { session, sessionEpoch } = useSession();
  const prevWorkspaceIdRef = useRef<string | null>(null);

  const [chatMessages, setChatMessages] = useState<ChatMessageItem[]>([]);
  const [chatThreadId, setChatThreadId] = useState<string>(() => createChatThreadId());
  const [chatDraft, setChatDraft] = useState("");
  const [quizState, setQuizState] = useState<QuizSessionState>(DEFAULT_QUIZ_STATE);
  const [studyTopicsState, setStudyTopicsState] = useState<StudyTopicsViewState>(DEFAULT_TOPICS_STATE);

  // Absolute session isolation: reset every local study state on session change/expiry/deletion.
  // Preserve sessionStorage active attempt ref during initial reload hydration until the owning workspace restores;
  // clear it immediately when leaving/deleting the owning workspace.
  useEffect(() => {
    setChatMessages([]);
    setChatThreadId(createChatThreadId());
    setChatDraft("");
    setQuizState(DEFAULT_QUIZ_STATE);
    setStudyTopicsState(DEFAULT_TOPICS_STATE);

    const prevWs = prevWorkspaceIdRef.current;
    const nextWs = session?.workspace_id ?? null;
    if (prevWs !== null && prevWs !== nextWs) {
      const saved = loadActiveAttemptRef();
      if (saved && saved.workspaceId === prevWs) {
        saveActiveAttemptRef(null);
      }
    }
    if (nextWs !== null) {
      prevWorkspaceIdRef.current = nextWs;
    }
  }, [session?.workspace_id, sessionEpoch]);

  const clearChat = useCallback(() => {
    setChatMessages([]);
    setChatThreadId(createChatThreadId());
  }, []);

  const resetQuizAttempt = useCallback(() => {
    saveActiveAttemptRef(null);
    setQuizState((prev) => ({
      ...prev,
      serverAttempt: null,
      quiz: null,
      selectedAnswers: {},
      submittedAnswers: null,
      practiceRevealed: {},
      currentIndex: 0,
      error: null,
    }));
  }, []);

  return (
    <WorkspaceStoreContext.Provider
      value={{
        chatMessages,
        setChatMessages,
        chatThreadId,
        clearChat,
        chatDraft,
        setChatDraft,
        quizState,
        setQuizState,
        resetQuizAttempt,
        studyTopicsState,
        setStudyTopicsState,
      }}
    >
      {children}
    </WorkspaceStoreContext.Provider>
  );
}

export function useWorkspaceStore(): WorkspaceStoreValue {
  const ctx = useContext(WorkspaceStoreContext);
  if (!ctx) throw new Error("useWorkspaceStore must be used within StudyWorkspaceStoreProvider");
  return ctx;
}
