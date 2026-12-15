import type { ChatTurn } from "@/types/api";

export const MAX_CHAT_QUERY_LENGTH = 2000;
export const MAX_HISTORY_MESSAGES = 6;
export const MAX_HISTORY_CONTENT_LENGTH = 500;
export const MAX_TOPIC_LENGTH = 150;
export const MIN_QUIZ_QUESTIONS = 1;
export const MAX_QUIZ_QUESTIONS = 5;
export const MAX_UPLOAD_FILES = 10;
export const MAX_UPLOAD_BYTES = 15 * 1024 * 1024; // 15 MiB
export const SUPPORTED_EXTENSIONS = [".pdf", ".docx", ".png", ".jpg", ".jpeg"] as const;

export interface RawChatHistoryMessage {
  role: string;
  content: string;
  error?: boolean;
}

export function sanitizeChatHistory(
  messages: RawChatHistoryMessage[] | null | undefined,
  maxMessages = MAX_HISTORY_MESSAGES,
): ChatTurn[] {
  if (!messages || messages.length === 0) return [];
  const sanitized: ChatTurn[] = [];
  for (const item of messages) {
    if (!item || item.error) continue;
    if (item.role !== "user" && item.role !== "assistant") continue;
    const trimmed = String(item.content ?? "").trim();
    if (!trimmed) continue;
    sanitized.push({
      role: item.role,
      content: trimmed.slice(0, MAX_HISTORY_CONTENT_LENGTH),
    });
  }
  return sanitized.slice(-maxMessages);
}

export function validateChatQuery(raw: string): { valid: boolean; value: string; error?: string } {
  const trimmed = raw.trim();
  if (!trimmed) {
    return { valid: false, value: "", error: "Vui lòng nhập câu hỏi trước khi gửi." };
  }
  if (trimmed.length > MAX_CHAT_QUERY_LENGTH) {
    return {
      valid: false,
      value: trimmed,
      error: `Câu hỏi tối đa ${MAX_CHAT_QUERY_LENGTH} ký tự (hiện tại ${trimmed.length} ký tự).`,
    };
  }
  return { valid: true, value: trimmed };
}

export function validateTopicInput(raw: string, required = true): { valid: boolean; value: string; error?: string } {
  const normalized = raw.normalize("NFKC").replace(/\s+/g, " ").trim();
  if (!normalized) {
    if (!required) return { valid: true, value: "" };
    return { valid: false, value: "", error: "Chủ đề không được để trống." };
  }
  if (normalized.length > MAX_TOPIC_LENGTH) {
    return {
      valid: false,
      value: normalized,
      error: `Chủ đề tối đa ${MAX_TOPIC_LENGTH} ký tự (hiện tại ${normalized.length} ký tự).`,
    };
  }
  return { valid: true, value: normalized };
}

export function validateQuizCount(count: number): { valid: boolean; value: number; error?: string } {
  if (!Number.isInteger(count) || count < MIN_QUIZ_QUESTIONS || count > MAX_QUIZ_QUESTIONS) {
    return {
      valid: false,
      value: count,
      error: `Số câu hỏi phải nằm trong khoảng ${MIN_QUIZ_QUESTIONS} đến ${MAX_QUIZ_QUESTIONS}.`,
    };
  }
  return { valid: true, value: count };
}

export function getFileExtension(filename: string): string {
  const dot = filename.lastIndexOf(".");
  return dot >= 0 ? filename.slice(dot).toLowerCase() : "";
}

export function validateUploadFile(file: { name: string; size: number }): { valid: boolean; error?: string } {
  const ext = getFileExtension(file.name);
  if (!SUPPORTED_EXTENSIONS.includes(ext as (typeof SUPPORTED_EXTENSIONS)[number])) {
    return { valid: false, error: "Chỉ hỗ trợ định dạng .pdf, .docx, .png, .jpg và .jpeg." };
  }
  if (file.size === 0) {
    return { valid: false, error: "Tệp rỗng (0 bytes)." };
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    return { valid: false, error: "Vượt giới hạn 15 MB mỗi tệp." };
  }
  return { valid: true };
}
