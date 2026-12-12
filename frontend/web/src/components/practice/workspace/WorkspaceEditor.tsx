import Editor, { loader } from "@monaco-editor/react";
import * as monaco from "monaco-editor/editor/editor.api.js";
import EditorWorker from "monaco-editor/editor/editor.worker.js?worker";
import "monaco-editor/languages/definitions/cpp/register.js";
import "monaco-editor/languages/definitions/python/register.js";
import "monaco-editor/features/bracketMatching/register.js";
import "monaco-editor/features/clipboard/register.js";
import "monaco-editor/features/comment/register.js";
import "monaco-editor/features/find/register.js";
import "monaco-editor/features/indentation/register.js";
import "monaco-editor/features/toggleTabFocusMode/register.js";
import "monaco-editor/features/tokenization/register.js";
import "monaco-editor/features/wordHighlighter/register.js";
import { LANGUAGE_META } from "@/components/practice/practiceDisplay";
import type { Theme } from "@/session/ThemeContext";
import type { SupportedLanguage } from "@/types/practice";

// Both grammars use the generic editor worker. Installing the local API first
// prevents the React wrapper from resolving Monaco through its default CDN.
globalThis.MonacoEnvironment = { getWorker: () => new EditorWorker() };
loader.config({ monaco: monaco as typeof import("monaco-editor") });

export interface WorkspaceEditorProps {
  modelPath: string;
  code: string;
  language: SupportedLanguage;
  theme: Theme;
  fontSize: number;
  onChange: (code: string) => void;
}

export default function WorkspaceEditor({ modelPath, code, language, theme, fontSize, onChange }: WorkspaceEditorProps) {
  return (
    <Editor
      path={modelPath}
      value={code}
      language={LANGUAGE_META[language].editorLanguage}
      theme={theme === "dark" ? "vs-dark" : "vs"}
      saveViewState={false}
      keepCurrentModel={false}
      loading={<p role="status" className="p-4 text-sm text-[var(--text-muted)]">Đang tải trình soạn thảo…</p>}
      options={{
        ariaLabel: "Mã nguồn bài tập",
        automaticLayout: true,
        lineNumbers: "on",
        autoIndent: "full",
        matchBrackets: "always",
        fontSize,
        minimap: { enabled: false },
        scrollBeyondLastLine: false,
        tabSize: 4,
        accessibilitySupport: "auto",
      }}
      onChange={(value) => {
        if (value !== undefined) onChange(value);
      }}
    />
  );
}
