import type { ProblemDetail, SupportedLanguage } from "./practice";

interface SourceSnapshot {
  problemId: string;
  problemVersionId: string;
  language: SupportedLanguage;
  sourceCode: string;
}

/** Proposed State 6.5 request. Omission selects all published public examples. */
export interface RunCodeInput extends SourceSnapshot {
  publicExamplePositions?: readonly number[];
}

/** Proposed State 6.5 request. The judge uses the version's testcase suite and fails fast. */
export type SubmitCodeInput = SourceSnapshot;

export type ExecutionStatus = "queued" | "running" | "completed" | "failed";
export type Verdict =
  | "accepted"
  | "wrong_answer"
  | "compilation_error"
  | "runtime_error"
  | "time_limit_exceeded"
  | "memory_limit_exceeded"
  | "output_limit_exceeded";

export interface PublicTestcaseResult {
  position: number;
  verdict: Verdict;
  stdout?: string;
  stderr?: string;
  runtimeMs?: number;
  memoryKiB?: number;
}

/**
 * Proposed public result. Submit may expose an overall verdict, but case-level
 * output and metadata belong only to published public examples.
 */
export interface ExecutionResult {
  id: string;
  problemId: string;
  problemVersionId: string;
  language: SupportedLanguage;
  kind: "run" | "submit";
  status: ExecutionStatus;
  verdict?: Verdict;
  compilationError?: string;
  runtimeMs?: number;
  memoryKiB?: number;
  publicTestcases?: readonly PublicTestcaseResult[];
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
