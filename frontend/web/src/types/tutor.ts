import type { Citation } from "@/types/api";
import type { SupportedLanguage } from "@/types/practice";

export const TUTOR_MODES = [
  "explain_code",
  "context_qa",
  "debug_assistance",
  "code_review",
  "progressive_hints",
  "algorithm_explanation",
  "complexity_analysis",
  "optimization_suggestions",
  "dsa_knowledge",
] as const;

export type TutorMode = (typeof TUTOR_MODES)[number];
export type TutorHintLevel = 1 | 2 | 3;
export type TutorServerProvenance = "ai_inferred" | "problem_statement" | "rag_grounded" | "judge_confirmed";
export type TutorDiagnosticCategory =
  | "compilation"
  | "runtime"
  | "logic"
  | "edge_case"
  | "performance"
  | "style";
export type TutorDiagnosticSeverity = "high" | "medium" | "low";
export type TutorComplexityConfidence = "high" | "medium" | "low";

export interface TutorModeDescriptor {
  mode: TutorMode;
  enabled: boolean;
  label_vi: string;
  description_vi: string;
  requires_source_code: boolean;
  requires_user_question: boolean;
  supports_hint_level: boolean;
  uses_judge_context: boolean;
  uses_rag_knowledge: boolean;
  completion_budget: number;
}

export interface TutorInputLimits {
  max_source_code_bytes: number;
  max_user_question_chars: number;
  max_http_body_bytes: number;
  max_admission_tokens: number;
  max_completion_tokens: number;
}

export interface TutorModesResponse {
  modes: TutorModeDescriptor[];
  limits: TutorInputLimits;
  rag_integration_status: "not_available" | "active";
  judge_integration_status: "provisional_unavailable" | "active";
}

/**
 * Strictly matches backend `TutorAssistRequest` (extra="forbid").
 * Never includes client-supplied Judge verdicts; backend resolves authoritative public Judge context from `submission_id`.
 */
export interface TutorAssistRequest {
  problem_id: string;
  problem_version_id: string;
  language: SupportedLanguage;
  source_code: string;
  mode: TutorMode;
  hint_level: TutorHintLevel;
  user_question: string | null;
  submission_id: string | null;
  include_rag_knowledge: boolean;
}

export interface TutorSection {
  title: string;
  content_md: string;
  source_basis: TutorServerProvenance;
}

export interface TutorDiagnostic {
  category: TutorDiagnosticCategory;
  severity: TutorDiagnosticSeverity;
  source: "ai_inferred" | "judge_confirmed";
  line_range: [number, number] | null;
  message: string;
  suggestion: string;
}

export interface TutorComplexityEstimate {
  time_complexity: string;
  space_complexity: string;
  meets_problem_limits: boolean | null;
  confidence: TutorComplexityConfidence;
  reasoning: string;
}

export interface TutorAssistResponse {
  request_id: string;
  problem_id: string;
  problem_version_id: string;
  language: SupportedLanguage;
  mode: TutorMode;
  hint_level: number;
  generation_mode: "llm" | "abstained";
  generation_error: string | null;
  judge_context_status: "not_provided" | "attached_verified";
  submission_id?: string | null;
  judge_verdict?: string | null;
  summary: string;
  sections: TutorSection[];
  diagnostics: TutorDiagnostic[];
  complexity: TutorComplexityEstimate | null;
  next_steps: string[];
  citations: Citation[];
  disclaimer: string;
}
