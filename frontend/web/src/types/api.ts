export interface StudyTimeouts {
  chat: number;
  quiz: number;
  revision: number;
  [key: string]: number;
}

export interface HealthResponse {
  status: string;
  service: string;
  environment: string;
  version: string;
  study_request_timeouts: StudyTimeouts;
}

export interface ReadyResponse {
  status: string;
  retrieval: string;
  qdrant: string;
  reranker_configured: boolean;
}

export interface SessionResponse {
  token: string;
  workspace_id: string;
  corpus_id: string;
  expires_at: number;
}

export interface DeleteSessionResult {
  deleted: boolean;
  pending: boolean;
}

export interface DocumentRecord {
  document_id: string;
  filename: string;
  chunk_count: number;
  page_count: number;
  file_type: string;
  size_kb: number | null;
  uploaded_at: string | null;
  document_sha256?: string | null;
  embedding_model?: string | null;
  source_quality_warning_count?: number;
}

export interface DocumentsListResponse {
  documents: DocumentRecord[];
  total: number;
  workspace_id: string;
  corpus_id: string;
}

export interface CleaningAuditStats {
  pages_total?: number;
  empty_pages_skipped?: number;
  repeated_headers_footers_removed?: number;
  page_number_lines_removed?: number;
  boilerplate_lines_removed?: number;
  toc_lines_removed?: number;
  duplicate_lines_removed?: number;
  code_blocks_preserved?: number;
  chars_before?: number;
  chars_after?: number;
}

export interface UploadResponse {
  filename: string;
  document_id: string;
  total_chunks: number;
  indexed_chunks: number;
  scope_count: number;
  corpus_id: string;
  workspace_id: string;
  status: string;
  stored_as: string;
  size_kb: number;
  replaced: boolean;
  duplicate_content?: boolean;
  document_sha256?: string;
  cleaning_audit?: CleaningAuditStats;
  source_quality_warning_count?: number;
  message: string;
}

export interface DeleteDocumentResponse {
  status: string;
  document_id: string;
  filename: string;
  workspace_id: string;
  corpus_id: string;
  deleted_chunks: number;
  deleted_physical_files: string[];
  pending_file_cleanup?: string[];
  message: string;
}

export interface Citation {
  filename: string;
  page: number | null;
  section: string | null;
  snippet: string;
  label: number | null;
}

export type GenerationMode =
  | "llm"
  | "extractive"
  | "abstained"
  | "unavailable"
  | (string & {});

export type GenerationErrorCode =
  | "timeout"
  | "quota_exceeded"
  | "rate_limit"
  | "authentication"
  | "not_configured"
  | "invalid_json"
  | "truncated_json"
  | "truncated_text"
  | "invalid_output"
  | "provider"
  | (string & {});

export interface ChatTurn {
  role: "user" | "assistant";
  content: string;
}

export interface ChatRequest {
  query: string;
  history?: ChatTurn[];
}

export interface RAGResponse {
  query: string;
  answer: string;
  citations: Citation[];
  confidence_score: number;
  is_safe: boolean;
  generation_mode: GenerationMode | null;
  generation_error: GenerationErrorCode | null;
}

export interface ChatApiResult extends RAGResponse {
  process_time_ms: string | null;
}

export interface QuizRequest {
  topic: string;
  num_questions: number;
}

export interface QuizQuestion {
  topic: string;
  question: string;
  options: string[];
  correct_index: number;
  explanation: string;
  sources: number[];
  evidence: Citation[];
}

export interface QuizResponse extends RAGResponse {
  questions: QuizQuestion[];
  requested_count: number;
  generated_count: number;
}

export interface QuizApiResult extends QuizResponse {
  process_time_ms: string | null;
}

export interface ConceptSource {
  chunk_id: string;
  filename: string;
  page: number;
  section: string | null;
  snippet: string;
}

export type EvidenceStatus = "supported" | "mentioned_only" | "uncertain";
export type ExtractionMethod = "heading" | "toc" | "rule" | "semantic" | "hybrid";

export interface ConceptRecord {
  canonical_id: string;
  name: string;
  aliases: string[];
  category: string | null;
  workspace_id: string;
  corpus_id: string;
  document_id: string | null;
  filename: string | null;
  sources: ConceptSource[];
  evidence_status: EvidenceStatus;
  extraction_method: ExtractionMethod;
  fingerprint: string;
}

export interface StudyTopicsRequest {
  topic_filter?: string | null;
  include_mentioned_only?: boolean;
}

export interface StudyTopicsResponse {
  workspace_id: string;
  corpus_id: string;
  topic_filter: string | null;
  topics: ConceptRecord[];
  total: number;
  supported_count: number;
  mentioned_only_count: number;
  uncertain_count: number;
  warnings: string[];
  extraction_version: string;
  llm_calls: number;
  cache_hit: boolean;
}

export interface RoadmapRequest {
  topic: string;
}

export interface RoadmapItem {
  id: string;
  title: string;
  objective: string;
  key_knowledge: string[];
  sources: number[];
  support_quote: string;
  prerequisites: string[];
}

export interface RoadmapResponse extends RAGResponse {
  items: RoadmapItem[];
  uncovered_topics: string[];
  warnings: string[];
}

export interface AccountWorkspaceResponse {
  workspace_id: string;
  corpus_id: string;
  user_id: string;
  persistent: boolean;
  created_at: string | null;
}

export type QuizMode = "exam" | "practice";

export interface QuizAnswerSubmission {
  question_index: number;
  selected_index: number | null;
}

export interface QuizAttemptQuestion {
  question_index: number;
  topic: string;
  question: string;
  options: string[];
  evidence: Citation[];
  correct_index: number | null;
  explanation: string | null;
  selected_index: number | null;
  is_correct: boolean | null;
}

export interface QuizAttemptResponse {
  attempt_id: string | null;
  workspace_id: string;
  topic: string;
  mode: QuizMode;
  status: "created" | "submitted" | "empty";
  generation_status: string;
  message: string | null;
  requested_count: number;
  generated_count: number;
  answered_count: number;
  correct_count: number;
  score_percent: number | null;
  created_at: string | null;
  submitted_at: string | null;
  idempotent_replay: boolean;
  questions: QuizAttemptQuestion[];
}
