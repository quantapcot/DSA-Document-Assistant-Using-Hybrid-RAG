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
  upload_timeout_seconds?: number;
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
  ocr_used?: boolean;
  ocr_low_confidence?: boolean;
  ocr_partial?: boolean;
  ocr_warnings?: string[];
  extraction_source?: "native" | "ocr" | "hybrid_ocr" | string;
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

export interface OcrAuditStats {
  ocr_enabled?: boolean;
  ocr_used?: boolean;
  ocr_backend?: string | null;
  ocr_device?: string | null;
  ocr_pages_processed?: number;
  ocr_pages_skipped_limit?: number;
  ocr_pages_skipped_oversize?: number;
  ocr_images_processed?: number;
  ocr_images_skipped_filter?: number;
  ocr_images_skipped_duplicate?: number;
  ocr_images_skipped_limit?: number;
  ocr_error_count?: number;
  ocr_timed_out?: boolean;
  ocr_unavailable?: boolean;
  ocr_partial?: boolean;
  ocr_low_confidence_pages?: number;
  ocr_avg_confidence?: number | null;
  ocr_duration_ms?: number;
  warnings?: string[];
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
  ocr_audit?: OcrAuditStats;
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
  | "conversational"
  | "clarification"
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
  conversation_id?: string;
}

export interface RAGResponse {
  query: string;
  answer: string;
  citations: Citation[];
  confidence_score: number;
  is_safe: boolean;
  generation_mode: GenerationMode | null;
  generation_error: GenerationErrorCode | null;
  resolved_query?: string | null;
  query_type?: string | null;
  retrieval_action?: string | null;
  evidence_reused?: boolean;
}

export interface ChatApiResult extends RAGResponse {
  process_time_ms: string | null;
}

export type QuizGenerationMode = "topic_based" | "document_grounded";
export type QuizQuestionSource = "solver_verified" | "ai_generated" | "document_grounded";

export interface QuizRequest {
  topic: string;
  num_questions: number;
  quiz_generation_mode?: QuizGenerationMode;
  allow_out_of_scope?: boolean;
  recent_stems?: string[];
}

export interface QuizQuestion {
  topic: string;
  question: string;
  options: string[];
  correct_index: number;
  explanation: string;
  sources: number[];
  evidence: Citation[];
  question_source?: QuizQuestionSource;
  question_type?: string | null;
  cognitive_level?: string | null;
}

export interface QuizResponse extends RAGResponse {
  questions: QuizQuestion[];
  requested_count: number;
  generated_count: number;
  quiz_generation_mode?: QuizGenerationMode;
  resolved_topic?: string | null;
  topic_scope_status?: string | null;
  warnings?: string[];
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
  question_source?: QuizQuestionSource | string | null;
  question_type?: string | null;
  cognitive_level?: string | null;
}

export interface QuizAttemptResponse {
  attempt_id: string | null;
  workspace_id: string;
  topic: string;
  mode: QuizMode;
  quiz_generation_mode?: QuizGenerationMode | null;
  resolved_topic?: string | null;
  topic_scope_status?: string | null;
  warnings?: string[];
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

export interface ConversationSummary {
  conversation_id: string;
  workspace_id: string;
  title: string;
  message_count?: number;
  created_at: string;
  updated_at: string;
}

export interface PersistedChatMessage {
  message_id: string;
  role: "user" | "assistant";
  content: string;
  citations: (Citation & { source_deleted?: boolean })[];
  generation_mode: string | null;
  generation_error: string | null;
  provenance: string | null;
  is_abstained: boolean;
  created_at: string;
}

export interface ConversationDetail extends ConversationSummary {
  messages: PersistedChatMessage[];
}

export interface PaginatedResponse<T> {
  total: number;
  limit: number;
  offset: number;
  items: T[];
}

export interface QuizHistoryItem {
  attempt_id: string;
  workspace_id: string;
  topic: string;
  mode: QuizMode;
  quiz_generation_mode?: QuizGenerationMode | null;
  resolved_topic?: string | null;
  topic_scope_status?: string | null;
  status: "created" | "submitted";
  requested_count: number;
  generated_count: number;
  answered_count: number;
  correct_count: number;
  score_percent: number | null;
  created_at: string;
  submitted_at: string | null;
}

export interface TutorInteractionItem {
  interaction_id: string;
  workspace_id: string;
  problem_slug: string | null;
  mode: string;
  question_summary: string | null;
  response_summary: string | null;
  provenance: string;
  generation_status: string;
  source_code_stored: false;
  created_at: string;
}

export interface TopicProgressItem {
  canonical_topic: string;
  display_topic: string;
  assessment: {
    quiz_attempts_count: number;
    questions_graded: number;
    questions_correct: number;
    quiz_accuracy: number | null;
    minimum_evidence_met: boolean;
    minimum_evidence_threshold: number;
  };
  engagement: {
    study_activities_count: number;
    roadmap_items_completed: number;
  };
  estimated_mastery_level: "insufficient_evidence" | "needs_review" | "developing" | "proficient";
  is_weak_topic: boolean;
  last_activity_at: string;
  updated_at: string;
}

export interface SavedRoadmapItem {
  item_key: string;
  position: number;
  title: string;
  objective: string;
  prerequisites: string[];
  key_knowledge: string[];
  completed: boolean;
  completed_at: string | null;
}

export interface SavedRoadmap {
  roadmap_id: string;
  workspace_id: string;
  topic: string;
  title: string;
  version: number;
  total_items: number;
  completed_items: number;
  completion_percent: number;
  snapshot: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  items: SavedRoadmapItem[];
}

export interface LearningRecommendation {
  rule_code: string;
  priority: "high" | "medium" | "low";
  topic: string;
  canonical_topic: string | null;
  title: string;
  reason: string;
  suggested_action: string;
  roadmap_id?: string;
  item_key?: string;
}

export interface CodingProblemStatusItem {
  problem_id: string;
  slug: string;
  title: string;
  difficulty: string;
  topics: string[];
  status: "accepted" | "attempted";
  attempts_count: number;
  best_runtime_ms: number | null;
  last_verdict: string | null;
  last_submitted_at: string | null;
}

export interface CodingSubmissionItem {
  submission_id: string;
  problem_id: string;
  problem_slug: string;
  problem_title: string;
  difficulty: string;
  language: string;
  status: string;
  verdict: string | null;
  runtime_ms: number | null;
  memory_kib: number | null;
  accepted_at: string;
}

export interface CodingPracticeProgress {
  status: "active" | "unavailable";
  reason?: string | null;
  message: string;
  total_problems_available: number;
  problems_attempted: number;
  problems_accepted: number;
  total_submissions: number;
  accepted_submissions: number;
  acceptance_rate: number | null;
  verdict_breakdown: Record<string, number>;
  by_difficulty: Record<string, { attempted: number; accepted: number }>;
  problem_statuses: CodingProblemStatusItem[];
  recent_submissions: CodingSubmissionItem[];
}

export interface PersonalDashboardResponse {
  is_empty: boolean;
  overview: {
    tracked_topics_count: number;
    total_exam_attempts: number;
    total_questions_graded: number;
    total_questions_correct: number;
    overall_quiz_accuracy: number | null;
    total_study_activities: number;
    total_roadmap_items_completed: number;
    weak_topics_count: number;
    proficient_topics_count: number;
    saved_roadmaps_count: number;
    conversations_count: number;
    tutor_interactions_count: number;
    coding_problems_accepted?: number;
    coding_problems_attempted?: number;
    coding_total_submissions?: number;
  };
  metric_definitions: Record<string, unknown>;
  recent_quiz_attempts: QuizHistoryItem[];
  weak_topics: TopicProgressItem[];
  topic_progress: TopicProgressItem[];
  saved_roadmaps: SavedRoadmap[];
  recent_conversations: ConversationSummary[];
  recent_tutor_interactions: TutorInteractionItem[];
  recent_activities: Array<{
    activity_id: string;
    activity_type: string;
    topic: string | null;
    created_at: string;
  }>;
  recommendations: LearningRecommendation[];
  coding_practice_progress?: CodingPracticeProgress;
  coding_practice_integration: {
    status: string;
    message: string;
  };
}
