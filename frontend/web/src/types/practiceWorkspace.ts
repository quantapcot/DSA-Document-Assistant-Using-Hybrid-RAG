import type { ProblemDetail, SupportedLanguage } from "./practice";

interface SourceSnapshot {
  problemId: string;
  problemVersionId: string;
  language: SupportedLanguage;
  sourceCode: string;
}

export type ExecutionInput = SourceSnapshot;
export type ExecutionKind = "run" | "submit";

export interface ExecutionCapabilities {
  ready: boolean;
  languages: readonly SupportedLanguage[];
}

export interface ExecutionAccepted {
  id: string;
  status: ExecutionStatus;
}

export type ExecutionStatus = "queued" | "running" | "completed" | "failed";
export type Verdict =
  | "accepted"
  | "wrong_answer"
  | "compilation_error"
  | "runtime_error"
  | "time_limit_exceeded"
  | "memory_limit_exceeded"
  | "output_limit_exceeded"
  | "resource_limit_exceeded"
  | "internal_error";

export interface PublicTestcaseResult {
  position: number;
  verdict: Verdict;
  stdout: string | null;
  runtimeMs: number | null;
  memoryKiB: number | null;
}

export interface ExecutionSummary extends ExecutionAccepted {
  language: SupportedLanguage;
  acceptedAt: string;
  verdict: Verdict | null;
  runtimeMs: number | null;
  memoryKiB: number | null;
}

export interface ExecutionResult extends ExecutionSummary {
  problemId: string;
  problemVersionId: string;
  kind: ExecutionKind;
  publicTestcases: readonly PublicTestcaseResult[];
}

export interface SubmissionHistory {
  items: readonly ExecutionSummary[];
  nextCursor: string | null;
}

export type TutorProblemContext = Pick<ProblemDetail,
  "title" | "slug" | "description_md" | "input_md" | "output_md" | "constraints_md" |
  "examples" | "difficulty" | "topics" | "cpu_limit_ms" | "memory_limit_kib"
>;

/** Obtain an explicit snapshot at Tutor invocation time. No transmission in State 6.4. */
export interface TutorWorkspaceContext extends SourceSnapshot {
  problem: TutorProblemContext;
  executionResult?: ExecutionResult;
}

/** Call from a future Tutor action after the user chooses to share the current code. */
export interface WorkspaceHandle {
  getTutorContext(): TutorWorkspaceContext | null;
}
