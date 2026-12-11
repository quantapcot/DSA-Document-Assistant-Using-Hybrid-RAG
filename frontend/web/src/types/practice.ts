export type Difficulty = "easy" | "medium" | "hard";

export type SupportedLanguage = "python3" | "cpp17" | "cpp20" | "cpp23";

export const DIFFICULTIES: readonly Difficulty[] = ["easy", "medium", "hard"];

export const SUPPORTED_LANGUAGES: readonly SupportedLanguage[] = [
  "python3",
  "cpp17",
  "cpp20",
  "cpp23",
];

export interface ProblemTopic {
  slug: string;
  label: string;
}

export interface TopicSummary extends ProblemTopic {
  problem_count: number;
}

export interface ProblemListItem {
  id: string;
  slug: string;
  title: string;
  difficulty: Difficulty;
  topics: ProblemTopic[];
}

export interface ProblemPage {
  items: ProblemListItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface StarterCode {
  language: SupportedLanguage;
  source_code: string;
}

export interface PublicExample {
  position: number;
  stdin: string;
  expected_stdout: string;
  explanation_md: string | null;
}

export interface ProblemDetail extends ProblemListItem {
  version_id: string;
  version: number;
  description_md: string;
  input_md: string;
  output_md: string;
  constraints_md: string;
  cpu_limit_ms: number;
  memory_limit_kib: number;
  languages: StarterCode[];
  examples: PublicExample[];
}

export interface ProblemListParams {
  q?: string;
  difficulty?: Difficulty;
  topic?: string;
  page?: number;
  page_size?: number;
}
