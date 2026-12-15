import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { useSession } from "@/session/SessionContext";
import type {
  Citation,
  GenerationErrorCode,
  GenerationMode,
  QuizApiResult,
  RoadmapResponse,
} from "@/types/api";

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
  quiz: QuizApiResult | null;
  selectedAnswers: Record<number, number>;
  submittedAnswers: Record<number, number> | null;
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
  quiz: null,
  selectedAnswers: {},
  submittedAnswers: null,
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
  const { sessionEpoch } = useSession();

  const [chatMessages, setChatMessages] = useState<ChatMessageItem[]>([]);
  const [chatThreadId, setChatThreadId] = useState<string>(() => createChatThreadId());
  const [chatDraft, setChatDraft] = useState("");
  const [quizState, setQuizState] = useState<QuizSessionState>(DEFAULT_QUIZ_STATE);
  const [studyTopicsState, setStudyTopicsState] = useState<StudyTopicsViewState>(DEFAULT_TOPICS_STATE);

  // Absolute session isolation: reset every local study state on session change/expiry/deletion
  useEffect(() => {
    setChatMessages([]);
    setChatThreadId(createChatThreadId());
    setChatDraft("");
    setQuizState(DEFAULT_QUIZ_STATE);
    setStudyTopicsState(DEFAULT_TOPICS_STATE);
  }, [sessionEpoch]);

  const clearChat = useCallback(() => {
    setChatMessages([]);
    setChatThreadId(createChatThreadId());
  }, []);

  const resetQuizAttempt = useCallback(() => {
    setQuizState((prev) => ({
      ...prev,
      quiz: null,
      selectedAnswers: {},
      submittedAnswers: null,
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
