import {
  AlertCircle,
  Bot,
  Check,
  Clock,
  Copy,
  Info,
  Loader2,
  Send,
  Sparkles,
  Square,
  Trash2,
  User,
} from "lucide-react";
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { apiClient, USE_MOCK_API } from "@/api/client";
import { ApiClientError, isAbortError } from "@/api/errors";
import { useAuth } from "@/auth/context";
import { MAX_CHAT_QUERY_LENGTH, sanitizeChatHistory, validateChatQuery } from "@/api/validation";
import { CitationList } from "@/components/shared/CitationList";
import { GenerationModeBanner } from "@/components/shared/GenerationModeBanner";
import { MarkdownContent } from "@/components/shared/MarkdownContent";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Textarea } from "@/components/ui/Input";
import { cn } from "@/lib/utils";
import { useSession } from "@/session/SessionContext";
import { useWorkspaceStore, type ChatMessageItem } from "@/session/StudyWorkspaceStore";

const SUGGESTED_QUESTIONS = [
  "Cây AVL là gì và độ phức tạp tìm kiếm là bao nhiêu?",
  "Thuật toán Dijkstra hoạt động như thế nào?",
  "Nó có chạy đúng khi đồ thị có cạnh trọng số âm không?",
  "So sánh độ phức tạp thuật toán Merge Sort?",
];

export function ChatPage() {
  const queryClient = useQueryClient();
  const { status: authStatus, user, auth } = useAuth();
  const { session, status, workspaceMode, sessionEpoch, isEpochCurrent } = useSession();
  const { chatMessages, setChatMessages, chatThreadId, clearChat, chatDraft, setChatDraft } = useWorkspaceStore();

  const isAccountChatMode = workspaceMode === "account" && authStatus === "authenticated" && Boolean(user);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [isSending, setIsSending] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const conversationsQuery = useQuery({
    queryKey: ["learning", "conversations", user?.id],
    queryFn: ({ signal }) =>
      auth.requestWithAccess((token) => apiClient.listConversations(token, 20, 0, signal)),
    enabled: isAccountChatMode,
  });

  const handleOpenConversation = async (conversationId: string) => {
    try {
      const detail = await auth.requestWithAccess((token) =>
        apiClient.getConversation(token, conversationId),
      );
      setActiveConversationId(detail.conversation_id);
      setChatMessages(
        detail.messages.map((m) => ({
          id: m.message_id,
          role: m.role,
          content: m.content,
          citations: m.citations,
          generation_mode: m.generation_mode,
          generation_error: m.generation_error,
          createdAt: new Date(m.created_at).getTime(),
        })),
      );
    } catch {
      // Ignore load failure
    }
  };

  const handleDeleteConversation = async (conversationId: string) => {
    try {
      await auth.requestWithAccess((token) => apiClient.deleteConversation(token, conversationId));
      if (activeConversationId === conversationId) {
        setActiveConversationId(null);
        clearChat();
      }
      void queryClient.invalidateQueries({ queryKey: ["learning", "conversations"] });
    } catch {
      // Ignore delete failure
    }
  };

  const abortRef = useRef<AbortController | null>(null);
  const inFlightRef = useRef(false);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLTextAreaElement | null>(null);

  // Abort any pending wait when session changes/expires/deletes
  useEffect(() => {
    return () => {
      abortRef.current?.abort();
      abortRef.current = null;
      inFlightRef.current = false;
      setIsSending(false);
    };
  }, [sessionEpoch]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView?.({ behavior: "smooth", block: "nearest" });
  }, [chatMessages.length, isSending]);

  const submitQuery = async (rawQuery: string) => {
    if (!session || status !== "active") return;
    if (inFlightRef.current || isSending) return;

    const check = validateChatQuery(rawQuery);
    if (!check.valid) {
      setValidationError(check.error || "Câu hỏi không hợp lệ.");
      return;
    }

    setValidationError(null);
    const query = check.value;
    const capturedEpoch = sessionEpoch;
    const capturedWorkspace = session.workspace_id;

    // Sanitize prior valid turns before appending the new prompt
    const historyToSend = sanitizeChatHistory(
      chatMessages.map((m) => ({
        role: m.role,
        content: m.content,
        error: m.error,
      })),
    );

    const userMsg: ChatMessageItem = {
      id: `msg_u_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
      role: "user",
      content: query,
      createdAt: Date.now(),
    };

    setChatMessages((prev) => [...prev, userMsg]);
    if (rawQuery === chatDraft) {
      setChatDraft("");
    }

    const controller = new AbortController();
    abortRef.current = controller;
    inFlightRef.current = true;
    setIsSending(true);

    try {
      const conversationKey = activeConversationId || chatThreadId;
      const response = await apiClient.chat(
        session.token,
        query,
        historyToSend,
        controller.signal,
        conversationKey,
      );
      if (!isEpochCurrent(capturedEpoch, capturedWorkspace)) {
        return;
      }

      const assistantMsg: ChatMessageItem = {
        id: `msg_a_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        role: "assistant",
        content: response.answer,
        citations: response.citations,
        confidence_score: response.confidence_score,
        is_safe: response.is_safe,
        generation_mode: response.generation_mode,
        generation_error: response.generation_error,
        resolved_query: response.resolved_query,
        query_type: response.query_type,
        evidence_reused: response.evidence_reused,
        process_time_ms: response.process_time_ms,
        createdAt: Date.now(),
      };
      setChatMessages((prev) => [...prev, assistantMsg]);

      // State 6.7.3: Persist conversation turns in Account Workspace mode
      if (isAccountChatMode) {
        void auth
          .requestWithAccess(async (token) => {
            let convId = activeConversationId;
            if (!convId) {
              const created = await apiClient.createConversation(token, query.slice(0, 80));
              convId = created.conversation_id;
              setActiveConversationId(convId);
            }
            await apiClient.appendChatMessage(token, convId, { role: "user", content: query });
            await apiClient.appendChatMessage(token, convId, {
              role: "assistant",
              content: response.answer,
              citations: response.citations,
              generation_mode: response.generation_mode,
              generation_error: response.generation_error,
              provenance: "rag_chat",
            });
            void queryClient.invalidateQueries({ queryKey: ["learning", "conversations"] });
          })
          .catch(() => {});
      }
    } catch (err) {
      if (!isEpochCurrent(capturedEpoch, capturedWorkspace)) {
        return;
      }

      const cancelled = isAbortError(err);
      const message =
        err instanceof ApiClientError
          ? err.message
          : "Không thể nhận phản hồi từ máy chủ. Vui lòng thử lại.";

      const errorMsg: ChatMessageItem = {
        id: `msg_e_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        role: "assistant",
        content: cancelled
          ? "Đã dừng chờ phản hồi trên trình duyệt. Lưu ý: nếu yêu cầu đã được gửi đi, tác vụ phía máy chủ có thể vẫn tiếp tục xử lý ở nền và không tự động bị hủy."
          : message,
        error: true,
        createdAt: Date.now(),
      };
      setChatMessages((prev) => [...prev, errorMsg]);
    } finally {
      if (isEpochCurrent(capturedEpoch, capturedWorkspace)) {
        inFlightRef.current = false;
        abortRef.current = null;
        setIsSending(false);
      }
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void submitQuery(chatDraft);
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void submitQuery(chatDraft);
    }
  };

  const handleCopyAnswer = async (item: ChatMessageItem) => {
    try {
      await navigator.clipboard.writeText(item.content);
      setCopiedId(item.id);
      window.setTimeout(() => setCopiedId((prev) => (prev === item.id ? null : prev)), 1800);
    } catch {
      // Clipboard unavailable
    }
  };

  const handleCancelWait = () => {
    abortRef.current?.abort();
  };

  const trimmedLen = chatDraft.trim().length;
  const overLimit = trimmedLen > MAX_CHAT_QUERY_LENGTH;

  return (
    <div className="flex h-full flex-col gap-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Hỏi đáp AI môn DSA</h1>
          <p className="mt-1 text-sm text-[var(--text-muted)]">
            Hỏi đáp trực tiếp dựa trên tài liệu bạn đã tải lên.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={chatMessages.length === 0 || isSending}
            onClick={() => {
              setActiveConversationId(null);
              clearChat();
            }}
          >
            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Xóa hội thoại</span>
          </Button>
        </div>
      </div>

      {isAccountChatMode && (conversationsQuery.data?.items.length ?? 0) > 0 && (
        <div className="flex flex-wrap items-center gap-2 rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/40 px-3 py-2 text-xs">
          <span className="font-semibold text-[var(--text-muted)]">Hội thoại đã lưu:</span>
          {conversationsQuery.data!.items.slice(0, 8).map((conv) => (
            <div key={conv.conversation_id} className="inline-flex items-center gap-1 rounded-full border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1">
              <button
                type="button"
                onClick={() => void handleOpenConversation(conv.conversation_id)}
                className={cn(
                  "max-w-[160px] truncate cursor-pointer hover:underline",
                  activeConversationId === conv.conversation_id && "font-semibold text-[var(--primary)]",
                )}
              >
                {conv.title}
              </button>
              <button
                type="button"
                aria-label={`Xóa hội thoại ${conv.title}`}
                onClick={() => void handleDeleteConversation(conv.conversation_id)}
                className="text-[var(--text-muted)] hover:text-red-600 cursor-pointer"
              >
                ×
              </button>
            </div>
          ))}
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => {
              setActiveConversationId(null);
              clearChat();
            }}
          >
            + Mới
          </Button>
        </div>
      )}

      {/* Empty state with suggested questions */}
      {chatMessages.length === 0 && !isSending ? (
        <Card>
          <CardContent className="space-y-4 p-6">
            <div className="flex items-start gap-3">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[var(--accent-soft)] text-[var(--accent-text)]">
                <Sparkles className="h-4 w-4" aria-hidden="true" />
              </div>
              <div>
                <h2 className="text-base font-semibold">Bắt đầu phiên hỏi đáp tài liệu DSA</h2>
                <p className="mt-1 text-sm text-[var(--text-muted)]">
                  Chọn câu hỏi gợi ý hoặc nhập câu hỏi của bạn. Câu trả lời được tổng hợp từ tài liệu trong phiên hiện tại.
                </p>
              </div>
            </div>

            <div className="grid gap-2.5 sm:grid-cols-2">
              {SUGGESTED_QUESTIONS.map((q) => (
                <button
                  key={q}
                  type="button"
                  disabled={!session || isSending}
                  onClick={() => void submitQuery(q)}
                  className="rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/50 p-3 text-left text-sm transition-colors hover:border-[var(--primary)] hover:bg-[var(--accent-soft)]/50 cursor-pointer disabled:opacity-50"
                >
                  {q}
                </button>
              ))}
            </div>

            {USE_MOCK_API && (
              <div className="rounded-lg border border-blue-200 bg-[var(--accent-soft)] px-3.5 py-2.5 text-xs text-[var(--accent-text)] dark:border-blue-900">
                <strong>Mẹo thử Mock Mode:</strong> Thử hỏi nối tiếp 2 lượt (ví dụ hỏi Dijkstra rồi hỏi <em>"Thuật toán Dijkstra có chạy đúng khi đồ thị có cạnh trọng số âm không?”</em>), hoặc gõ từ khóa <code>extractive</code>, <code>abstain</code>, <code>504</code>, <code>429</code> để kiểm tra từng trạng thái phản hồi.
              </div>
            )}

            <p className="text-xs text-[var(--text-muted)]">
              Chưa thấy tài liệu phù hợp? Vào mục{" "}
              <Link to="/documents" className="text-[var(--primary)] underline underline-offset-2">
                Tài liệu
              </Link>{" "}
              để tải thêm PDF/DOCX.
            </p>
          </CardContent>
        </Card>
      ) : (
        /* Message Thread */
        <div className="space-y-4" aria-live="polite" aria-label="Lịch sử hội thoại">
          {chatMessages.map((item) => {
            const isUser = item.role === "user";
            return (
              <div
                key={item.id}
                data-testid={`chat-message-${item.role}`}
                className={cn(
                  "rounded-2xl border p-4 sm:p-5",
                  isUser
                    ? "ml-auto max-w-3xl border-blue-200 bg-[var(--accent-soft)]/60 dark:border-blue-900"
                    : item.error
                      ? "mr-auto max-w-4xl border-[var(--danger-border)] bg-[var(--danger-bg)]/70 text-[var(--danger-text)]"
                      : "mr-auto max-w-4xl border-[var(--border)] bg-[var(--surface)]",
                )}
              >
                <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 text-xs font-semibold">
                    {isUser ? (
                      <>
                        <span className="flex h-6 w-6 items-center justify-center rounded-full bg-[var(--primary)] text-[var(--primary-fg)]">
                          <User className="h-3.5 w-3.5" aria-hidden="true" />
                        </span>
                        <span>Bạn</span>
                      </>
                    ) : (
                      <>
                        <span className="flex h-6 w-6 items-center justify-center rounded-full bg-[var(--surface-muted)] text-[var(--text)]">
                          <Bot className="h-3.5 w-3.5" aria-hidden="true" />
                        </span>
                        <span>Trợ lý DSA</span>
                      </>
                    )}
                  </div>

                  {!isUser && !item.error && (
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => void handleCopyAnswer(item)}
                      aria-label="Sao chép câu trả lời"
                      className="h-7 px-2 text-xs"
                    >
                      {copiedId === item.id ? (
                        <>
                          <Check className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                          <span>Đã chép</span>
                        </>
                      ) : (
                        <>
                          <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>Sao chép</span>
                        </>
                      )}
                    </Button>
                  )}
                </div>

                {!isUser && !item.error && (
                  <GenerationModeBanner
                    mode={item.generation_mode}
                    errorCode={item.generation_error}
                    isSafe={item.is_safe ?? true}
                  />
                )}

                {isUser ? (
                  <p className="whitespace-pre-wrap text-sm leading-relaxed">{item.content}</p>
                ) : item.error ? (
                  <div className="flex items-start gap-2 text-sm">
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                    <p className="whitespace-pre-wrap leading-relaxed">{item.content}</p>
                  </div>
                ) : (
                  <MarkdownContent content={item.content} />
                )}

                {!isUser && !item.error && (
                  <div className="mt-3 space-y-2">
                    {item.citations && item.citations.length > 0 && (
                      <CitationList citations={item.citations} defaultOpen={item.generation_mode === "extractive"} />
                    )}

                    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 pt-1 text-xs text-[var(--text-muted)]">
                      {typeof item.confidence_score === "number" &&
                        item.generation_mode !== "abstained" &&
                        item.generation_mode !== "unavailable" &&
                        item.generation_mode !== "conversational" &&
                        item.generation_mode !== "clarification" && (
                          <span
                            className="inline-flex items-center gap-1"
                            title="Chỉ số nội bộ kết hợp tỷ lệ độ phủ trích dẫn và độ liên quan của đoạn nguồn truy xuất; không phải xác suất đúng tuyệt đối."
                          >
                            <Info className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                            <span>
                              Điểm hỗ trợ nguồn: <strong className="text-[var(--text)]">{item.confidence_score.toFixed(2)}/1</strong>{" "}
                              (độ phủ trích dẫn & độ liên quan truy xuất, không phải xác suất đúng)
                            </span>
                          </span>
                        )}
                      {item.evidence_reused && (
                        <Badge variant="outline" title="Tái sử dụng bằng chứng đã xác minh trong cùng phiên tài liệu">
                          Tái sử dụng bằng chứng
                        </Badge>
                      )}
                      {item.process_time_ms && (
                        <span className="inline-flex items-center gap-1">
                          <Clock className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                          <span>Thời gian xử lý API: {item.process_time_ms} ms</span>
                        </span>
                      )}
                    </div>
                  </div>
                )}
              </div>
            );
          })}

          {isSending && (
            <div
              role="status"
              className="mr-auto flex max-w-2xl flex-col gap-3 rounded-2xl border border-blue-200 bg-[var(--accent-soft)]/50 p-4 text-sm dark:border-blue-900"
            >
              <div className="flex items-center gap-2 font-medium text-[var(--accent-text)]">
                <Loader2 className="h-4 w-4 animate-spin shrink-0" aria-hidden="true" />
                <span>Đang tìm kiếm trong tài liệu và tổng hợp câu trả lời…</span>
              </div>
              <p className="text-xs text-[var(--text-muted)]">
                Trên môi trường CPU, bước Reranking và sinh câu trả lời có thể mất vài giây tới tối đa 90 giây.
              </p>
              <div>
                <Button type="button" variant="outline" size="sm" onClick={handleCancelWait}>
                  <Square className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Dừng chờ phản hồi</span>
                </Button>
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>
      )}

      {/* Composer */}
      <form
        onSubmit={handleSubmit}
        className={cn(
          "mt-auto rounded-2xl border border-[var(--border-strong)] bg-[var(--surface)] p-3 shadow-md",
          chatMessages.length > 0 && "sticky bottom-3",
        )}
      >
        <label htmlFor="chat-query-input" className="sr-only">
          Nhập câu hỏi DSA của bạn
        </label>
        <Textarea
          ref={inputRef}
          id="chat-query-input"
          value={chatDraft}
          onChange={(e) => {
            setChatDraft(e.target.value);
            if (validationError) setValidationError(null);
          }}
          onKeyDown={handleKeyDown}
          disabled={!session || status !== "active" || isSending}
          placeholder="Nhập câu hỏi về tài liệu của bạn…"
          rows={2}
          className="min-h-[60px] border-0 bg-transparent px-1 py-1 focus:ring-0"
        />

        {(validationError || overLimit) && (
          <p role="alert" className="mt-1 px-1 text-xs text-[var(--danger-text)]">
            {validationError || `Câu hỏi tối đa ${MAX_CHAT_QUERY_LENGTH} ký tự (hiện tại ${trimmedLen}).`}
          </p>
        )}

        <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border)] pt-2">
          <div className="flex items-center gap-2 text-xs text-[var(--text-muted)]">
            <span className={cn(overLimit && "font-semibold text-[var(--danger-text)]")}>
              {trimmedLen}/{MAX_CHAT_QUERY_LENGTH} ký tự
            </span>
            <span>·</span>
            <Badge variant="outline" className="text-[11px]">
              Gửi tối đa 6 tin gần nhất
            </Badge>
          </div>

          <Button
            type="submit"
            disabled={!session || status !== "active" || isSending || trimmedLen === 0 || overLimit}
            loading={isSending}
          >
            {!isSending && <Send className="h-4 w-4" aria-hidden="true" />}
            <span>{isSending ? "Đang xử lý…" : "Gửi câu hỏi"}</span>
          </Button>
        </div>
      </form>
    </div>
  );
}
